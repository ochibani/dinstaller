#! /bin/sh
#
#   SPDX-FileCopyrightText: 2019 Adriaan de Groot <groot@kde.org>
#   SPDX-License-Identifier: BSD-2-Clause
#
# Redistribution and use in source and binary forms, with or without
# modification, are permitted provided that the following conditions
# are met:
#
#   1. Redistributions of source code must retain the above copyright
#      notice, this list of conditions and the following disclaimer.
#   2. Redistributions in binary form must reproduce the above copyright
#      notice, this list of conditions and the following disclaimer in the
#      documentation and/or other materials provided with the distribution.
#
# THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"
# AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
# IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE
# ARE DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE
# LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR
# CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF
# SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS
# INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN
# CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE)
# ARISING IN ANY WAY OUT OF THE USE OF THIS SOFTWARE, EVEN IF ADVISED OF THE
# POSSIBILITY OF SUCH DAMAGE.
#
### END LICENSES

### USAGE
#
# Shell script to help build an AppImage for Calamares.
#
# Usage:
#   AppImage.sh [-T|--tools-dir <dir>]
#               [-C|--cmake-args <args>]
#               [-c|--config-dir <dir>]
#               [-s|--skip-build]
#               [-p|--with-python]
#
# Multiple --cmake-args arguments will be collected together and passed to
# CMake before building the application.
#
# Use --tools-dir to indicate where the linuxdeploy tools are located.
#
# Use --config to copy a config-directory (with settings.conf and others)
# into the resulting image,
#
# Option --skip-build assumes that there is an already-built Calamares
# available in the AppImage build directory; use this when you are, e.g.
# re-packaging the image with different configuration. Option --with-python
# adds the Conda Python packaging ecosystem to the AppImage, which will make
# it **more** portable by disconnecting from the system Python libraries.
# Even without it, the image bundles the build machine's Python standard
# library (the launcher then sets PYTHONHOME) so the embedded interpreter
# does not depend on the host's Python. Use --with-python for a fully
# independent (Conda) Python.
#
# The build process for AppImage proceeds in a directory build-AppImage
# that is created in the current directory.
#
# The resulting AppImage has XDG_* enabled, and appends the in-image
# directories to the current environment. You can set XDG_* in the
# current environment to use other configurations and data, e.g. the
# data in the current live environment. Or leave it unset, to try
# Calamares with only the configuration contained in the AppImage.
#
### END USAGE

QMAKE="qmake6"
TOOLS_DIR="."
CMAKE_ARGS="-G Ninja -DCMAKE_BUILD_TYPE=Release -DWITH_QT6=ON -DINSTALL_CONFIG=ON
    -DSKIP_MODULES='dracut 
    dracutlukscfg 
    dummycpp 
    dummyprocess 
    dummypython 
    dummypythonqt 
    interactiveterminal 
    services-openrc'
    -DBUILD_TESTING=OFF -Wno-dev
    "
DO_REBUILD="true"
DO_CONDA="false"
CONFIG_DIR=""
while test "$#" -gt 0
do
    case "x$1" in
    x--help|x-h)
        sed -e '1,/USAGE/d' -e '/END.USAGE/,$d' < "$0"
        return 0
        ;;
    x--tools-dir|x-T)
        TOOLS_DIR="$2"
        shift
        ;;
    x--cmake-args|x-C)
        CMAKE_ARGS="$CMAKE_ARGS $2"
        shift
        ;;
    x--config-dir|x-c)
        CONFIG_DIR="$2"
        shift
        ;;
    x--skip-build|x-s)
        DO_REBUILD="false"
        ;;
    x--with-python|x-p)
        DO_CONDA="true"
        ;;
    *)
        echo "! Unknown argument '$1'."
        exit 1
        ;;
    esac
    test "$#" -gt 0 || { echo "! Missing arguments."; exit 1; }
    shift
done

### Check where we're running
#
BIN_DIR=$( cd $( dirname "$0" ) && pwd -P )
test -d "$BIN_DIR" || { echo "! Could not find BIN_DIR"; exit 1; }
test -f "$BIN_DIR/AppImage.sh" || { echo "! $BIN_DIR does not have AppImage.sh"; exit 1; }

