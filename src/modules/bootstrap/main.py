#!/usr/bin/env python3

import os
import subprocess
import shutil
import time

import libcalamares
from libcalamares.utils import gettext_path, gettext_languages

import gettext

_translation = gettext.translation("calamares-python",
                                   localedir=gettext_path(),
                                   languages=gettext_languages(),
                                   fallback=True)
_ = _translation.gettext
_n = _translation.ngettext

custom_status_message = None
status_update_time = 0


class BootstrapError(Exception):
    """Exception raised when the bootstrap command returns a non-zero exit code"""
    def __init__(self, message):
        self.message = message


def pretty_name():
    return _("Install base system")


def pretty_status_message():
    if custom_status_message is not None:
        return custom_status_message


def line_cb(line):
    global custom_status_message
    global status_update_time
    custom_status_message = line.strip()
    libcalamares.utils.debug("bootstrap: " + line.strip())
    if (time.time() - status_update_time) > 0.5:
        libcalamares.job.setprogress(0)
        status_update_time = time.time()


def host_environment():
    """Environment for commands that run on the live system.

    When Calamares is packaged as an AppImage its launcher puts the bundled
    libraries on LD_LIBRARY_PATH and PYTHONPATH so that Calamares itself can
    find them. Those host tools (dnf, debootstrap, pacstrap) must not inherit
    that: an AppImage built against newer libraries than the live ISO carries
    makes them fail, for example dnf dying on an undefined ngtcp2 symbol from
    the bundled libcurl. The launcher saves the host values, so prefer those.
    """
    env = dict(os.environ)
    for name in ("LD_LIBRARY_PATH", "PYTHONPATH", "PYTHONHOME"):
        host_value = env.pop("CALAMARES_HOST_" + name, None)
        if host_value is not None:
            if host_value:
                env[name] = host_value
            else:
                env.pop(name, None)
    return env


def run_in_host(command, line_func):
    output_lines = []
    try:
        proc = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                universal_newlines=True, bufsize=1, env=host_environment())
    except (FileNotFoundError, OSError) as e:
        raise BootstrapError("Cannot launch '{}': {} "
                             "(is the required tool installed on the live system?)"
                             .format(command[0], e))
    for line in proc.stdout:
        if line.strip():
            output_lines.append(line.strip())
            line_func(line)
    proc.wait()
    if proc.returncode != 0:
        tail = "\n".join(output_lines[-15:])
        raise BootstrapError("Failed to run: " + " ".join(command) + "\n" + tail)


def bootstrap_arch(root_mount_point, packages):
    """Bootstrap Arch Linux using pacstrap"""
    distro = libcalamares.globalstorage.value("DISTRO")
    pacstrap_command = ["etc/calamares/scripts/bootstrap_calamares", "-c", "-D", distro, root_mount_point] + packages
    run_in_host(pacstrap_command, line_cb)


def bootstrap_debian(root_mount_point, packages):
    """Bootstrap Debian using debootstrap"""
    # Use the running live system's release so that the bootstrapped chroot
    # matches the apt sources copied by the initialize-package-manager step.
    # Never fall back to a hard-coded codename: bootstrapping a release that
    # doesn't match the apt sources would break the install later.
    codename = None
    try:
        with open("/etc/os-release") as f:
            for line in f:
                if line.startswith("VERSION_CODENAME="):
                    codename = line.split("=", 1)[1].strip()
                    break
    except OSError:
        pass
    if not codename:
        raise BootstrapError(
            "Cannot determine Debian release codename: missing VERSION_CODENAME in "
            "/etc/os-release on the live system")
    debootstrap_command = ["debootstrap",
                           "--components=main,contrib,non-free-firmware,non-free",
                           "--include=" + ",".join(packages),
                           codename, root_mount_point, "http://deb.debian.org/debian"]
    run_in_host(debootstrap_command, line_cb)


def bootstrap_fedora(root_mount_point, packages):
    """Bootstrap Fedora using dnf --installroot"""
    dnf_command = ["dnf", "--installroot=" + root_mount_point]
    # The fresh target chroot has neither /etc/os-release nor an rpm database,
    # so dnf cannot resolve $releasever in the copied repository files and leaves
    # the variable literal, turning every metalink/baseurl into a 404. Pass the
    # live system's release id explicitly instead. Never guess a release: the
    # wrong value would bootstrap a mismatched system.
    releasever = None
    try:
        with open("/etc/os-release") as f:
            for line in f:
                if line.startswith("VERSION_ID="):
                    releasever = line.split("=", 1)[1].strip().strip('"\'')
                    break
    except OSError:
        pass
    if not releasever:
        raise BootstrapError(
            "Cannot determine Fedora release version: missing VERSION_ID in "
            "/etc/os-release on the live system")
    libcalamares.utils.debug("Using releasever " + releasever)
    dnf_command += ["--releasever=" + releasever]
    dnf_command += ["-y", "install"] + packages
    run_in_host(dnf_command, line_cb)
    # Give the fresh chroot an identity matching the release just installed so
    # later chrooted dnf and systemd steps have a usable os-release as well.
    try:
        if os.path.exists("/etc/os-release"):
            dest = os.path.join(root_mount_point, "etc", "os-release")
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            shutil.copy2("/etc/os-release", dest)
    except OSError as e:
        libcalamares.utils.warning("Failed to seed os-release: " + str(e))


