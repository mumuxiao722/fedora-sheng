# 把 sheng 的相机与视频栈移植到其他发行版

适用设备：Xiaomi Pad 6S Pro（代号 `sheng`，平台 SM8550）。
记录日期：2026-12-13。

English: [porting-other-distros.en.md](porting-other-distros.en.md)

目前只有 [fedora-sheng](https://github.com/mumuxiao722/fedora-sheng) 使用了下面这套组件，
参考实现在 [sheng-fedora-packages](https://github.com/GhfunNiHe/sheng-fedora-packages)。
本文说明每个组件解决什么问题、有哪些关键版本约束，以及 Arch / Debian / openSUSE /
Alpine / NixOS 上大致怎么落地。示例命令以“能跑通”为目标，包名和路径请按自己发行版的
规矩替换。

---

## 0. 这套组件到底在做什么

sheng 的主线内核（[ianchb/sm8550-mainline](https://github.com/ianchb/sm8550-mainline)）
已经能驱动 CAMSS + 两颗 raw sensor，但没有厂商 ISP 固件。因此图像只能走
**libcamera 的 `simple` pipeline（软件 ISP）**，而不是 Android 那套 camss + 厂商 HAL。

由此产生两条互相独立的输出通路：

```text
                    ┌─ 通路 A：桌面/portal ────────────────────────────┐
ov32d40 (前摄) ─┐   │  PipeWire ─ libspa-libcamera.so ─ libcamera      │
                ├─ CAMSS ─ libcamera(simple + softisp) ─┤              │
s5kjn1-sheng ───┘   │  xdg-desktop-portal / GNOME Camera / KDE         │
   (后摄)           └──────────────────────────────────────────────────┘

                    ┌─ 通路 B：只认 /dev/video* 的应用 ────────────────┐
                    │  sheng-camera ── libcamerasrc ─ libcamera        │
                    │      │                                           │
                    │      └─> v4l2loopback ─> /dev/video40 (前摄)     │
                    │                          /dev/video41 (后摄)     │
                    └──────────────────────────────────────────────────┘

  通路 C（与相机无关）：iris V4L2 解码/编码 ─ libva-v4l2-iris ─ VA-API
```

| 组件 | 作用 | 最小可用集合里的必需性 |
| --- | --- | --- |
| 内核 `sm8550-mainline` + 补丁 | CAMSS / sensor / iris 驱动 | **必需** |
| `v4l2loopback` 树外模块 | 通路 B 的虚拟摄像头 | 只有需要 `/dev/video40/41` 时必需 |
| `libcamera` + sensor helper 补丁（0.7 / 0.8 均可） | 不带 helper 也能出图，但视频流会有噪点 | **必需**（补丁建议加） |
| `pipewire-plugin-libcamera` | 通路 A 的 SPA 插件 | 桌面环境必需；无 PipeWire 可跳过 |
| `libva-v4l2-iris` | 硬件视频解码（VA-API） | 与相机无关，独立可选 |
| `sheng-camera` | libcamera → v4l2loopback 桥 | 只有通路 B 需要 |
| `sheng-device-support` 的其余部分 | 键盘、充电、传感器等 | 与相机无关 |

只想让 `cam`/GStreamer 出图，只需要**内核 + libcamera** 两项。剩下的都是“给普通桌面
应用用”的适配层。

---

## 1. 先读：五个关键约束

这五条决定了移植的先后顺序，踩坑基本都出在这里。

1. **建议给 libcamera 加 sensor helper 补丁；版本 0.7 / 0.8 都可以，不加也能出图。**
   不带 helper 时 libcamera 退回默认增益模型：取景正常，但增益换算不对，
   自动增益会把画面拉得过亮或过暗，暗部噪点明显。
   补丁只是在 `src/ipa/libipa/camera_sensor_helper.cpp` 末尾追加两个 helper，
   不依赖 0.8 才有的 API，0.7 的同一文件上下文完全一致，直接打就行。
   Fedora 的 spec 直接按 0.8 出，是提前对齐：Fedora 44/45 迟早会从 0.7 升到 0.8，
   rawhide 本来就是 0.8，先按 0.8 打包可以省掉将来一次 ABI 迁移，而不是这颗 sensor
   要求 0.8。移植时**尽量跟着发行版自带的版本走**，只加补丁，避免为了两句 helper
   引入一整套 ABI 变更。
   真正要保证的是版本一致：所有链接 libcamera 的组件（PipeWire SPA 插件、
   GStreamer 的 `libgstlibcamera.so`、qcam 等）必须与 libcamera 同版本；
   一旦 soname 变化（0.7 ↔ 0.8），这些组件都要重编。

2. **sensor 的 media entity 名就是 helper 的查表键。**
   补丁把 sheng 侧的驱动 `driver.name` 从 `s5kjn1` 改成 `s5kjn1-sheng`，
   helper 才能按名字区分两套增益语义。**内核补丁和 libcamera 补丁要配套使用**：
   只打一个，前/后摄会一个正常、另一个明显噪点或亮度异常。

3. **`v4l2loopback` 要 ≥ 0.13.0，且与内核 vermagic 完全一致。**
   `sheng-camera` 依赖 0.13.0 引入的私有事件（见 §6.2）。树外模块必须用**同一份
   内核树、同一套工具链、同一个 `LOCALVERSION`** 编译，否则 `insmod` 直接失败。
   Fedora 的做法是把它塞进内核包本身（`/usr/lib/modules/<krel>/extra/`），
   其他发行版用 DKMS/akmods 也可以，但要确认构建时拿到的是这份内核的
   `Module.symvers`。

4. **libcamera 的 IPA 模块会被签名，strip 会让签名失效。**
   源码树里带 IPA 私钥（`src/ipa-priv-key.pem`，发行版 tarball 通常包含）时，
   安装后 `ipa-sign-install.sh` 会给每个 `ipa_*.so` 生成 `.sign`。打包流程里的 strip
   跑在 `make install` 之后，会把签名弄坏，libcamera 随后**静默跳过**这些 IPA，
   表现就是“能枚举、打不开”。Fedora 在 `%__spec_install_post` 里重新签名；
   其他发行版要么在 strip 后重跑签名，要么删掉私钥让构建不签名（等于关掉模块校验，
   不建议）。

5. **内核 cmdline 需要有 `udmabuf.size_limit_mb=256`，且 `CONFIG_UDMABUF=y`。**
   `simple` pipeline 的软件 ISP 靠 udmabuf 做零拷贝；不给够大小会在高分辨率下
   分配失败。

---

## 2. 内核

### 2.1 源码与补丁

基线：`ianchb/sm8550-mainline` tag `7.3.4`，配置取自同 tag 的 `sm8550.config`，
再叠加一个本地 `extra.config`（Fedora 那份只加了 netfilter 和 SELinux，移植时可忽略）。

| 补丁 | 内容 | 必需性 |
| --- | --- | --- |
| `0001-media-iris-decode-order-output-and-64-capture-buffers.patch` | iris 解码顺序输出、64 个 CAPTURE buffer | 用 VA-API 硬解时需要 |
| `0002-media-iris-deblocking-filter-controls.patch` | iris 去块滤波控件（HFI gen2） | 同上 |
| `0004-media-iris-preserve-timestamps-on-error-buffers.patch` | 错误 buffer 保留时间戳 | 同上，否则坏帧会让客户端等到同步超时 |
| `0005-media-i2c-s5kjn1-sheng-rename-sensor-model.patch` | `.driver.name` → `s5kjn1-sheng` | **建议**，并配 libcamera 的 helper 补丁 |

`0005` 并没有改 DT compatible，只改 I2C 驱动名，因此对设备树零影响；它来自
[ianchb/sm8550-mainline#19](https://github.com/ianchb/sm8550-mainline/pull/19)，
目前仍是 open 状态，所以需要本地携带。

三个 iris 补丁的来源分别是 phxinyang（基于 strongtz 的改动重基）和 Xilin Wu
（`FFT-infra/qualcomm-iris-vaapi` 的 `packaging/kernel/` 下）。**重基到新内核版本时
要特别注意**：7.3.x 里 SM8550 和 Milos 的 capability 表已经分开，老 hunk 直接套会
改错表，必须落到 `inst_fw_cap_sm8550_dec/enc`。

### 2.2 必需的内核配置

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
# CONFIG_VIDEO_S5KJN1 is not set    ← 别和 sheng 版同时编，compatible 会冲突

CONFIG_UDMABUF=y                    ← 软件 ISP 必需

CONFIG_VIDEO_QCOM_IRIS=m            ← VA-API 硬解需要
```

`v4l2loopback` 是树外的，不在 `.config` 里。

### 2.3 启动参数

Fedora 的 extlinux 条目里实际用的是：

```text
root=<你的 root 参数> rootwait rw console=tty0 systemd.gpt_auto=no \
cryptomgr.notests systemd.show_status=auto loglevel=3 udmabuf.size_limit_mb=256
```

其中与相机强相关的是 `udmabuf.size_limit_mb=256`；`cryptomgr.notests` 只是省启动时间。

### 2.4 树外 v4l2loopback

```bash
tar -xzf v4l2loopback-0.15.4.tar.gz
make -C <内核源码> M=$PWD/v4l2loopback-0.15.4 \
     ARCH=arm64 LLVM=1 LOCALVERSION="-sm8550-g<sha>" modules

install -Dm644 v4l2loopback-0.15.4/v4l2loopback.ko \
    /usr/lib/modules/$(make -s -C <内核源码> LOCALVERSION="-sm8550-g<sha>" kernelrelease)/extra/v4l2loopback.ko
depmod -a "$(uname -r)"
```

要点：

- `LOCALVERSION` 和 `LLVM=1` 必须与主内核一致，否则 vermagic 不匹配；
- 内核若压缩模块（Fedora 用 zstd），这个 `.ko` 也要按同样方式压缩，否则
  `depmod`/`modprobe` 找不到；
- 用 DKMS 时，确认 `dkms.conf` 里的 `MAKE` 带了相同的 `LOCALVERSION`，
  并且构建目录指向这份内核的 headers，而不是发行版官方内核。

### 2.5 打包建议

- **Debian/Ubuntu**：`debian/` 里用 `dh_dkms` 或直接 `dkms.conf` 打包
  `v4l2loopback-dkms`，并 `Provides/Replaces` 发行版的同名包；内核包本身建议
  按 `linux-image-<ver>-sheng` 命名并 `Provides: linux-image`，
  避免 `uname -r` 里的 `-sm8550-gxxxx` 后缀被更新脚本认错。
- **Arch**：`v4l2loopback-dkms` 已在 extra，正常 DKMS 即可；若发行版内核与本内核
  并存，务必确认 DKMS 针对 `sm8550` 这份构建。
- **通用**：把 `sm8550-xiaomi-sheng.dtb` 装到发行版习惯的位置
  （Arch 是 `/boot/dtbs/<krel>/qcom/`，Debian 是 `/usr/lib/linux-image-<krel>/qcom/`），
  再在 bootloader 配置里指向它。

引导方式有三种，选一种即可，**kernel 和 DTB 必须来自同一棵树**：

1. **U-Boot `sysboot`（Fedora 当前用法）**
   U-Boot 读 `/boot/extlinux/extlinux.conf`，kernel/DTB 固定放在
   `/boot/sheng/vmlinuz`、`/boot/sheng/sheng.dtb`，升级内核不用改引导条目，
   内核包的 `%posttrans` 负责同步这两个文件和 `depmod`。
2. **ABL 直接引导 Linux 内核（不经过 U-Boot）**
   ABL 认 Android 格式的 boot 镜像：用 `mkbootimg` 把 `Image`（以及需要时
   append 的 DTB）打成 boot.img 刷进 boot 分区，DTB 也可以单独放 dtb 分区。
   这条路需要 AOSP 的 `mkbootimg`（本仓库已不再附带）。
   代价是**每次内核更新都要重新生成并刷写 boot 镜像**，不能只在 rootfs 里换文件，
   所以内核包里的引导钩子要整个换掉。
3. **发行版自己的 bootloader**
   走 U-Boot 提供的 UEFI 或 extlinux 即可，把 kernel/DTB 装到该 bootloader
   期望的位置，其余与普通 arm64 机器相同。

三者对相机栈没有影响，差别只在升级流程和出问题时怎么回滚。

---

## 3. libcamera

### 3.1 为什么要自己打包

两件事：

1. 发行版自带的 libcamera（0.7 或 0.8）里都没有 `ov32d40` / `s5kjn1-sheng` 的
   `CameraSensorHelper`；
2. Fedora 44/45 迟早会从 0.7 升到 0.8（rawhide 已经是 0.8），所以 Fedora 侧干脆
   直接以 0.8 为基线打包，省掉将来再迁移一次 ABI。

补丁本身和版本无关，只往 helper 表末尾追加两个类，因此**给发行版现有的 libcamera
包加补丁**就够了，不需要为了它升级或 backport 整个 libcamera。补丁不是出图的前提：
不加也能取景，只是增益换算走默认模型，视频流会有明显噪点。补丁改的是
`src/ipa/libipa/camera_sensor_helper.cpp`：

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

三种增益语义的对应关系，移植时别搞混：

| entity 名 | 驱动 | 增益寄存器语义 | 该用哪个 helper |
| --- | --- | --- | --- |
| `ov32d40` | sheng 前摄 | 1/256 步进 | 本补丁新增的 1/256 |
| `s5kjn1-sheng` | sheng 后摄 | 原始码，32 = 1x | 本补丁新增的 1/32 |
| `s5kjn1` | 上游后摄驱动 | 真实增益 1..64 | upstream 的 identity helper |

**不要**把 sheng 的 helper 注册成 `"s5kjn1"`：那会和上游驱动撞名，
而且上游驱动本来就不该用这个模型。

### 3.2 构建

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

关键点：

- **`simple` pipeline 和 `softisp` IPA 不能裁掉**，这是 sheng 唯一的出图路径；
- `-Dv4l2=enabled` 会产出 `libcamerify` 和 `v4l2-compat.so`，方便给只认 V4L2 的
  单进程应用兜底；
- 若发行版自带 0.7，直接给现有包加这个 patch 即可，不必整体重打包，
  也不要为了版本号去 backport 整套 0.8。

### 3.3 strip 与 IPA 签名

源码树里存在 `src/ipa-priv-key.pem` 时，安装阶段每个 `ipa_*.so` 都会有配套的 `.sign`。
打包流程在 `make install` 之后做 strip 会使签名失效。Fedora 的做法是重定义
`%__spec_install_post`，在 strip 之后执行：

```bash
src/ipa/ipa-sign-install.sh src/ipa-priv-key.pem \
    $RPM_BUILD_ROOT/usr/lib64/libcamera/ipa/ipa_*.so
```

Debian 放在 `override_dh_strip` 之后、Arch 放在 `package()` 里 strip 之后，
逻辑相同：**先 strip，再重签**。

### 3.4 子包与文件

Fedora 的拆法可以照抄：

| 子包 | 关键文件 |
| --- | --- |
| `libcamera` | `libcamera.so.<ver>`、`libcamera-base.so.<ver>`、`70-libcamera.rules` |
| `libcamera-ipa` | `/usr/lib64/libcamera/ipa/*.so(+.sign)`、`/usr/share/libcamera/ipa/` |
| `libcamera-gstreamer` | `/usr/lib64/gstreamer-1.0/libgstlibcamera.so` |
| `libcamera-tools` | `cam`、`libcamera-bug-report` |
| `libcamera-v4l2` | `libcamerify`、`v4l2-compat.so` |

`libcamerasrc`（通路 B 用）在 `libcamera-gstreamer` 里，**必须装**。

### 3.5 出问题时先看这里

```bash
cam -l                        # 应看到 ov32d40 / s5kjn1-sheng 两个 camera
media-ctl -p -d /dev/media0   # entity 名对不对
cam -c1 -C10 --file=/tmp/%03d.raw   # 直接抓 raw，排除上层因素
```

- 枚举到设备但 `cam` 打不开 → 十有八九是 IPA 签名/strip 问题，看
  `LIBCAMERA_LOG_LEVELS=*` 或 `journalctl` 里的 “signature is not valid”；
- 能出图但画面有明显噪点（或偏亮/偏暗）→ helper 没匹配上，确认 entity 名与注册键完全一致
  （`s5kjn1-sheng`，带连字符）。

### 3.6 关于上游

这个 patch 不会被 libcamera 上游接受：维护者不接受由 AI 撰写的提交。所以：

- **不要**再往上发 MR，结论已经明确；
- 作为下游补丁长期携带，保留 `Signed-off-by` 和“AI 生成、未经人工重写”的说明，
  对下游用户更诚实；
- 如果将来想让上游支持这两颗 sensor，需要有人**从零手写**一份符合提交规范的
  helper，并在 commit message 里给出寄存器手册依据，同时把 sheng 驱动命名问题
  作为前置条件一并在内核侧解决。

---

## 4. pipewire-plugin-libcamera

只有在你用 PipeWire、且发行版自带的 SPA 插件是**针对别的 libcamera ABI** 编译的
时候才需要。判断方法：

```bash
ldd /usr/lib64/spa-0.2/libcamera/libspa-libcamera.so | grep libcamera
# 期望与已安装的 libcamera 同版本
```

Fedora 44/45 的插件是 0.7 编的，换成 0.8 之后插件直接加载失败，
所以单独重编一份——这正是“提前对齐 0.8”带来的唯一额外工作。
**如果插件已经和 libcamera 同版本（自己只加补丁、没动版本），整节都可以跳过。**

重编不需要整个 PipeWire，只要五个文件：

```bash
tar -xzf pipewire-<与已安装版本相同的版本>.tar.gz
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

注意事项：

- 源码版本要**与实际安装的 PipeWire 一致**，SPA 头文件和 `libspa-0.2` 才匹配；
- 插件只依赖 `libcamera` + `libdrm`，不依赖 PipeWire 私有符号，所以独立成包是安全的；
- 装好后 `pw-cli ls Node` 里应出现两个 libcamera 设备。若插件版本与 PipeWire
  不符，表现为 SPA 插件加载失败、`pipewire` 日志里报 “cannot load factory”。

---

## 5. libva-v4l2-iris（可选，与相机无关）

内核里的 `iris` V4L2 stateful 编解码器需要三个补丁（见 §2.1），用户态驱动来自
[FFT-infra/qualcomm-iris-vaapi](https://github.com/FFT-infra/qualcomm-iris-vaapi)。
Fedora 包的 commit 是 `0bf39a031d1860c526dd4e6523e9d5ea7180a50b`。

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

装出来的文件：

| 文件 | 说明 |
| --- | --- |
| `/usr/lib64/dri/v4l2_drv_video.so` | 主驱动 |
| `/usr/lib64/dri/msm_drv_video.so`、`qcom_drv_video.so` | 兼容别名 |
| `/usr/bin/iris-device-check`、`iris-verify`、`iris-configure-clients` | 诊断/配置 |
| `/usr/share/iris-vaapi/`、`/usr/lib/iris-vaapi/` | 清单与辅助脚本 |

移植要点：

- **只保留一个 VA 驱动**。发行版若已有 `qcom-va-driver` 或别的包提供
  `msm_drv_video.so`，必须 `Conflicts`/`Obsoletes`，否则 `vainfo` 行为随机；
- 运行时用 `LIBVA_DRIVER_NAME=v4l2`（或 `msm`/`qcom`）选择；
- 需要 `v4l-utils`（诊断脚本会调 `v4l2-ctl`），可选 `libva-utils`、`mesa-vulkan-drivers`；
- Fedora 用 `brp-strip` 系列脚本 + `refresh-install-manifest.sh` 生成
  `install-manifest.txt`；其他发行版换成自己的 strip 流程，并让 manifest 在 strip
  **之后**重新生成，否则校验会对不上；
- 验证：`vainfo` 应列出 H.264/HEVC 的 VLD 解码 profile；
  再跑一段 4K HEVC 看 `dmesg` 里有没有 iris 报错。

`0004` 那个时间戳补丁不要漏：坏帧不保留时间戳时，`libva-v4l2` 会一直等同步，
表现为播放器卡死而不是跳帧。

---

## 6. sheng-camera：libcamera → v4l2loopback 桥

仓库：[mumuxiao722/sheng-camera](https://github.com/mumuxiao722/sheng-camera)（MIT），
Fedora 包里是 tag `v0.1.2`。它给只认 `/dev/video*` 的应用（浏览器、Electron、部分
会议软件）提供两个普通 V4L2 设备：

| 设备 | 标签 | 相机 |
| --- | --- | --- |
| `/dev/video40` | `Sheng Front` | `ov32d40` |
| `/dev/video41` | `Sheng Rear Main` | `s5kjn1-sheng` |

### 6.1 设计要点

- **按需启动**：有人打开设备才拉起 sensor，最后一个读者关闭就停掉，平时不占功耗；
- 输出固定 `1280x720 YUYV`、bt601，前摄做 `videoflip video-direction=horiz`，
  让不读 rotation 的客户端也能拿到正向画面；
- 帧从 `libcamerasrc` 出来，经 `videoconvert` 到 YUY2，再用一次 `write()` 写进
  环回设备（一个 write = 一帧，长度必须正好 `1280*720*2`）；
- 慢读者丢帧而不是阻塞，保证“实时优先”。

### 6.2 与 v4l2loopback 的版本耦合（重要）

桥接靠 v4l2loopback 的私有事件判断“当前有几个 capture 端在用”：

```c
#define CLIENT_USAGE (V4L2_EVENT_PRIVATE_START + 0x08e00000 + 1)
```

这个常量在 v4l2loopback **0.13.0** 引入，所以模块最低 0.13.0；Fedora 包 0.15.4。
**这是源码级耦合**：如果将来 v4l2loopback 改了偏移或事件布局，桥接要跟着改，
打包时最好把版本下限写进依赖（例如 `Requires: v4l2loopback >= 0.13`）。

### 6.3 需要安装的文件

| 文件 | 作用 |
| --- | --- |
| `/usr/libexec/sheng-camera` | 桥接主程序 |
| `/usr/lib/udev/rules.d/72-sheng-camera.rules` | 加载模块、按设备名启动实例、管权限 |
| `/usr/lib/systemd/system/sheng-camera@.service` | 每个 `/dev/videoN` 一个实例 |
| `/usr/lib/modprobe.d/sheng-camera.conf` | 环回设备参数 |
| `/etc/wireplumber/wireplumber.conf.d/50-sheng-camera.conf` | 把环回设备从 PipeWire 里藏掉 |

`modprobe.d` 内容：

```text
options v4l2loopback devices=2 video_nr=40,41 \
    card_label="Sheng Front,Sheng Rear Main" \
    exclusive_caps=1,1 max_buffers=4
```

- `exclusive_caps=1` 让设备在第一次写入前只报 output、写入后只报 capture，
  这样普通应用不会把它误判成“只能写”的设备；
- `max_buffers=4` 配合“丢帧不阻塞”的策略；
- 设备号写死 40/41。udev 和 WirePlumber 都按**名字**匹配，所以换号时只需要同步
  `modprobe.d`、本文档和任何写死 `video40/41` 的脚本；但非 systemd 方案里的
  `video[01]` 通配也要跟着调整。

`udev` 规则做了三件事：

1. 看到 `v4l-subdev*` 且名字匹配 `ov32d40 *` / `s5kjn1*` 时 `kmod load v4l2loopback`；
2. 环回设备名匹配 `Sheng Front|Sheng Rear Main` 时
   `SYSTEMD_WANTS+=sheng-camera@%k.service`；
3. 按 `ID_V4L_CAPABILITIES` 在“未切换到 capture”时给 `0600`、
   切换后给 `0660 + uaccess`。

### 6.4 非 systemd 发行版怎么办

规则里的 `TAG+="systemd"`、`SYSTEMD_WANTS`、`uaccess` 都是 systemd-udev 的东西。
Alpine（OpenRC）、Void 之类需要替换：

- **触发**：保留 `kmod load v4l2loopback`（`kmod` 在大多数发行版都有），
  或改成 `modules-load.d` 静态加载；
- **启动**：不要按需触发，改成开机常驻两个进程
  （前摄一个、后摄一个），sensor 仍由桥接自己按需开关，
  功耗影响可接受；
- **权限**：直接给 `video` 组

  ```udev
  SUBSYSTEM=="video4linux", KERNEL=="video4[01]", \
      ATTR{name}=="Sheng Front|Sheng Rear Main", \
      GROUP="video", MODE="0660"
  ```

- **PipeWire 隐藏**：没有 WirePlumber 0.5 的话，这段配置不生效；
  此时环回设备会出现在 PipeWire 里，通常不影响使用，只是多出两个节点。

### 6.5 换设备/换 DT 时必须改的地方

`sheng-camera.c` 里的相机表是**硬编码的 DT 路径**：

```c
{ "Sheng Front",     "/base/soc@0/cci@ac16000/i2c-bus@1/camera@10", "horiz" },
{ "Sheng Rear Main", "/base/soc@0/cci@ac15000/i2c-bus@1/camera@10", "identity" },
```

换平台、改 CCI 编号、换 sensor 挂载位置，都要同步改这里并重新编译。
用 `cam -l` 打印的 `camera-name` 最可靠（在括号里）：

```bash
cam -l | grep -i 'ov32d40\|s5kjn1'
```

---

## 7. `sheng-device-support` 里的其余组件

Fedora 把相机桥、键盘认证、充电模式、THP、背光等合并进一个
`sheng-device-support` 包。**移植相机栈不需要整个包**，`sheng-camera` 完全可以
单独打包；其余部分按需拆：

| 组件 | 用途 | 与相机的关系 |
| --- | --- | --- |
| `sheng-camera` | 通路 B 桥接 | 直接相关 |
| `xiaomi-sheng-keyboard-helper` | 键盘角度/麦克风静音 | 无 |
| `sheng_devauth` | 键盘认证 | 无 |
| `xiaomi-charger-mode` | 充电模式 | 无 |
| `xiaomi-sheng-thp` | 触控 | 无 |
| `xiaomi-sheng-keyboard-backlight` | 背光同步 | 无 |

如果照 Fedora 合并打包，注意它的依赖是**整包级**的：`Requires: kernel-sm8550 >= …`、
`Requires: libcamera-gstreamer`，一旦内核换版本，整个设备支持包都要跟着升。
拆开更利于其他发行版维护。

---

## 8. 各发行版落地清单

### 8.1 Arch Linux

| 组件 | 做法 |
| --- | --- |
| 内核 | `linux-sheng` PKGBUILD，源用 sm8550-mainline tarball + 4 个 patch，`make LLVM=1` |
| v4l2loopback | 用 extra 里的 `v4l2loopback-dkms`，确认 DKMS 针对 `linux-sheng` 构建 |
| libcamera | `libcamera-sheng`，`arch-meson` + patch，`-Dpipelines=simple,uvcvideo -Dipas=softisp` |
| pipewire 插件 | 插件与 libcamera 同版本时无需处理；否则 `pipewire-libcamera-sheng` |
| VA-API | `libva-v4l2-iris`，注意与 `libva-mesa-driver` 并存时用 `LIBVA_DRIVER_NAME` 选择 |
| 桥接 | `sheng-camera`，文件按 §6.3 安装 |

PKGBUILD 里最容易漏的两件事：strip 后重签 IPA；`depends=('libcamera-sheng')`
要写死版本区间，避免滚动更新把 libcamera 换成不带 helper 的版本。

### 8.2 Debian / Ubuntu

- 内核：`linux-image-<ver>-sheng` + `linux-headers-<ver>-sheng`，
  v4l2loopback 用 `dkms` 包；
- libcamera：直接给发行版现有版本的包加 helper 补丁即可；**不要**为了这两句 helper
  去 backport 整个 0.8（meson 选项和依赖都比 0.7 高，收益为零）；
- 注意 multiarch 路径：插件和驱动都在 `/usr/lib/aarch64-linux-gnu/` 下，
  `libspa-libcamera.so` 要落到 `…/spa-0.2/libcamera/`；
- `dbgsym` 拆分会在 `dh_strip` 阶段破坏 IPA 签名，务必在之后重签；
- 只有确实要动 soname 时，才需要 `Provides: libcamera0.8` 之类的虚拟包来避免依赖解不开；
  版本不动就不需要这一步。

### 8.3 openSUSE

- 内核走 OBS 的 `Kernel:*` 风格 spec 工作量较大，更实际的是用
  `kernel-default` 的 `%build` 流程改基；
- libcamera 已较新时只加 patch，注意 openSUSE 的 `%meson` 宏会带 `-Dtest=false`；
- v4l2loopback 用 `v4l2loopback-kmp`，KMP 的 `%kernel_module_package` 会自动带
  `LOCALVERSION`，但要求内核包导出 `Module.symvers`；
- WirePlumber 配置目录同样是 `/etc/wireplumber/wireplumber.conf.d/`。

### 8.4 Alpine / postmarketOS

musl 环境能编 libcamera（Alpine community 有包），但要注意：

- 没有 systemd → 按 §6.4 改 udev 规则与启动方式；`uaccess` 换成 `video` 组；
- `wireplumber.conf.d` 不生效，环回设备会出现在 PipeWire 里；
- `v4l2loopback` 可能要自己打包（DKMS 不可用时直接编进内核包）；
- postmarketOS 需要先有 `device-xiaomi-sheng` 的 DT 和引导链（U-Boot 或 ABL 直启），
  相机栈是第二步的事。

### 8.5 NixOS

- 用 overlay 覆盖 `libcamera`：`patches = [ ./sheng-sensor-helpers.patch ]`，
  并把 `-Dpipelines` / `-Dipas` 加上 `simple`、`softisp`；
- **确保整条链共用同一个 libcamera 实例**：`pipewire`（开启 libcamera 支持）、
  `gst_all_1.gst-plugins-base` 里的 libcamera 插件、以及 `sheng-camera`，
  都必须 override 到这份 libcamera，否则会出现“两个 soname、两套 IPA”；
- `sheng-camera` 与 udev 规则可以写成 NixOS module，
  `services.udev.extraRules` + `systemd.services."sheng-camera@".script`；
- IPA 签名在 Nix 的 fixup 阶段同样会被 strip 破坏，需要在
  `postFixup` 里重签。

---

## 9. 验证清单

按顺序做完，基本能定位到是哪一层的问题。

```bash
# 1. 内核与模块
uname -r
lsmod | grep -E 'v4l2loopback|s5kjn1|ov32d40|camss|qcom_iris'

# 2. media 拓扑
media-ctl -p -d /dev/media0 | grep -E 'entity|s5kjn1|ov32d40'
# entity 名必须是 s5kjn1-sheng，不是 s5kjn1

# 3. libcamera 直接出图
cam -l
cam -c1 -C20 --file=/tmp/sheng-%03d.raw

# 4. GStreamer（通路 B 的底层）
gst-launch-1.0 libcamerasrc \
  camera-name=/base/soc@0/cci@ac15000/i2c-bus@1/camera@10 \
  ! video/x-raw,width=1280,height=720 ! videoconvert ! autovideosink

# 5. 环回设备
v4l2-ctl --list-devices
v4l2-ctl -d /dev/video41 --all | grep -E 'Card|Capabilities'

# 6. 桥接按需启动
cat /dev/video41 > /dev/null &   # 应看到 sheng-camera@video41.service 起来
systemctl status 'sheng-camera@*'
kill %1                          # 关掉读者后实例应自行退出

# 7. VA-API
LIBVA_DRIVER_NAME=v4l2 vainfo
v4l2-ctl -d /dev/video<N> --list-formats-out   # iris 解码节点，N 用 v4l2-ctl --list-devices 查
```

---

## 10. 常见症状 → 原因

| 症状 | 原因 | 处理 |
| --- | --- | --- |
| `cam -l` 有设备，打不开 | IPA 签名被 strip 破坏 | strip 后重跑 `ipa-sign-install.sh` |
| 一个相机正常、另一个有噪点或亮度不对 | 只打了内核补丁或只打了 libcamera 补丁 | 两个补丁配套使用 |
| 画面有噪点、亮度异常 | helper 没匹配上，增益按默认模型换算 | 确认 entity 名与 helper 键一致 |
| `insmod v4l2loopback` 报 vermagic | 模块与内核 `LOCALVERSION`/工具链不一致 | 用同一内核树和 `LLVM=1` 重编 |
| `/dev/video40/41` 不存在 | 模块没加载或 `video_nr` 冲突 | 检查 `modprobe.d` 与 `dmesg` |
| 设备存在但 `write()` 短写 | 像素格式/stride 不是紧凑 1280x720 YUYV | 用 `v4l2-ctl --all` 确认 `bytesperline` |
| 桥接进程反复重启 | v4l2loopback < 0.13 或缺私有事件 | 升级模块 |
| PipeWire 里多出两个摄像头 | WirePlumber 0.5 配置未生效 | 放到正确的 `conf.d` 目录 |
| 播放器硬解卡死 | 缺 iris 时间戳补丁 | 打 `0004` |
| 高分辨率出图失败 | udmabuf 太小或未启用 | `CONFIG_UDMABUF=y` + `udmabuf.size_limit_mb=256` |

---

## 11. 参考

- 打包：[GhfunNiHe/sheng-fedora-packages](https://github.com/GhfunNiHe/sheng-fedora-packages)
- 镜像/rootfs：[mumuxiao722/fedora-sheng](https://github.com/mumuxiao722/fedora-sheng)
- 内核：[ianchb/sm8550-mainline](https://github.com/ianchb/sm8550-mainline)
  （sensor 改名 PR：[#19](https://github.com/ianchb/sm8550-mainline/pull/19)）
- 桥接：[mumuxiao722/sheng-camera](https://github.com/mumuxiao722/sheng-camera)
- 环回模块：[umlaeute/v4l2loopback](https://github.com/umlaeute/v4l2loopback)
- VA-API 驱动：[FFT-infra/qualcomm-iris-vaapi](https://github.com/FFT-infra/qualcomm-iris-vaapi)
- 上游问题与设备笔记（不在本仓库内）：`fedora-sheng-notes/`
  （`initial-setup.md`、`package-audit.md`、`upstream-fedora-issues.md`）