SRC_DIR=$( cd "$BIN_DIR/.." && pwd -P )
test -d "$SRC_DIR" || { echo "! Could not find SRC_DIR"; exit 1; }
test -d "$SRC_DIR/ci" || { echo "! $SRC_DIR isn't a top-level Calamares checkout"; exit 1; }
test -f "$SRC_DIR/CMakeLists.txt" || { echo "! SRC_DIR is missing CMakeLists.txt"; exit 1; }

### Check pre-requisites
#
BUILD_DIR=build-AppImage
test -d "$BUILD_DIR" || mkdir -p "$BUILD_DIR"
test -d "$BUILD_DIR" || { echo "! Could not create $BUILD_DIR"; exit 1; }

TOOLS_LIST="linuxdeploy-x86_64.AppImage linuxdeploy-plugin-qt-x86_64.AppImage"
$DO_CONDA && TOOLS_LIST="$TOOLS_LIST linuxdeploy-plugin-conda.sh"

for tool in $TOOLS_LIST
do
    if test -x "$BUILD_DIR/$tool" ; then
        # This tool is ok
        :
    else
        if test -f "$TOOLS_DIR/$tool" ; then
            cp "$TOOLS_DIR/$tool" "$BUILD_DIR/$tool" || exit 1
        else
            fetch=$( grep "^# URL .*$tool\$" "$0" | sed 's/# URL *//' )
            curl -L -o "$BUILD_DIR/$tool" "$fetch"
        fi
        chmod +x "$BUILD_DIR/$tool"
        test -x "$BUILD_DIR/$tool" || { echo "! Missing tool $tool in tools-dir $TOOLS_DIR"; exit 1; }
    fi
done

if test -n "$CONFIG_DIR" ; then
    test -f "$CONFIG_DIR/settings.conf" || { echo "! No settings.conf in $CONFIG_DIR"; exit 1; }
fi

### Clean up build-directory
#
rm -rf "$BUILD_DIR/AppDir"
if $DO_REBUILD ; then
    rm -rf "$BUILD_DIR/build"
    mkdir "$BUILD_DIR/build" || { echo "! Could not create $BUILD_DIR/build for the cmake-build."; exit 1; }
else
    test -d "$BUILD_DIR/build" || { echo "! No build found in $BUILD_DIR, but --skip-build is given."; exit 1; }
    test -x "$BUILD_DIR/build/calamares" || { echo "! No complete build found in $BUILD_DIR/build ."; exit 1; }
fi
mkdir "$BUILD_DIR/AppDir" || { echo "! Could not create $BUILD_DIR/AppDir for the AppImage install."; exit 1; }
LOG_FILE="$BUILD_DIR/AppImage.log"
rm -f "$LOG_FILE"
{ echo "# Calamares build started" `date` ; echo "# .. build directory $BUILD_DIR"; echo "# .. log file $LOG_FILE"; } > "$LOG_FILE"
cat "$LOG_FILE"

### Python Support
#
#
if $DO_CONDA ; then
    export CONDA_CHANNELS="conda-forge;anaconda"
    export CONDA_PACKAGES="gettext;py-boost"

    (
        cd "$BUILD_DIR" &&
        ./linuxdeploy-x86_64.AppImage --appdir=AppDir/ --plugin=conda
    )

    . "$BUILD_DIR/AppDir/usr/conda/bin/activate"
fi

### Apply AppImage source patches
#
# An AppImage relocates the whole "system" tree (e.g. /etc/calamares)
# below the image's mount point, $APPDIR. Without changes Calamares
# keeps looking at the real /etc/calamares on the host, which is either
# absent or not the configuration shipped inside the image. The patch
# below makes Calamares honor $APPDIR for the hard-coded /etc/calamares
# fall-back paths, so the bundled configuration is used when running as
# an AppImage. It is a no-op for regular (non-AppImage) installs.
#
# Patch file removed; changes are already applied in source tree.