def run():
    root_mount_point = libcalamares.globalstorage.value("rootMountPoint")

    if not root_mount_point:
        return ("No mount point for root partition in globalstorage",
                "globalstorage does not contain a \"rootMountPoint\" key, "
                "doing nothing")

    if not os.path.exists(root_mount_point):
        return ("Bad mount point for root partition in globalstorage",
                "globalstorage[\"rootMountPoint\"] is \"{}\", which does not "
                "exist, doing nothing".format(root_mount_point))

    distro = libcalamares.globalstorage.value("DISTRO")
    if not distro:
        return ("No distribution selected",
                "globalstorage does not contain a \"DISTRO\" key, "
                "doing nothing")

    if not libcalamares.job.configuration:
        return "No configuration found", "Aborting due to missing configuration"

    base_packages_config = libcalamares.job.configuration.get("basePackages", {})
    if isinstance(base_packages_config, list):
        base_packages = base_packages_config
    else:
        base_packages = base_packages_config.get(distro, [])

    if not base_packages:
        return "Package List Missing", "Cannot continue without list of packages for distro: " + distro

    # Check filesystem type and add filesystem-specific packages
    try:
        curr_filesystem = subprocess.run(
            ["findmnt", "-ln", "-o", "FSTYPE", root_mount_point],
            stdout=subprocess.PIPE
        ).stdout.decode('utf-8').strip()
    except Exception:
        curr_filesystem = ""

    libcalamares.utils.debug("Current filesystem: {!s}".format(curr_filesystem))

    if distro == "arch":
        if curr_filesystem == "zfs":
            libcalamares.utils.debug("Root on ZFS")
            base_packages += ["zfs-utils", "zfs-linux", "zfs-linux-lts"]
        elif curr_filesystem == "bcachefs":
            libcalamares.utils.debug("Root on BCACHEFS")
            base_packages += ["bcachefs-tools"]

    # Debian: install the GRUB flavour matching the live system's firmware.
    # GRUB for BIOS (i386-pc) is provided by grub-pc, GRUB for UEFI by
    # grub-efi-amd64. Keeping only the matching package avoids installing a
    # bootloader that grub-install cannot use for the target firmware.
    if distro == "debian":
        if "grub-efi-amd64" in base_packages:
            base_packages.remove("grub-efi-amd64")
        fw_type = libcalamares.globalstorage.value("firmwareType")
        if not fw_type:
            fw_type = "efi" if os.path.isdir("/sys/firmware/efi") else "bios"
        if fw_type == "efi":
            base_packages += ["grub-efi-amd64", "efibootmgr"]
        else:
            libcalamares.utils.debug("BIOS firmware, installing grub-pc")
            base_packages += ["grub-pc"]

    # Fedora: install the GRUB flavour matching the live system's firmware.
    # GRUB for BIOS (i386-pc) is provided by grub2-pc, GRUB for UEFI by
    # grub2-efi-x64. The base list already covers UEFI, so this only needs
    # to add grub2-pc for BIOS targets, otherwise grub2-install cannot use
    # the target firmware.
    if distro == "fedora":
        fw_type = libcalamares.globalstorage.value("firmwareType")
        if not fw_type:
            fw_type = "efi" if os.path.isdir("/sys/firmware/efi") else "bios"
        if fw_type != "efi":
            libcalamares.utils.debug("BIOS firmware, installing grub2-pc")
            base_packages += ["grub2-pc"]

    # Run the appropriate bootstrap
    try:
        if distro == "arch":
            bootstrap_arch(root_mount_point, base_packages)
        elif distro == "debian":
            bootstrap_debian(root_mount_point, base_packages)
        elif distro == "fedora":
            bootstrap_fedora(root_mount_point, base_packages)
        else:
            return "Unsupported distribution", "Distribution '{}' is not supported".format(distro)
    except BootstrapError as e:
        return "Failed to bootstrap", str(e)
    except subprocess.CalledProcessError as cpe:
        return "Failed to bootstrap", "Bootstrap failed with error {!s}".format(cpe)

    # Copy post-install files
    post_install_config = libcalamares.job.configuration.get("postInstallFiles", {})
    if isinstance(post_install_config, list):
        files_to_copy = post_install_config
    else:
        files_to_copy = post_install_config.get(distro, [])

    for source_file in files_to_copy:
        if os.path.exists(source_file):
            try:
                libcalamares.utils.debug("Copying file {!s}".format(source_file))
                dest = os.path.normpath(root_mount_point + source_file)
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                shutil.copy2(source_file, dest)
            except Exception as e:
                libcalamares.utils.warning("Failed to copy file {!s}, error {!s}".format(source_file, e))

    libcalamares.globalstorage.insert("online", True)
    libcalamares.job.setprogress(1.0)

    return None
