# Porting the sheng camera and video stack to other distributions

Device: Xiaomi Pad 6S Pro (codename `sheng`, SM8550 platform).
Written: 2026-12-13.

中文版: [porting-other-distros.md](porting-other-distros.md)

Only [fedora-sheng](https://github.com/mumuxiao722/fedora-sheng) uses this component
set today; the reference packaging lives in
[sheng-fedora-packages](https://github.com/GhfunNiHe/sheng-fedora-packages).
This document explains what each component is for, which version constraints
matter, and roughly how to land the stack on Arch, Debian, openSUSE, Alpine and NixOS.
Commands aim at "this actually works"; replace package names and paths with your
distribution's conventions.

---

## 0. What the components actually do

The mainline kernel ([ianchb/sm8550-mainline](https://github.com/ianchb/sm8550-mainline))
already drives CAMSS and both raw sensors, but there is no vendor ISP firmware.
Images therefore have to go through **libcamera's `simple` pipeline (software ISP)**
instead of Android's camss + vendor HAL.

That produces two independent output paths:

```text
                    ┌─ Path A: desktop/portal ──────────────────────────┐
ov32d40 (front) ─┐  │  PipeWire ─ libspa-libcamera.so ─ libcamera      │
                 ├─ CAMSS ─ libcamera(simple + softisp) ─┤            │
s5kjn1-sheng ────┘  │  xdg-desktop-portal / GNOME Camera / KDE       │
   (rear)           └────────────────────────────────────────────────┘

                    ┌─ Path B: apps that only know /dev/video* ───────┐
                    │  sheng-camera ── libcamerasrc ─ libcamera       │
                    │      │                                          │
                    │      └─> v4l2loopback ─> /dev/video40 (front)   │
                    │                          /dev/video41 (rear)    │
                    └────────────────────────────────────────────────┘

  Path C (unrelated to the camera): iris V4L2 decode/encode ─ libva-v4l2-iris ─ VA-API
```

| Component | Purpose | Needed in the minimal set |
| --- | --- | --- |
| Kernel `sm8550-mainline` + patches | CAMSS / sensor / iris drivers | **Required** |
| `v4l2loopback` out-of-tree module | virtual camera for path B | only for `/dev/video40/41` |
| `libcamera` + sensor helper patch (0.7 / 0.8 both fine) | streams without the helper, but with visible noise | **Required** (patch recommended) |
| `pipewire-plugin-libcamera` | SPA plugin for path A | desktop only; skip without PipeWire |
| `libva-v4l2-iris` | hardware video decode (VA-API) | unrelated to the camera, optional |
| `sheng-camera` | libcamera → v4l2loopback bridge | only for path B |
| the rest of `sheng-device-support` | keyboard, charger, sensors, ... | unrelated to the camera |

If you only need `cam`/GStreamer to produce frames, **kernel + libcamera** is all you
need. Everything else is an adaptation layer so ordinary desktop applications work.

---

## 1. Read this first: five key constraints

These five decide the order of the work; nearly every pitfall is here.

1. **Add the sensor helper patch to libcamera; 0.7 and 0.8 both work, and it is not required to get a picture.**
   Without the helper libcamera falls back to the default gain model: the
   viewfinder still works, but the gain conversion is wrong, auto gain pushes the
   image too bright or too dark, and the shadows get visibly noisy.
   The patch only appends two helpers at the end of
   `src/ipa/libipa/camera_sensor_helper.cpp` and does not use any API that only
   exists in 0.8; the context in 0.7 is identical, so it applies directly.
   Fedora's spec ships 0.8 as early alignment: Fedora 44/45 will move from 0.7 to
   0.8 anyway and rawhide is already 0.8, so packaging 0.8 now saves an ABI
   migration later — it is not that this sensor needs 0.8. When porting,
   **follow the version your distribution already ships** and just add the patch,
   rather than dragging in a whole ABI change for two helper classes.
   What must hold is version consistency: every component linked against libcamera
   (the PipeWire SPA plugin, GStreamer's `libgstlibcamera.so`, qcam, ...) must use
   the same version; the moment the soname changes (0.7 ↔ 0.8), all of them need a
   rebuild.

2. **The sensor's media entity name is the helper lookup key.**
   The patch renames the sheng driver's `driver.name` from `s5kjn1` to
   `s5kjn1-sheng` so the helper can tell the two gain models apart by name.
   **The kernel patch and the libcamera patch belong together**: with only one of
   them, one camera works and the other is visibly noisy or wrongly exposed.

3. **`v4l2loopback` must be ≥ 0.13.0 and match the kernel vermagic exactly.**
   `sheng-camera` relies on a private event introduced in 0.13.0 (see §6.2).
   The out-of-tree module must be built with **the same kernel tree, the same
   toolchain and the same `LOCALVERSION`**, otherwise `insmod` fails outright.
   Fedora ships it inside the kernel package itself
   (`/usr/lib/modules/<krel>/extra/`); DKMS/akmods work too, but make sure the
   build sees this kernel's `Module.symvers`.

4. **libcamera signs its IPA modules; stripping invalidates the signature.**
   When the source tree contains the IPA private key
   (`src/ipa-priv-key.pem`, usually shipped in distribution tarballs),
   `ipa-sign-install.sh` writes a `.sign` next to every `ipa_*.so` at install time.
   Packaging strips after `make install`, which breaks the signature; libcamera then
   **silently skips** those IPAs, and the symptom is "enumerates, but won't open".
   Fedora re-signs in `%__spec_install_post`; other distributions either re-run the
   signing step after stripping or remove the key so the build does not sign at all
   (that disables module verification — not recommended).

5. **The kernel cmdline needs `udmabuf.size_limit_mb=256`, and `CONFIG_UDMABUF=y`.**
   The software ISP in the `simple` pipeline uses udmabuf for zero-copy; too small
   an allocation fails at higher resolutions.

---

## 2. Kernel

### 2.1 Sources and patches

Baseline: `ianchb/sm8550-mainline` tag `7.3.4`, with the `sm8550.config` from the
same tag, plus a local `extra.config` (Fedora's only adds netfilter and SELinux;
ignore it when porting).

| Patch | Content | Needed |
| --- | --- | --- |
| `0001-media-iris-decode-order-output-and-64-capture-buffers.patch` | iris decode-order output, 64 CAPTURE buffers | for VA-API hardware decode |
| `0002-media-iris-deblocking-filter-controls.patch` | iris deblocking filter controls (HFI gen2) | same |
| `0004-media-iris-preserve-timestamps-on-error-buffers.patch` | keep timestamps on error buffers | same; without it a corrupt frame makes the client wait for a sync timeout |
| `0005-media-i2c-s5kjn1-sheng-rename-sensor-model.patch` | `.driver.name` → `s5kjn1-sheng` | **recommended**, paired with the libcamera helper patch |

`0005` does not touch the DT compatible, only the I2C driver name, so it has zero
effect on the device tree. It comes from
[ianchb/sm8550-mainline#19](https://github.com/ianchb/sm8550-mainline/pull/19),
which is still open, hence the local copy.

The three iris patches come from phxinyang (rebased on strongtz's work) and Xilin Wu
(under `packaging/kernel/` in `FFT-infra/qualcomm-iris-vaapi`). **Be careful when
rebasing onto a new kernel**: in 7.3.x the SM8550 and Milos capability tables are
separate, so old hunks applied verbatim modify the wrong table; they must land in
`inst_fw_cap_sm8550_dec/enc`.

### 2.2 Required kernel configuration

```text
CONFIG_MEDIA_SUPPORT=m
CONFIG_MEDIA_CAMERA_SUPPORT=y
CONFIG_VIDEO_DEV=m
CONFIG_VIDEO_V4L2_I2C=y
CONFIG_VIDEO_V4L2_SUBDEV_API=y

CONFIG_VIDEO_QCOM_CAMSS=m
CONFIG_I2C_QCOM_CCI=m
CONFIG_VIDEO_CAMERA_SENSOR=y
CONFIG_VIDEO_OV32D40=m
CONFIG_VIDEO_S5KJN1_SHENG=m
# CONFIG_VIDEO_S5KJN1 is not set    ← don't build alongside the sheng one: compatibles collide

CONFIG_UDMABUF=y                    ← required by the software ISP

CONFIG_VIDEO_QCOM_IRIS=m            ← required for VA-API decode
```

`v4l2loopback` is out-of-tree and does not appear in `.config`.

### 2.3 Boot arguments

Fedora's extlinux entry actually uses:

```text
root=<your root spec> rootwait rw console=tty0 systemd.gpt_auto=no \
cryptomgr.notests systemd.show_status=auto loglevel=3 udmabuf.size_limit_mb=256
```

The camera-relevant one is `udmabuf.size_limit_mb=256`; `cryptomgr.notests` only
saves boot time.

### 2.4 Out-of-tree v4l2loopback

```bash
tar -xzf v4l2loopback-0.15.4.tar.gz
make -C <kernel tree> M=$PWD/v4l2loopback-0.15.4 \
     ARCH=arm64 LLVM=1 LOCALVERSION="-sm8550-g<sha>" modules

install -Dm644 v4l2loopback-0.15.4/v4l2loopback.ko \
    /usr/lib/modules/$(make -s -C <kernel tree> LOCALVERSION="-sm8550-g<sha>" kernelrelease)/extra/v4l2loopback.ko
depmod -a "$(uname -r)"
```

Key points:

- `LOCALVERSION` and `LLVM=1` must match the main kernel, or vermagic differs;
- if the kernel compresses modules (Fedora uses zstd), compress this `.ko` the same
  way, or `depmod`/`modprobe` will not find it;
- with DKMS, make sure the `MAKE` line in `dkms.conf` carries the same
  `LOCALVERSION`, and that the build directory points at this kernel's headers,
  not the distribution kernel's.

### 2.5 Packaging advice

- **Debian/Ubuntu**: package `v4l2loopback-dkms` in `debian/` with `dh_dkms` or a
  plain `dkms.conf`, and `Provides/Replaces` the distribution's package. Name the
  kernel package `linux-image-<ver>-sheng` with `Provides: linux-image` so update
  scripts do not get confused by the `-sm8550-gxxxx` suffix in `uname -r`.
- **Arch**: `v4l2loopback-dkms` is in extra; normal DKMS works. If the distribution
  kernel and this kernel coexist, make sure DKMS builds against the `sm8550` one.
- **General**: install `sm8550-xiaomi-sheng.dtb` where your distribution expects it
  (Arch: `/boot/dtbs/<krel>/qcom/`, Debian:
  `/usr/lib/linux-image-<krel>/qcom/`) and point the bootloader at it.

There are three ways to boot; pick one. **Kernel and DTB must come from the same
tree** either way:

1. **U-Boot `sysboot` (what Fedora does)**
   U-Boot reads `/boot/extlinux/extlinux.conf`; kernel and DTB live at fixed paths
   `/boot/sheng/vmlinuz` and `/boot/sheng/sheng.dtb`, so kernel upgrades do not
   touch the boot entry. The kernel package's `%posttrans` syncs both files and runs
   `depmod`.
2. **ABL booting the Linux kernel directly (no U-Boot)**
   ABL understands Android-format boot images: use `mkbootimg` to pack `Image`
   (plus an appended DTB when needed) into boot.img and flash it to the boot
   partition; the DTB can also live in the dtb partition.
   This path needs AOSP's `mkbootimg`; this repository no longer ships one.
   The cost is that **every kernel update has to regenerate and reflash the
   boot image**; you cannot just swap files in the rootfs, so the kernel package's
   boot hooks have to be replaced entirely.
3. **The distribution's own bootloader**
   Go through U-Boot's UEFI or extlinux and install kernel/DTB where that bootloader
   expects them; the rest is a normal arm64 machine.

None of the three affects the camera stack; they differ only in upgrade flow and in
how you roll back when something breaks.

---

## 3. libcamera

### 3.1 Why you have to package it yourself

Two reasons:

1. No libcamera release (0.7 or 0.8) has a `CameraSensorHelper` for `ov32d40` or
   `s5kjn1-sheng`;
2. Fedora 44/45 will eventually move from 0.7 to 0.8 (rawhide is already 0.8), so
   the Fedora side simply packages against 0.8 to avoid a second ABI migration.

The patch is version independent: it only appends two classes to the helper table,
so **adding it to your distribution's existing libcamera package** is enough. There
is no need to upgrade or backport all of libcamera for it. It is not a prerequisite
for streaming either: without it the gain conversion falls back to the default and
the stream gets visibly noisy. The patch touches
`src/ipa/libipa/camera_sensor_helper.cpp`:

```cpp
class CameraSensorHelperOv32d40 : public CameraSensorHelper
{
public:
	CameraSensorHelperOv32d40()
	{
		/* Gain register 0x3508 is a 16-bit code in 1/256 units. */
		gain_ = AnalogueGainLinear{ 1, 0, 0, 256 };
	}
};
REGISTER_CAMERA_SENSOR_HELPER("ov32d40", CameraSensorHelperOv32d40)

class CameraSensorHelperS5kjn1Sheng : public CameraSensorHelper
{
public:
	CameraSensorHelperS5kjn1Sheng()
	{
		/*
		 * The sheng driver exposes raw 1/32 gain codes (32 = 1x);
		 * the upstream s5kjn1 driver exposes real gains, so it must
		 * not use this helper.
		 */
		gain_ = AnalogueGainLinear{ 1, 0, 0, 32 };
	}
};
REGISTER_CAMERA_SENSOR_HELPER("s5kjn1-sheng", CameraSensorHelperS5kjn1Sheng)
```

The three gain models, which are easy to mix up when porting:

| Entity name | Driver | Gain register model | Helper to use |
| --- | --- | --- | --- |
| `ov32d40` | sheng front | 1/256 steps | the 1/256 helper added here |
| `s5kjn1-sheng` | sheng rear | raw codes, 32 = 1x | the 1/32 helper added here |
| `s5kjn1` | upstream rear driver | real gains 1..64 | upstream's identity helper |

**Do not** register the sheng helper as `"s5kjn1"`: it would collide with the
upstream driver, which should never use this model anyway.

### 3.2 Building

```bash
meson setup build \
  --buildtype=release \
  -Dv4l2=enabled \
  -Ddocumentation=disabled \
  -Dtest=false \
  -Dpipelines=simple,uvcvideo \
  -Dipas=softisp \
  -Dlc-compliance=disabled
meson compile -C build
```

Key points:

- **Do not cut the `simple` pipeline or the `softisp` IPA**; that is the only path
  that produces images on sheng;
- `-Dv4l2=enabled` produces `libcamerify` and `v4l2-compat.so`, a useful fallback
  for single-process applications that only speak V4L2;
- if your distribution ships 0.7, just add this patch to the existing package;
  there is no need to repack everything, and no reason to backport all of 0.8 for a
  version number.

### 3.3 Stripping and IPA signatures

When `src/ipa-priv-key.pem` exists in the source tree, every `ipa_*.so` gets a
matching `.sign` at install time. Stripping after `make install` invalidates the
signature. Fedora redefines `%__spec_install_post` to run the signing step after
strip:

```bash
src/ipa/ipa-sign-install.sh src/ipa-priv-key.pem \
    $RPM_BUILD_ROOT/usr/lib64/libcamera/ipa/ipa_*.so
```

On Debian put it after `override_dh_strip`, on Arch after the strip in `package()`.
Same logic either way: **strip first, then re-sign**.

### 3.4 Subpackages and files

Fedora's split can be copied:

| Subpackage | Key files |
| --- | --- |
| `libcamera` | `libcamera.so.<ver>`, `libcamera-base.so.<ver>`, `70-libcamera.rules` |
| `libcamera-ipa` | `/usr/lib64/libcamera/ipa/*.so(+.sign)`, `/usr/share/libcamera/ipa/` |
| `libcamera-gstreamer` | `/usr/lib64/gstreamer-1.0/libgstlibcamera.so` |
| `libcamera-tools` | `cam`, `libcamera-bug-report` |
| `libcamera-v4l2` | `libcamerify`, `v4l2-compat.so` |

`libcamerasrc` (used by path B) lives in `libcamera-gstreamer` and **must be
installed**.

### 3.5 First things to check when it breaks

```bash
cam -l                        # should list ov32d40 and s5kjn1-sheng
media-ctl -p -d /dev/media0   # are the entity names right?
cam -c1 -C10 --file=/tmp/%03d.raw   # grab raw directly, rule out upper layers
```

- Device enumerates but `cam` cannot open it → almost certainly IPA signature/strip;
  check `LIBCAMERA_LOG_LEVELS=*` or "signature is not valid" in `journalctl`;
- Frames come out but are visibly noisy (or wrongly bright/dark) → helper did not
  match; make sure the entity name equals the registered key exactly
  (`s5kjn1-sheng`, with the hyphen).

### 3.6 About upstream

This patch will not be accepted by libcamera upstream: the maintainers do not accept
AI-written submissions. Therefore:

- **do not** send another MR upstream; the answer is already clear;
- carry it as a downstream patch long-term, keeping the `Signed-off-by` and a note
  that it is AI-generated and not human-rewritten — that is more honest to users;
- if you ever want upstream support for these two sensors, someone has to **write a
  helper from scratch** that meets the contribution rules, cite the register manual
  in the commit message, and fix the sheng driver naming on the kernel side first.

---

## 4. pipewire-plugin-libcamera

You only need this if you use PipeWire **and** the distribution's SPA plugin was
built against a different libcamera ABI. How to tell:

```bash
ldd /usr/lib64/spa-0.2/libcamera/libspa-libcamera.so | grep libcamera
# expect the same version as the installed libcamera
```

Fedora 44/45's plugin is built against 0.7 and fails to load once 0.8 is installed,
so it gets rebuilt separately — this is the only extra work caused by moving to 0.8
early. **If the plugin already matches libcamera (you only added the patch and did
not change the version), skip this whole section.**

Rebuilding does not need all of PipeWire, only five files:

```bash
tar -xzf pipewire-<same version as installed>.tar.gz
cd pipewire-<ver>

SPA_INC="-Ispa/include -Ispa/include-private"
CFLAGS="$(pkg-config --cflags libcamera libdrm) -fPIC -D_REENTRANT \
        -fno-strict-aliasing -fno-strict-overflow -O2"

cc  $CFLAGS $SPA_INC -c spa/plugins/libcamera/libcamera.c -o libcamera.o
for s in libcamera-manager libcamera-device libcamera-source; do
    c++ $CFLAGS $SPA_INC -c spa/plugins/libcamera/$s.cpp -o $s.o
done
c++ -shared -o libspa-libcamera.so *.o \
    $(pkg-config --libs libcamera libdrm) -lpthread

install -Dm755 libspa-libcamera.so \
    /usr/lib64/spa-0.2/libcamera/libspa-libcamera.so
```

Notes:

- the source version must **match the installed PipeWire**, or the SPA headers and
  `libspa-0.2` disagree;
- the plugin only depends on `libcamera` + `libdrm`, not on PipeWire private symbols,
  so packaging it separately is safe;
- after installing, `pw-cli ls Node` should show two libcamera devices. If the
  plugin version does not match PipeWire, the SPA plugin fails to load and the
  `pipewire` log says "cannot load factory".

---

## 5. libva-v4l2-iris (optional, unrelated to the camera)

The kernel's `iris` V4L2 stateful codec needs the three patches from §2.1; the
userspace driver comes from
[FFT-infra/qualcomm-iris-vaapi](https://github.com/FFT-infra/qualcomm-iris-vaapi).
The Fedora package pins commit `0bf39a031d1860c526dd4e6523e9d5ea7180a50b`.

```bash
meson setup build --buildtype=release
meson compile -C build v4l2_drv_video

DESTDIR="$pkgdir" \
IRIS_INSTALL_PREFIX=/usr \
IRIS_VA_DRIVER_DIR=/usr/lib64/dri \
IRIS_SOURCE_COMMIT=<commit> \
IRIS_TRACKED_SOURCE_SHA256=<sha> \
IRIS_SOURCE_DIRTY=0 \
    sh scripts/install-system.sh build
```

Installed files:

| File | Purpose |
| --- | --- |
| `/usr/lib64/dri/v4l2_drv_video.so` | main driver |
| `/usr/lib64/dri/msm_drv_video.so`, `qcom_drv_video.so` | compatibility aliases |
| `/usr/bin/iris-device-check`, `iris-verify`, `iris-configure-clients` | diagnostics/config |
| `/usr/share/iris-vaapi/`, `/usr/lib/iris-vaapi/` | manifests and helper scripts |

Porting notes:

- **keep exactly one VA driver**. If your distribution already has `qcom-va-driver`
  or another package providing `msm_drv_video.so`, use `Conflicts`/`Obsoletes`, or
  `vainfo` behaviour becomes random;
- select at runtime with `LIBVA_DRIVER_NAME=v4l2` (or `msm`/`qcom`);
- `v4l-utils` is required (the diagnostics call `v4l2-ctl`); `libva-utils` and
  `mesa-vulkan-drivers` are optional;
- Fedora uses the `brp-strip` scripts plus `refresh-install-manifest.sh` to generate
  `install-manifest.txt`; replace them with your own strip flow and regenerate the
  manifest **after** stripping, or verification mismatches;
- verify: `vainfo` should list H.264/HEVC VLD decode profiles; then play a 4K HEVC
  clip and check `dmesg` for iris errors.

Do not forget the `0004` timestamp patch: without timestamps on error buffers,
`libva-v4l2` keeps waiting for sync, so players hang instead of dropping a frame.

---

## 6. sheng-camera: the libcamera → v4l2loopback bridge

Repository: [mumuxiao722/sheng-camera](https://github.com/mumuxiao722/sheng-camera)
(MIT); the Fedora package uses tag `v0.1.2`. It gives applications that only know
`/dev/video*` (browsers, Electron, some meeting software) two ordinary V4L2 devices:

| Device | Label | Camera |
| --- | --- | --- |
| `/dev/video40` | `Sheng Front` | `ov32d40` |
| `/dev/video41` | `Sheng Rear Main` | `s5kjn1-sheng` |

### 6.1 Design

- **On demand**: the sensor is started only when someone opens the device and
  stopped when the last reader closes, so it costs nothing at idle;
- fixed output `1280x720 YUYV`, bt601; the front camera gets
  `videoflip video-direction=horiz` so clients that ignore rotation still see an
  upright image;
- frames come out of `libcamerasrc`, go through `videoconvert` to YUY2, and are
  written to the loopback device with a single `write()` (one write = one frame,
  exactly `1280*720*2` bytes);
- slow readers drop frames instead of blocking, keeping latency low.

### 6.2 Version coupling with v4l2loopback (important)

The bridge uses a v4l2loopback private event to count active capture clients:

```c
#define CLIENT_USAGE (V4L2_EVENT_PRIVATE_START + 0x08e00000 + 1)
```

That constant appeared in v4l2loopback **0.13.0**, so the module minimum is 0.13.0;
Fedora packages 0.15.4. **This is a source-level coupling**: if v4l2loopback ever
changes the offset or the event layout, the bridge has to change with it. Put the
minimum into the package dependency where possible (e.g.
`Requires: v4l2loopback >= 0.13`).

### 6.3 Files to install

| File | Purpose |
| --- | --- |
| `/usr/libexec/sheng-camera` | the bridge itself |
| `/usr/lib/udev/rules.d/72-sheng-camera.rules` | load the module, start one instance per device, manage permissions |
| `/usr/lib/systemd/system/sheng-camera@.service` | one instance per `/dev/videoN` |
| `/usr/lib/modprobe.d/sheng-camera.conf` | loopback device parameters |
| `/etc/wireplumber/wireplumber.conf.d/50-sheng-camera.conf` | hide the loopback devices from PipeWire |

`modprobe.d` contents:

```text
options v4l2loopback devices=2 video_nr=40,41 \
    card_label="Sheng Front,Sheng Rear Main" \
    exclusive_caps=1,1 max_buffers=4
```

- `exclusive_caps=1` makes the device report output-only before the first write and
  capture-only afterwards, so ordinary applications do not mistake it for a
  write-only device;
- `max_buffers=4` pairs with the drop-instead-of-block policy;
- device numbers are hardcoded to 40/41. udev and WirePlumber match by **name**, so
  changing the numbers only requires syncing `modprobe.d`, this document and any
  script that hardcodes `video40/41`; the `video[01]` wildcard in non-systemd setups
  needs adjusting too.

The `udev` rule does three things:

1. on `v4l-subdev*` whose name matches `ov32d40 *` / `s5kjn1*`, run
   `kmod load v4l2loopback`;
2. on loopback devices named `Sheng Front|Sheng Rear Main`, set
   `SYSTEMD_WANTS+=sheng-camera@%k.service`;
3. based on `ID_V4L_CAPABILITIES`, use `0600` while the device is not yet in
   capture mode and `0660 + uaccess` after it switches.

### 6.4 Non-systemd distributions

`TAG+="systemd"`, `SYSTEMD_WANTS` and `uaccess` are all systemd-udev features.
Alpine (OpenRC), Void and friends need replacements:

- **Trigger**: keep `kmod load v4l2loopback` (`kmod` exists almost everywhere), or
  switch to static loading via `modules-load.d`;
- **Startup**: do not trigger on demand; run two processes at boot (one per camera).
  The sensor is still started/stopped by the bridge, so the power cost is
  acceptable;
- **Permissions**: just give the `video` group

  ```udev
  SUBSYSTEM=="video4linux", KERNEL=="video4[01]", \
      ATTR{name}=="Sheng Front|Sheng Rear Main", \
      GROUP="video", MODE="0660"
  ```

- **Hiding from PipeWire**: without WirePlumber 0.5 this configuration does not
  apply; the loopback devices then show up in PipeWire, which normally works fine
  and just adds two nodes.

### 6.5 What to change for another device/DT

The camera table in `sheng-camera.c` is **hardcoded DT paths**:

```c
{ "Sheng Front",     "/base/soc@0/cci@ac16000/i2c-bus@1/camera@10", "horiz" },
{ "Sheng Rear Main", "/base/soc@0/cci@ac15000/i2c-bus@1/camera@10", "identity" },
```

Changing platform, CCI numbering or sensor wiring means editing this table and
rebuilding. The most reliable source is the `camera-name` printed by `cam -l`
(it is in parentheses):

```bash
cam -l | grep -i 'ov32d40\|s5kjn1'
```

---

## 7. The rest of `sheng-device-support`

Fedora merges the camera bridge, keyboard authentication, charger mode, THP and
backlight into one `sheng-device-support` package. **Porting the camera stack does
not need the whole package**; `sheng-camera` can be packaged on its own. Split the
rest as needed:

| Component | Purpose | Related to the camera |
| --- | --- | --- |
| `sheng-camera` | path B bridge | yes |
| `xiaomi-sheng-keyboard-helper` | keyboard angle / mic mute | no |
| `sheng_devauth` | keyboard authentication | no |
| `xiaomi-charger-mode` | charger mode | no |
| `xiaomi-sheng-thp` | touch processing | no |
| `xiaomi-sheng-keyboard-backlight` | backlight sync | no |

If you copy Fedora's merged packaging, note its dependencies are **package-wide**:
`Requires: kernel-sm8550 >= …`, `Requires: libcamera-gstreamer`. Once the kernel
version changes the whole support package has to move with it. Splitting is easier
to maintain across distributions.

---

## 8. Per-distribution checklists

### 8.1 Arch Linux

| Component | Approach |
| --- | --- |
| Kernel | `linux-sheng` PKGBUILD from the sm8550-mainline tarball + 4 patches, `make LLVM=1` |
| v4l2loopback | extra's `v4l2loopback-dkms`, make sure DKMS builds against `linux-sheng` |
| libcamera | `libcamera-sheng`: `arch-meson` + patch, `-Dpipelines=simple,uvcvideo -Dipas=softisp` |
| pipewire plugin | nothing to do if it matches libcamera; otherwise `pipewire-libcamera-sheng` |
| VA-API | `libva-v4l2-iris`; when `libva-mesa-driver` coexists, select with `LIBVA_DRIVER_NAME` |
| Bridge | `sheng-camera`, files per §6.3 |

The two easiest things to miss in the PKGBUILD: re-signing IPA after strip, and
pinning `depends=('libcamera-sheng')` to a version range so a rolling update does
not swap in a libcamera without the helpers.

### 8.2 Debian / Ubuntu

- Kernel: `linux-image-<ver>-sheng` + `linux-headers-<ver>-sheng`; v4l2loopback as a
  `dkms` package;
- libcamera: just add the helper patch to the package of the version you already
  ship; **do not** backport all of 0.8 for these two helpers (its meson options and
  dependencies are heavier than 0.7 with zero benefit);
- mind the multiarch paths: plugins and drivers live under
  `/usr/lib/aarch64-linux-gnu/`, and `libspa-libcamera.so` goes into
  `…/spa-0.2/libcamera/`;
- `dbgsym` splitting breaks IPA signatures during `dh_strip`; re-sign afterwards;
- only if you really change the soname do you need a virtual package such as
  `Provides: libcamera0.8` to keep dependencies resolvable; if the version stays
  put, skip this.

### 8.3 openSUSE

- A `Kernel:*`-style OBS spec is a lot of work; rebasing the `kernel-default`
  `%build` flow is more practical;
- if libcamera is recent enough, only add the patch; note that openSUSE's `%meson`
  macro passes `-Dtest=false`;
- v4l2loopback as `v4l2loopback-kmp`; `%kernel_module_package` adds `LOCALVERSION`
  automatically, but the kernel package must export `Module.symvers`;
- the WirePlumber config directory is also `/etc/wireplumber/wireplumber.conf.d/`.

### 8.4 Alpine / postmarketOS

libcamera builds on musl (Alpine community has a package), but note:

- no systemd → adapt the udev rule and startup per §6.4; replace `uaccess` with the
  `video` group;
- `wireplumber.conf.d` does not apply, so the loopback devices show up in PipeWire;
- `v4l2loopback` may need packaging yourself (build it into the kernel package when
  DKMS is unavailable);
- postmarketOS needs `device-xiaomi-sheng` with DT and a boot chain (U-Boot or ABL
  direct boot) first; the camera stack is step two.

### 8.5 NixOS

- Override `libcamera` with an overlay: `patches = [ ./sheng-sensor-helpers.patch ]`,
  and make sure `-Dpipelines` / `-Dipas` include `simple` and `softisp`;
- **make the whole chain share one libcamera instance**: `pipewire` (with libcamera
  support), the libcamera plugin inside `gst_all_1.gst-plugins-base`, and
  `sheng-camera` must all be overridden to that libcamera, or you end up with "two
  sonames, two sets of IPAs";
- `sheng-camera` and the udev rule can be a NixOS module:
  `services.udev.extraRules` + `systemd.services."sheng-camera@".script`;
- IPA signatures are broken by strip during Nix's fixup as well; re-sign in
  `postFixup`.

---

## 9. Verification checklist

Work through it in order; it usually pins down which layer is broken.

```bash
# 1. kernel and modules
uname -r
lsmod | grep -E 'v4l2loopback|s5kjn1|ov32d40|camss|qcom_iris'

# 2. media topology
media-ctl -p -d /dev/media0 | grep -E 'entity|s5kjn1|ov32d40'
# the entity must be s5kjn1-sheng, not s5kjn1

# 3. libcamera on its own
cam -l
cam -c1 -C20 --file=/tmp/sheng-%03d.raw

# 4. GStreamer (the layer under path B)
gst-launch-1.0 libcamerasrc \
  camera-name=/base/soc@0/cci@ac15000/i2c-bus@1/camera@10 \
  ! video/x-raw,width=1280,height=720 ! videoconvert ! autovideosink

# 5. loopback devices
v4l2-ctl --list-devices
v4l2-ctl -d /dev/video41 --all | grep -E 'Card|Capabilities'

# 6. on-demand bridge
cat /dev/video41 > /dev/null &   # sheng-camera@video41.service should start
systemctl status 'sheng-camera@*'
kill %1                          # the instance should exit after the reader closes

# 7. VA-API
LIBVA_DRIVER_NAME=v4l2 vainfo
v4l2-ctl -d /dev/video<N> --list-formats-out   # iris decode node; find N with v4l2-ctl --list-devices
```

---

## 10. Symptoms → causes

| Symptom | Cause | Fix |
| --- | --- | --- |
| `cam -l` lists devices but cannot open | IPA signature broken by strip | re-run `ipa-sign-install.sh` after strip |
| one camera fine, the other noisy or wrongly exposed | only the kernel or only the libcamera patch applied | use both patches together |
| noisy image, brightness off | helper did not match; gain uses the default model | make the entity name match the helper key |
| `insmod v4l2loopback` complains about vermagic | module `LOCALVERSION`/toolchain differs | rebuild with the same kernel tree and `LLVM=1` |
| `/dev/video40/41` missing | module not loaded or `video_nr` conflict | check `modprobe.d` and `dmesg` |
| device exists but `write()` is short | format/stride is not packed 1280x720 YUYV | check `bytesperline` with `v4l2-ctl --all` |
| bridge restarts repeatedly | v4l2loopback < 0.13 or missing private event | upgrade the module |
| two extra cameras show up in PipeWire | WirePlumber 0.5 config not applied | put it in the right `conf.d` directory |
| player hangs on hardware decode | missing iris timestamp patch | apply `0004` |
| high-resolution capture fails | udmabuf too small or disabled | `CONFIG_UDMABUF=y` + `udmabuf.size_limit_mb=256` |

---

## 11. References

- Packaging: [GhfunNiHe/sheng-fedora-packages](https://github.com/GhfunNiHe/sheng-fedora-packages)
- Image/rootfs: [mumuxiao722/fedora-sheng](https://github.com/mumuxiao722/fedora-sheng)
- Kernel: [ianchb/sm8550-mainline](https://github.com/ianchb/sm8550-mainline)
  (sensor rename PR: [#19](https://github.com/ianchb/sm8550-mainline/pull/19))
- Bridge: [mumuxiao722/sheng-camera](https://github.com/mumuxiao722/sheng-camera)
- Loopback module: [umlaeute/v4l2loopback](https://github.com/umlaeute/v4l2loopback)
- VA-API driver: [FFT-infra/qualcomm-iris-vaapi](https://github.com/FFT-infra/qualcomm-iris-vaapi)
- Upstream issues and device notes (not in this repository): `fedora-sheng-notes/`
  (`initial-setup.md`, `package-audit.md`, `upstream-fedora-issues.md`)
