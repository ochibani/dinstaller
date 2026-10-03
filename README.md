<!-- SPDX-FileCopyrightText: no
     SPDX-License-Identifier: CC0-1.0
-->

# Distro Installer

![Distro Installer screenshot](screenshot.png)

**Dinstaller**, or **Distro Installer**, is a vibe-coded,
[Calamares](https://codeberg.org/Calamares/calamares)-based installer to help you install
your favorite Linux distribution.

Most distro installers are hard-forked from each other and only ever install the distro
they were written for. Dinstaller takes the opposite approach: one installer, several
distributions. It looks at what the running system actually provides — `pacman` and
`dnf`, `debootstrap` and `apt` — and only offers the distributions it can genuinely
install, so you are never greeted by a target that fails halfway through.

## Supported Distributions

| Distribution | Requirements checked |
|---|---|
| Arch | `pacman` |
| Debian | `debootstrap` + apt sources + `VERSION_CODENAME` |
| Fedora | `dnf` + `yum.repos.d` |

## Download

Grab the latest AppImage from the
[releases page](https://github.com/ochibani/dinstaller/releases):

```sh
chmod +x DistroInstaller-x86_64.AppImage
./DistroInstaller-x86_64.AppImage
```

It runs on any x86-64 Linux system — no installation, no dependencies to chase. The
bundled Python and Qt runtime travel with the image, so it does not care what your host
has installed.

## Build it yourself

Dinstaller is a Qt 6 / KDE Frameworks 6 C++ application with Python modules, built with
CMake. `ci/AppImage.sh` does everything: it configures CMake, builds and installs into an
AppDir, bundles the Python standard library, then packages the result with linuxdeploy.

### Dependencies

#### Debian / Ubuntu

```sh
sudo apt-get install -y --no-install-recommends \
    git curl file jq zstd \
    build-essential g++ cmake ninja-build pkg-config \
    qt6-base-dev qt6-svg-dev libqt6svg6 qt6-svg-plugins qt6-tools-dev qt6-declarative-dev \
    libkpmcore-dev libyaml-cpp-dev extra-cmake-modules \
    libkf6coreaddons-dev libkf6i18n-dev libkf6widgetsaddons-dev \
    libboost-python-dev libpolkit-qt6-1-dev libparted-dev \
    libpwquality-dev libcryptsetup-dev libpam0g-dev python3-dev
```

#### Arch

```sh
sudo pacman -S --needed base-devel cmake ninja git \
    extra-cmake-modules qt6-base qt6-svg qt6-declarative qt6-tools qt6-translations \
    kcoreaddons kpmcore libpwquality yaml-cpp boost python
```

#### Fedora

```sh
sudo dnf install -y \
    git gcc-c++ cmake ninja-build make gettext \
    qt6-qtbase-devel qt6-qtdeclarative-devel qt6-qtsvg-devel qt6-qttools-devel qt6-linguist \
    extra-cmake-modules kf6-kcoreaddons-devel kf6-ki18n-devel kf6-kwidgetsaddons-devel \
    kpmcore-devel libpwquality-devel parted-devel yaml-cpp-devel python3-devel
```

`KPMCore`, `libpwquality` and `Boost.Python` are only needed by the modules that use
them — CMake reports what is missing at configure time.

### Build

If you just want the AppImage, one command does everything:

```sh
git clone https://github.com/ochibani/dinstaller.git
cd dinstaller
sh ./ci/AppImage.sh -c data/config-appimage
```

Use `sh` rather than executing the script directly, and keep the checkout in LF line
endings (`git config core.autocrlf false`) so the script's patches apply cleanly.

The script needs to download `linuxdeploy` and its Qt plugin on first run, so it needs
network access.

The result lands in `build-AppImage/DistroInstaller-x86_64.AppImage`. The full build log
is written to `build-AppImage/AppImage.log`.

Useful flags for `ci/AppImage.sh`:

| Flag | Meaning |
|---|---|
| `-c <dir>` | Use the configuration and branding in `<dir>` (`data/config-appimage` for the shipped look) |
| `-T <dir>` | Directory holding the pre-downloaded `linuxdeploy` tools |
| `-C <args>` | Extra arguments passed through to CMake |
| `-s` | Skip the CMake build and reuse the existing AppDir |
| `-p` | Bundle a fully independent Conda Python instead of the host standard library |

### Build with CMake directly

For hacking on the code, plain CMake is more convenient than the packaging script:

```sh
cmake -S . -B build -G Ninja -DWITH_QT6=ON -DCMAKE_BUILD_TYPE=Debug
ninja -C build
```

Then either install it:

```sh
ninja -C build install     # add DESTDIR=<dir> to install into a staging tree
```

or run it straight from the build directory:

```sh
./build/calamares
```

CMake options worth knowing:

| Option | Default | Meaning |
|---|---|---|
| `-DWITH_QT6=ON` | `OFF` | Build against Qt 6 instead of Qt 5 |
| `-DWITH_QML=OFF` | `ON` | Disable the QML UI variants of the modules |
| `-DWITH_PYTHON=OFF` | `ON` | Disable the Python modules API |
| `-DWITH_PYBIND11=OFF` | `ON` | Use Boost.Python instead of the bundled pybind11 |

`ci/build.sh` wraps these same steps (`cmake` + `ninja` + `ninja install`) and can take
its CMake flags from `CMAKE_ARGS` or from a workflow name:

```sh
CMAKE_ARGS="-DWITH_QT6=ON" sh ./ci/build.sh
```

## Live ISO

You can build a custom [Arch](https://archlinux.org)-based live ISO image from
[dlive](https://github.com/ochibani/dlive).

## Credits

Dinstaller stands on the shoulders of [Calamares](https://codeberg.org/Calamares/calamares),
the distribution-independent installer framework, and of the many distributions whose
installers and packaging work make a shared installer possible in the first place.

Licensing follows upstream Calamares: individual files carry their own SPDX identifiers
(see `LICENSES/`).