# Make bootstrap_calamares path relative so it resolves against $APPDIR
# when running inside the AppImage. The hardcoded /etc/calamares/scripts
# prefix would fail since AppImage files live under $APPDIR.
sed -i \
    -e 's|"/etc/calamares/scripts/bootstrap_calamares"|"etc/calamares/scripts/bootstrap_calamares"|' \
    "$SRC_DIR/src/modules/bootstrap/main.py"

### Build Calamares
#
if $DO_REBUILD ; then
    echo "# Running cmake ..."
    (
        cd "$BUILD_DIR/build" &&
        cmake "$SRC_DIR" -DCMAKE_INSTALL_PREFIX=/usr -DCMAKE_INSTALL_LIBDIR=lib $CMAKE_ARGS
    ) >> "$LOG_FILE" 2>&1 || { tail -10 "$LOG_FILE" ; echo "! Could not run CMake"; exit 1; }
    echo "# Running make ..."
    (
        cd "$BUILD_DIR" &&
        cmake --build build
    ) >> "$LOG_FILE" 2>&1 || { tail -10 "$LOG_FILE" ; echo "! Could not run make"; exit 1; }
fi
echo "# Running make install ..."
(
    cd "$BUILD_DIR/build" &&
    DESTDIR="../AppDir" cmake --build . --target install 
) >> "$LOG_FILE" 2>&1 || { tail -10 "$LOG_FILE" ; echo "! Could not run make install"; exit 1; }

### Bundle the Python standard library
#
# Calamares links to the Python of the build machine (for the Python job
# modules). linuxdeploy copies libpython into the image, but not the
# standard library belonging to it; on a host with a different Python
# (different version, or a lib/ vs lib64/ layout, e.g. Fedora) the
# embedded interpreter then fails with "Could not find platform
# independent libraries" and "Failed to import encodings module".
#
# Copy the standard library into the image and point PYTHONHOME at it
# (see the launcher proxy below) to disconnect the interpreter from the
# host Python. Use --with-python instead for a fully independent
# (Conda) Python.
#
if $DO_CONDA ; then
    echo "# Using Conda Python, not bundling the host standard library"
