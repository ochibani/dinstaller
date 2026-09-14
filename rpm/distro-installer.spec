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
Release:    8%{?dist}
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
cp -rf src/images/. %{buildroot}%{_sysconfdir}/calamares/images/

%files
%license LICENSES/GPL-3.0-or-later.txt
%doc README.md
%{_bindir}/dinstaller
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

%changelog
* Sat Sep 12 2026 Distro Installer Contributors <noreply@github.com> - 1.0-8
- Bootstrap (fedora): install grub2-pc when the target firmware is BIOS, so
  grub2-install --target=i386-pc finds /usr/lib/grub/i386-pc/modinfo.sh.
  The base package list only covered UEFI (grub2-efi-*, shim-x64), so BIOS
  installs failed in the bootloader job with "modinfo.sh doesn't exist".

* Thu Sep 10 2026 Distro Installer Contributors <noreply@github.com> - 1.0-7
- Shellprocess (initramfs): raise the default 30-second command timeout to 600
  seconds for the "regenerate initramfs (distro-specific)" job. dracut
  --force --regenerate-all takes a couple of minutes on slow disks, so the
  job was being killed at 30000 ms and aborting the install with "External
  command failed to finish".

* Thu Sep 10 2026 Distro Installer Contributors <noreply@github.com> - 1.0-6
- Packages (fedora): collapse the duplicate dnf/dnf5 backends into a single
  dnf backend. Both were identical (plain "dnf" command) after 1.0-5, so the
  redundant PMDnf5 class, its legacy/modern docstrings, and the dnf5 option in
  the packages schema and conf are removed.

* Thu Sep 10 2026 Distro Installer Contributors <noreply@github.com> - 1.0-5
- Packages (fedora): use plain "dnf" in both the dnf and dnf5 backends
  instead of versioned names. Fedora 44 ships no dnf-3; /usr/bin/dnf is a
  symlink to dnf5, so the packages job was failing with "chroot: failed to
  run command 'dnf-3': No such file or directory" right after a successful
  bootstrap.

* Thu Sep 10 2026 Distro Installer Contributors <noreply@github.com> - 1.0-4
- Bootstrap (fedora): replace locale-def (not available in Fedora) with
  glibc-all-langpacks so the bootstrap no longer fails with "No match for
  argument" once repository metadata loads.

* Thu Sep 10 2026 Distro Installer Contributors <noreply@github.com> - 1.0-3
- Bootstrap: read VERSION_ID from the live /etc/os-release and pass --releasever
  to dnf so $releasever in the copied repository files resolves instead of
  producing 404s ("Failed to bootstrap").
- Fix QString::arg "1 argument(s) missing" warning in the pre-install
  confirmation dialog by always formatting the message from %1.

* Tue Sep 08 2026 Distro Installer Contributors <noreply@github.com> - 1.0-2
- Drop debootstrap from Requires (installer bootstraps it itself)

* Sun Sep 06 2026 Distro Installer Contributors <noreply@github.com> - 1.0-1
- Initial Fedora packaging mirroring the PKGBUILD build.