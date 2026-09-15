# SPDX-FileCopyrightText: no
# SPDX-License-Identifier: CC0-1.0
#
# Spec file for building distro-installer as an RPM on Fedora.
# Mirror of the debian/ packaging (which itself mirrors the PKGBUILD):
#   - same SKIP_MODULES list
#   - same cmake options (Ninja, Release, Qt6, INSTALL_CONFIG=ON)
#   - same runtime install of settings.conf + module confs + scripts + images
#
# Build:
#   mkdir -p ~/rpmbuild/SOURCES
#   git archive --format=tar --prefix=distro-installer-1.0/ HEAD \
#       | gzip -c > ~/rpmbuild/SOURCES/distro-installer-1.0.tar.gz
#   rpmbuild -bb rpm/distro-installer.spec
#   # install the resulting ~/rpmbuild/RPMS/<arch>/distro-installer-1.0-1.<dist>.x86_64.rpm

Name:       distro-installer
Version:    1.0
Release:    1%{?dist}
Summary:    Distribution-independent installer framework

License:    GPL-3.0-or-later
URL:        https://github.com/ochibani/distro-installer
Source0:    %{name}-%{version}.tar.gz

BuildRequires: cmake
BuildRequires: ninja-build
BuildRequires: extra-cmake-modules
BuildRequires: gettext
BuildRequires: pkgconfig
BuildRequires: python3-devel
BuildRequires: qt6-qtbase-devel
BuildRequires: qt6-qtdeclarative-devel
BuildRequires: qt6-qtsvg-devel
BuildRequires: qt6-qttools-devel
BuildRequires: kf6-kcoreaddons-devel
BuildRequires: kf6-kconfig-devel
BuildRequires: kf6-kcrash-devel
BuildRequires: kf6-kdbusaddons-devel
BuildRequires: kf6-ki18n-devel
BuildRequires: kf6-kservice-devel
BuildRequires: kf6-kwidgetsaddons-devel
BuildRequires: kpmcore-devel
BuildRequires: polkit-qt6-1-devel
BuildRequires: libpwquality-devel
BuildRequires: yaml-cpp-devel

Requires: python3
Requires: sed
Requires: gawk
Requires: util-linux
Requires: os-prober

Conflicts: calamares

%description
Distro Installer is a distribution-independent installer framework
built on top of Calamares. It provides a GUI installer that
bootstraps and configures Arch, Debian, or Fedora systems based on
the selected distribution.

%prep
%autosetup -n %{name}-%{version}

%build
cmake -S . -B build -G Ninja \
    -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_INSTALL_PREFIX=%{_prefix} \
    -DCMAKE_INSTALL_LIBDIR=%{_lib} \
    -DWITH_QT6=ON \
    -DINSTALL_CONFIG=ON \
    -DSKIP_MODULES="dracut dracutlukscfg dummycpp dummyprocess dummypython dummypythonqt interactiveterminal services-openrc" \
    -DBUILD_TESTING=OFF \
    -Wno-dev
%ninja_build -C build

%install
%ninja_install -C build

# Mirror the debian/rules override_dh_install / PKGBUILD package()
install -dm0755 %{buildroot}%{_datadir}/calamares
install -dm0755 %{buildroot}%{_sysconfdir}/calamares/modules
install -dm0755 %{buildroot}%{_sysconfdir}/calamares/scripts
install -dm0755 %{buildroot}%{_sysconfdir}/calamares/images

cp -f settings.conf %{buildroot}%{_datadir}/calamares/settings.conf
cp -f src/modules/*/*.conf %{buildroot}%{_sysconfdir}/calamares/modules/
cp -rf src/scripts/. %{buildroot}%{_sysconfdir}/calamares/scripts/
chmod 755 %{buildroot}%{_sysconfdir}/calamares/scripts/*
chmod 644 %{buildroot}%{_sysconfdir}/calamares/scripts/90-mkinitcpio-install.hook
cp -rf src/images/. %{buildroot}%{_sysconfdir}/calamares/images/

%files
%license LICENSES/GPL-3.0-or-later.txt
%doc README.md
%{_bindir}/calamares
%{_libdir}/libcalamares*
%{_libdir}/calamares
%{_libdir}/cmake/Calamares
%{_includedir}/libcalamares
%{_datadir}/calamares
%{_datadir}/applications/distro-installer.desktop
%{_datadir}/icons/hicolor/scalable/apps/distro-installer.svg
%{_datadir}/polkit-1/actions/com.github.calamares.calamares.policy
%{_datadir}/locale/*/LC_MESSAGES/calamares-python.mo
%{_mandir}/man8/calamares.8.gz
%config(noreplace) %{_sysconfdir}/calamares/*