else
    PYVER=$( python3 -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")' 2> /dev/null )
    PY_PREFIX=$( python3 -c 'import sys; print(sys.prefix)' 2> /dev/null )
    PYLIBDIR=""
    if test -n "$PYVER" -a -d "$PY_PREFIX/lib/python$PYVER" ; then
        PYLIBDIR="lib"
    elif test -n "$PYVER" -a -d "$PY_PREFIX/lib64/python$PYVER" ; then
        PYLIBDIR="lib64"
    fi
    if test -n "$PYLIBDIR" ; then
        PYHOME_DIR="$BUILD_DIR/AppDir/usr/python-home"
        echo "# Bundling Python $PYVER standard library from $PY_PREFIX/$PYLIBDIR"
        mkdir -p "$PYHOME_DIR/$PYLIBDIR" || { echo "! Could not create $PYHOME_DIR"; exit 1; }
        cp -r "$PY_PREFIX/$PYLIBDIR/python$PYVER" "$PYHOME_DIR/$PYLIBDIR/" || { echo "! Could not copy the Python standard library"; exit 1; }
        # Trim parts not needed by (Calamares) job modules
        rm -rf "$PYHOME_DIR/$PYLIBDIR/python$PYVER"/test \
            "$PYHOME_DIR/$PYLIBDIR/python$PYVER"/idlelib \
            "$PYHOME_DIR/$PYLIBDIR/python$PYVER"/tkinter \
            "$PYHOME_DIR/$PYLIBDIR/python$PYVER"/turtledemo
        find "$PYHOME_DIR/$PYLIBDIR/python$PYVER" -name __pycache__ -type d -prune -exec rm -rf {} +
    else
        echo "! Could not find a Python standard library to bundle"
        echo ".. the resulting image may not run on machines with a different Python"
    fi
fi

### Modify installation
#
IMAGE_DIR="$BUILD_DIR/AppDir"

# Munge the desktop file to not use absolute paths or pkexec
sed -i \
    -e 's+^Exec=.*+Exec=calamares+' \
    -e 's+^Name=.*+Name=DistroInstaller+' \
    "$IMAGE_DIR"/usr/share/applications/distro-installer.desktop

# Replace the executable with a shell-proxy
test -x "$IMAGE_DIR/usr/bin/calamares" || { echo "! Does not seem to have installed calamares"; exit 1; }
mv "$IMAGE_DIR/usr/bin/calamares" "$IMAGE_DIR/usr/bin/calamares.bin"
cat > "$IMAGE_DIR/usr/bin/calamares" <<"EOF"
#! /bin/sh
#
# Calamares proxy-script. Runs Calamares with XDG support enabled,
# and in-image XDG dirs set up so that compiled-in configuration can be used.
test -n "${XDG_DATA_DIRS}" && XDG_DATA_DIRS="${XDG_DATA_DIRS}:"
test -n "${XDG_CONFIG_DIRS}" && XDG_CONFIG_DIRS="${XDG_CONFIG_DIRS}:"
export XDG_DATA_DIRS="${XDG_DATA_DIRS}${APPDIR}/usr/share/"
export XDG_CONFIG_DIRS="${XDG_CONFIG_DIRS}${APPDIR}/etc/:${APPDIR}/usr/share/"
# Keep the host values of these: the bundled libraries belong to Calamares
# itself, but it also runs host tools (dnf, debootstrap, pacstrap, mount) that
# must resolve against the live system's libraries instead. Handing them the
# AppImage's libcurl breaks dnf on an ISO whose libngtcp2 is older.
CALAMARES_HOST_LD_LIBRARY_PATH="${LD_LIBRARY_PATH}"
CALAMARES_HOST_PYTHONPATH="${PYTHONPATH}"
CALAMARES_HOST_PYTHONHOME="${PYTHONHOME}"
export CALAMARES_HOST_LD_LIBRARY_PATH CALAMARES_HOST_PYTHONPATH CALAMARES_HOST_PYTHONHOME
export PYTHONPATH="${APPDIR}/usr/lib:"
export LD_LIBRARY_PATH="${APPDIR}/usr/lib:${LD_LIBRARY_PATH}"
# Use the Python standard library bundled in this image, if present
test -d "${APPDIR}/usr/python-home" && export PYTHONHOME="${APPDIR}/usr/python-home"
cd "$APPDIR"
exec "$APPDIR"/usr/bin/calamares.bin -X "$@"
EOF
chmod 755 "$IMAGE_DIR/usr/bin/calamares"
test -x "$IMAGE_DIR/usr/bin/calamares" || { echo "! Does not seem to have proxy for calamares"; exit 1; }

### Install additional files
#
PLUGIN_DIR=$( "$QMAKE"  -query QT_INSTALL_PLUGINS )
KPMCORE_DIR="$PLUGIN_DIR/kpmcore"
# KPMCore finds its backends through KPluginMetaData::findPlugins( "kpmcore" ),
# which scans Qt's plugin path. Inside the image Qt's plugin path is relocated
# by usr/bin/qt.conf to usr/plugins, so the backends must live in
# usr/plugins/kpmcore (a copy is also kept flat in usr/lib for QLibrary-based
# loaders used by older KPMCore versions).
for plugin in \
    pmsfdiskbackendplugin.so \
    pmdummybackendplugin.so \
    pmlibpartedbackendplugin.so
do
    if test -f "$KPMCORE_DIR/$plugin"; then
        mkdir -p "$IMAGE_DIR/usr/plugins/kpmcore"
        cp "$KPMCORE_DIR/$plugin" "$IMAGE_DIR/usr/plugins/kpmcore/"
        cp "$KPMCORE_DIR/$plugin" "$IMAGE_DIR/usr/lib" 2> /dev/null || true
    else
        echo "! Could not copy KPMCore plugin $plugin"
    fi
done

# Install configuration files
ETC_DIR="$IMAGE_DIR"/etc/calamares
mkdir -p "$ETC_DIR"
test -d "$ETC_DIR" || { echo "! Could not create /etc/calamares in image."; exit 1; }

if test -z "$CONFIG_DIR" ; then
    echo "# Using basic settings.conf"
    cp "$SRC_DIR/settings.conf" "$ETC_DIR"
    mkdir "$ETC_DIR/modules"
    test -d "$SRC_DIR/src/modules" && cp "$SRC_DIR"/src/modules/*/*.conf "$ETC_DIR"/modules/
    test -d "$SRC_DIR/src/scripts" && cp -r "$SRC_DIR/src/scripts" "$ETC_DIR"
    chmod 755 "$ETC_DIR/scripts"/*
    chmod 644 "$ETC_DIR/scripts/90-mkinitcpio-install.hook"
    test -d "$SRC_DIR/src/images" && cp -r "$SRC_DIR/src/images" "$ETC_DIR"
    test -d "$SRC_DIR/src/branding" && cp -r "$SRC_DIR/src/branding" "$IMAGE_DIR/usr/share/calamares"
else
    test -f "$CONFIG_DIR/settings.conf" || { echo "! No settings.conf in $CONFIG_DIR"; exit 1; }
    mkdir -p "$ETC_DIR/modules"
    cp "$CONFIG_DIR/settings.conf" "$ETC_DIR"
    test -d "$CONFIG_DIR/modules" && cp -r "$CONFIG_DIR/modules" "$ETC_DIR"
    test -d "$CONFIG_DIR/branding" && cp -r "$CONFIG_DIR/branding" "$IMAGE_DIR/usr/share/calamares"
    test -d "$CONFIG_DIR/images" && cp -r "$CONFIG_DIR/images" "$ETC_DIR"
    test -d "$CONFIG_DIR/scripts" && cp -r "$CONFIG_DIR/scripts" "$ETC_DIR"
    chmod 755 "$ETC_DIR/scripts"/*
    chmod 644 "$ETC_DIR/scripts/90-mkinitcpio-install.hook"
fi

ICON_SRC="$SRC_DIR/data/config-appimage/branding/dinstaller/squid.png"
test -f "$ICON_SRC" || { echo "! Missing AppImage icon $ICON_SRC"; exit 1; }
rm -f "$IMAGE_DIR"/usr/share/icons/hicolor/scalable/apps/distro-installer.svg
install -Dm644 "$ICON_SRC" "$IMAGE_DIR/usr/share/icons/hicolor/256x256/apps/distro-installer.png"

### Build the AppImage
#
#
echo "# Building AppImage"
(
    export QT_SELECT=qt6  # Otherwise might pick Qt5 in image
    export LD_LIBRARY_PATH=AppDir/usr/lib  # RPATH isn't set in the executable
    export NO_STRIP=true
    export APPIMAGE_EXTRACT_AND_RUN=1  # No FUSE inside containers/CI
    cd "$BUILD_DIR" &&
    # Two-stage linuxdeploy: the first pass with --plugin=qt deploys the Qt
    # runtime (and, despite --exclude-library, re-bundles libmount as a
    # dependency of some plugin). A bundled libmount breaks host mount/umount
    # (version mismatch), so remove it before the packaging pass, which is run
    # without the qt plugin so libmount is not re-added.
    ./linuxdeploy-x86_64.AppImage --appdir=AppDir/ --plugin=qt --exclude-library=libmount.so.1 &&
    rm -f AppDir/usr/lib/libmount.so.1 &&
    ./linuxdeploy-x86_64.AppImage --appdir=AppDir/ --exclude-library=libmount.so.1 --output=appimage
) >> "$LOG_FILE" 2>&1 || { tail -10 "$LOG_FILE" ; echo "! Could not create image"; exit 1; }

echo "# Created in $BUILD_DIR/DistroInstaller-x86_64.AppImage"
echo "# .. log file at $LOG_FILE"

exit 0
### Database for installation
#
# URL https://github.com/linuxdeploy/linuxdeploy/releases/download/continuous/linuxdeploy-x86_64.AppImage
# URL https://github.com/linuxdeploy/linuxdeploy-plugin-qt/releases/download/continuous/linuxdeploy-plugin-qt-x86_64.AppImage
# URL https://raw.githubusercontent.com/TheAssassin/linuxdeploy-plugin-conda/master/linuxdeploy-plugin-conda.sh
