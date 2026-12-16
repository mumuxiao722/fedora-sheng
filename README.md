# fedora-sheng

[中文版](README_CN.md)

> **Project Status**  
> This project is still in its **early development stage**. Functionality may be incomplete and build results may contain unknown issues.  
> If you encounter any problems, please open an [Issue](https://github.com/mumuxiao722/fedora-sheng/issues).

---

## Overview

This project uses **GitHub Actions** to automatically build a Fedora root filesystem for the Xiaomi Pad 6S Pro (sheng), providing a flashable `rootfs.img` and U-Boot image (`boot-uboot-sheng.img`).  
Simply start a workflow in your own repository and you will have a ready-to-use Fedora environment.

---

## Getting Started

### 1. Fork & Enable Actions

Click the **Fork** button at the top right to copy the repository to your GitHub account.

Navigate to the **Actions** tab of your forked repository.  
If Actions are disabled, click `I understand my workflows, go ahead and enable them`.

### 2. Run the Build Workflow

In the **Actions** page, select **"Build Fedora RootFS"** from the left sidebar, then click the **Run workflow** dropdown on the right.

You will see a list of configurable options (see [Advanced Configuration](#advanced-configuration) for details).  
If you leave everything unchanged, the build will proceed with the **default settings**.

Click the green **Run workflow** button to start the build.

### 3. Download Artifacts

Once the workflow finishes, open the summary page of that run.  
Under the **Artifacts** section, download the `rootfs-*.zip` and `u-boot-sheng-*.zip` artifacts (plus `sha256sums-*`).

---

## Advanced Configuration

When you trigger the **Build Fedora RootFS** workflow via `workflow_dispatch`, the following inputs are available:

### General

| Parameter | Description | Options | Default |
|-----------|-------------|---------|---------|
| **Fedora Version** | Fedora version to install | `44` / `45` / `rawhide` | `45` |
| **Desktop** | Desktop environment to install | `GNOME` / `KDE Plasma` / `Denial` / `server` | `GNOME` |
| **GNOME Mobile** | Use GNOME Mobile from @mobility/gnome-mobile COPR (enabled automatically). Package availability differs per Fedora release — see the **CRITICAL WARNING** below and check the [COPR Monitor](https://copr.fedorainfracloud.org/coprs/g/mobility/gnome-mobile/monitor/) before building. | `true` / `false` | `false` |
| **Plasma Mobile** | Use Plasma Mobile shell instead of Plasma Desktop (only when Desktop=KDE Plasma). Tested working with plasma-login-manager. | `true` / `false` | `false` |
| **Denial: Mobile mode** | Denial: launch in Mobile mode (Android-like tablet UI) instead of Desktop mode (only when Desktop=Denial). | `true` / `false` | `true` |
| **Denial: Plugin manager** | Also install Denial's plugin manager and plugin build kit (only when Desktop=Denial). Adds about 82 MB, and nothing else in this image has been exercised against it. | `true` / `false` | `false` |
| **Quiet Boot** | `off` = verbose (default), `on` = quiet/splash, `all` = quiet entry first and verbose entry second | `off` / `on` / `all` | `off` |
| **SELinux** | SELinux mode. `permissive` removes the config (libselinux's default without one); `enforcing` keeps Fedora's config; `disabled` opts out. | `disabled` / `permissive` / `enforcing` | `permissive` |
| **Plymouth theme** | Plymouth theme when Quiet Boot is on (only used when Quiet Boot is enabled) | `default` / `none` / `plymouth-theme-charge` / `plymouth-theme-breeze` / `plymouth-theme-spinner` / `plymouth-theme-spinfinity` / `plymouth-theme-solar` / `plymouth-theme-fade-in` | `default` |
| **Autologin** | Whether the created user should be logged in automatically | `true` / `false` | `true` |
| **Username** | Username for the non-root user | string | `username` |
| **Hostname** | System hostname | string | `xiaomi-sheng` |
| **System language** | System locale | `None (C.UTF-8)` / `en_US.UTF-8` / `zh_CN.UTF-8` / `zh_TW.UTF-8` / `ja_JP.UTF-8` / `ko_KR.UTF-8` / `de_DE.UTF-8` / `fr_FR.UTF-8` / `es_ES.UTF-8` / `ru_RU.UTF-8` | `None (C.UTF-8)` |
| **Boot mode** | Which partition Fedora boots from: `single` boots from `userdata`, `dual` needs the `linux` partition | `single (userdata)` / `dual (linux)` / `custom` | `single (userdata)` |
| **Custom partition** | Partition name (required when boot_mode=custom) | any partition name | *(empty)* |
| **Extra packages** | Extra packages to install (space-separated) | string | *(empty)* |

> **SELinux note**: with `permissive` or `enforcing`, the first boot relabels the filesystem and reboots once. That is normal SELinux behaviour — let it finish.

> **🚫 CRITICAL WARNING**
> 
> - **Fedora 44**: the COPR no longer builds for `fedora-44` (only 45 and rawhide chroots exist). GNOME Mobile cannot be assembled; the build **fails** instead of falling back to the Fedora GNOME packages, and starts working again as soon as the COPR publishes a fedora-44 chroot.
> - **Fedora 45 / rawhide**: the complete mobile set — gnome-shell, mutter and gnome-settings-daemon **51.2.mobile.8**, built 2026-12-07 — is available for both aarch64 and x86_64.
> - **If unsure**, check the [COPR Monitor](https://copr.fedorainfracloud.org/coprs/g/mobility/gnome-mobile/monitor/) to verify packages are available before building.
> 
> **Fedora 45 and rawhide are fully supported for GNOME Mobile as of December 2026.**

### Boot flow

The rootfs boots through U-Boot: the U-Boot image is flashed to `boot_b` (both slots for single boot) and boots Linux from `/boot/extlinux/extlinux.conf` on the filesystem, so there is no `boot.img`.

- **Outputs** — `rootfs.img` plus `boot-uboot-sheng.img`; the U-Boot image goes to `boot_b` (or both slots), the rootfs to `linux`/`userdata`.
- **Kernel updates** — `dnf upgrade`; `/boot/sheng/vmlinuz` and `sheng.dtb` update in place and `extlinux.conf` stays untouched.
- **Menu** — `/boot/sheng-bootmenu.env`; labels come from the rootfs and replace U-Boot's built-in "Boot NixOS".

### Kernel and firmware

The kernel (`kernel-sm8550`) and firmware are not configurable inputs: they
come from the version-specific release (`fedora-44-rpm`, `fedora-45-rpm` or
`fedora-rawhide-rpm`) of `SHENG_PACKAGES_REPO` in
`.github/workflows/rootfs.yml`.  Point that at a fork to change them.

> **Notes**  
> - To use a custom password, you **must** create a repository secret named `ROOTFS_PASSWORD` before running the workflow.  
> - If `ROOTFS_PASSWORD` is not set, the password will fall back to the insecure default: `password`.  
> - If you choose **Boot mode = `custom`**, you **must** fill in the **Custom partition** field.

---

## Custom Kernel

This repo no longer builds a kernel itself. To use your own kernel:

1. Fork [GhfunNiHe/sheng-fedora-packages](https://github.com/GhfunNiHe/sheng-fedora-packages)
2. Change `kernel-sm8550/kernel-sm8550.spec` (version, config, patches) and build it there
3. Publish a release containing `kernel-sm8550-*.rpm`
4. Point `SHENG_PACKAGES_REPO` in `.github/workflows/rootfs.yml` at your fork and publish the release as `fedora-44-rpm`, `fedora-45-rpm` or `fedora-rawhide-rpm`
5. If you use a custom kernel built separately, exclude the COPR `kernel-sm8550` by adding `excludepkgs=kernel-sm8550` to the sheng COPR repo file; otherwise installing or upgrading will replace your custom kernel with COPR's build

---

## Packages

### Device packages (GhfunNiHe/sheng-fedora-packages)

Taken from the version-specific release (`fedora-44-rpm`, `fedora-45-rpm`,
`fedora-rawhide-rpm`):

| Package | Description |
|---------|-------------|
| [kernel-sm8550](https://github.com/ianchb/sm8550-mainline) | Mainline kernel, DTB and the prebuilt single/dual boot images |
| [xiaomi-sheng-firmware](https://github.com/ianchb/sheng-firmware) | Device firmware blobs (WiFi, Bluetooth, DSP, ...) |
| [sheng-device-support](https://github.com/GhfunNiHe/sheng-fedora-packages) | Consolidated device support: WLAN/suspend/audio config, devauth, charger mode, THP, keyboard helper and backlight |
| [alsa-xiaomi-sheng](https://github.com/map220v/alsa-ucm-conf) | ALSA UCM2 audio configuration |
| [sheng-sensors](#) | Sensor configuration, udev rules and the SensorPD service |
| [xiaomi-mipps-auth](https://github.com/ianchb/xiaomi-mipps-auth) | MIPPS authentication for fast charging |
| [xiaomi-pen-status](https://github.com/ianchb/xiaomi-pen-status) | Stylus connection/battery status display |
| [xiaomi-sheng-fingerprint](https://github.com/ianchb/xiaomi-sheng-fingerprint) | FPC1553 fingerprint sensor support (libfprint + fprintd) |
| [libssc](https://codeberg.org/DylanVanAssche/libssc) | Qualcomm Sensor Core userspace library (patched to wait for the QMI service) |
| [libva-v4l2-iris](https://github.com/FFT-infra/qualcomm-iris-vaapi) | Iris VA-API driver |

### Other sources

| Package | Source | Description |
|---------|--------|-------------|
| iio-sensor-proxy | [pocketblue/common](https://copr.fedorainfracloud.org/coprs/pocketblue/common/) | SSC-enabled proxy; Fedora's same-name package is excluded |
| fastrpc / fastrpc-services | Fedora | Qualcomm FastRPC library and DSP daemons |
| [sheng-gnome-fix](https://github.com/mumuxiao722/sheng-gnome-fix) | this project's release | GNOME auto-rotation, power-key display toggle, suspend disabled system-wide |
| [denial-iio-bridge](https://github.com/mumuxiao722/denial-iio-bridge) | this project's release | `org.steinerd` shim over `iio-sensor-proxy`, so Denial auto-rotates; temporary until [denialwm/denial#391](https://github.com/denialwm/denial/issues/391) |

---

## Updating Packages

The image keeps the sheng and pocketblue COPR repositories in
`/etc/yum.repos.d`, so a normal system upgrade picks up new versions:

```bash
sudo dnf upgrade --refresh
```

- `kernel-sm8550` updates `/boot/sheng/vmlinuz` and `sheng.dtb` and refreshes
  `depmod` from its `%posttrans`; reboot to boot the new kernel. `extlinux.conf`
  is left untouched.
- `libcamera`, `libcamera-gstreamer`, `pipewire-plugin-libcamera` and
  `iio-sensor-proxy` resolve from the COPR repositories because Fedora's
  packages of the same name are in `excludepkgs`; an upgrade does not switch
  them back to Fedora's builds.
- If a package was installed by hand from a release RPM, move it to the COPR
  build once with `sudo dnf distro-sync <package>` so later upgrades keep
  tracking the repository.

> **⚠️ Do not remove these exclusions.** Fedora's `iio-sensor-proxy`,
> `libcamera*` and `pipewire-plugin-libcamera` are held back by `excludepkgs`
> in the Fedora repo files on purpose. Fedora's builds lack the SSC sensor
> support and the sheng camera helpers, so dropping the exclusion and upgrading
> switches back to them and breaks auto-rotation and both cameras.

---

## Flashing to Your Device

### Prerequisites

- Device with an **unlocked bootloader**
- **TWRP** recovery installed
- `fastboot` properly set up on your computer

> **Warning**  
> The following steps modify device partitions and may brick your device or cause data loss. Back up your important data and make sure you understand each command.

### Partition Setup

TWRP does not always ship `parted`. The statically linked build used here is [alghiffaryfa19's `parted`](https://github.com/alghiffaryfa19/Linux-xiaomi-sheng/blob/sheng/parted) (32-bit ARM, sha256 `14fcc974bb9c87d26174a9bbe15659cf07d3a63eb5f950aaf1158257244f7b43`); download it and push it with the commands below.

1. **Dual boot (keep the existing OS)**  
   This deletes and recreates `userdata`, so back up Android data first. The sizes below are for a 256 GB device — adjust the start offset and split point to your own layout.

   ```bash
   # from your computer
   adb push parted /tmp

   # in the TWRP shell
   adb shell
   chmod +x /tmp/parted
   /tmp/parted /dev/block/sda
   ```

   Inside `parted`:

   ```text
   print                                  # note the userdata number (leftmost, e.g. 29)
   rm 29                                  # delete userdata
   mkpart userdata ext4 12.7GB 140.7GB    # 128 GB for Android
   mkpart linux ext4 140.7GB -0MB         # the rest for Fedora
   print                                  # verify: 29 = userdata, 30 = linux
   quit
   ```

2. **Single boot (replace OS completely)**  
   Use the `userdata` partition directly for Fedora (erasing all previous data).

### Flashing the Images

The commands below assume:
- You will boot Fedora using **slot B**
- The Fedora partition is named **linux**

```bash
# 1. Erase dtbo
fastboot erase dtbo_b

# 2. Flash the U-Boot image
fastboot flash boot_b boot-uboot-sheng.img

# 3. Flash the root filesystem to the linux partition
fastboot flash linux rootfs.img

# 4. Reboot
fastboot reboot
```

After rebooting, the device should start from slot B and boot into Fedora.

---

## Known Issues

### Denial

1. **No on-screen keyboard at the login prompt** – greetd's `agreety` greeter is text-only. With autologin enabled the device boots straight into Denial's own lock screen, but logging out drops to `agreety`, which needs a physical keyboard to type the password.

### GNOME Mobile

1. **Package status differs per Fedora release** – see the **CRITICAL WARNING** under [Advanced Configuration](#advanced-configuration) and check the [COPR Monitor](https://copr.fedorainfracloud.org/coprs/g/mobility/gnome-mobile/monitor/) before building. As of December 2026, Fedora 45 and rawhide are fully supported; Fedora 44 has no COPR chroot.
2. **Random crashes back to GDM** – GNOME Mobile may randomly crash and drop back to the GDM login screen. This is an upstream issue, also reproducible on Debian.
3. **GDM password input invisible** – The password input field on GDM may appear blank, but typing still works. This is also an upstream issue present on Debian.

---

## Credits

This project benefits from the following outstanding work and community support:

- **[map220v](https://github.com/map220v)** – for TWRP, the mainline kernel port and many device-specific adaptations that make Linux run on the Xiaomi Pad 6S Pro (sheng)
- **[ianchb](https://github.com/ianchb)** – for maintaining [debian-sheng](https://github.com/ianchb/debian-sheng), [sm8550-mainline](https://github.com/ianchb/sm8550-mainline) and [sheng-firmware](https://github.com/ianchb/sheng-firmware); the kernel source/config, userspace drivers and device packages this project builds on
- **[alghiffaryfa19](https://github.com/alghiffaryfa19)** – for the Qualcomm sensor configuration files (sheng-sensors-file) and the statically linked [`parted`](https://github.com/alghiffaryfa19/Linux-xiaomi-sheng/blob/sheng/parted) used for repartitioning
- **[slhssb](https://github.com/slhssb)** – for the keyboard backlight driver and userspace tools (xiaomi-sheng-keyboard-backlight)
- **[GhfunNiHe](https://github.com/GhfunNiHe)** – for [sheng-fedora-packages](https://github.com/GhfunNiHe/sheng-fedora-packages), which provides the device packages and kernel/U-Boot packaging this project builds on, and for the growfs implementation
- **[SushyDev](https://github.com/SushyDev)** – for the sheng U-Boot port ([SushyDev/u-boot](https://github.com/SushyDev/u-boot)) and [nixos-sheng](https://github.com/SushyDev/nixos-sheng), which the U-Boot boot chain is derived from
- **[Murkiness4095](https://github.com/Murkiness4095)** – for [arch-sheng](https://github.com/Murkiness4095/arch-sheng) and the prebuilt U-Boot image used during the first bring-up, and for the `prefer-abl-memory-layout` U-Boot patch in [nixos-sheng](https://github.com/Murkiness4095/nixos-sheng)

---

## Related Projects

- [debian-sheng](https://github.com/ianchb/debian-sheng) - Debian version for Xiaomi Pad 6S Pro
- [sm8550-mainline](https://github.com/ianchb/sm8550-mainline) - Mainline kernel and its sheng config
- [sheng-firmware](https://github.com/ianchb/sheng-firmware) - Device firmware files
- [sheng-fedora-packages](https://github.com/GhfunNiHe/sheng-fedora-packages) - Device packages and kernel/U-Boot packaging
- [u-boot](https://github.com/SushyDev/u-boot) - U-Boot port for sheng
- [Linux-xiaomi-sheng](https://github.com/alghiffaryfa19/Linux-xiaomi-sheng) - Repartitioning notes and the statically linked parted
- [xiaomi-sheng-keyboard-backlight](https://github.com/slhssb/xiaomi-sheng-keyboard-backlight) - Keyboard backlight driver and tools
- [sheng-gnome-fix](https://github.com/mumuxiao722/sheng-gnome-fix) - GNOME rotation, cover and power-key helpers
