# fedora-sheng

[English](README.md)

> **项目状态**  
> 本项目仍处于**早期开发阶段**，功能可能不完整，构建结果可能存在未知问题。  
> 如果遇到任何问题，请提交 [Issue](https://github.com/mumuxiao722/fedora-sheng/issues)。

---

## 项目概述

本项目使用 **GitHub Actions** 自动构建适用于小米平板 6S Pro (sheng) 的 Fedora 根文件系统，提供可刷入的 `rootfs.img` 和 U-Boot 镜像（`boot-uboot-sheng.img`）。  
只需在您自己的仓库中启动工作流，即可获得一个开箱即用的 Fedora 环境。

---

## 快速开始

### 1. Fork 并启用 Actions

点击右上角的 **Fork** 按钮，将仓库复制到您的 GitHub 账户。

导航到您 Fork 后仓库的 **Actions** 选项卡。  
如果 Actions 被禁用，请点击 `I understand my workflows, go ahead and enable them`。

### 2. 运行构建工作流

在 **Actions** 页面，从左侧选择 **"Build Fedora RootFS"**，然后点击右侧的 **Run workflow** 下拉菜单。

您将看到一系列可配置选项（详见 [高级配置](#高级配置)）。  
如果保持所有设置不变，构建将使用**默认设置**进行。

点击绿色的 **Run workflow** 按钮开始构建。

### 3. 下载产物

工作流完成后，打开该运行的摘要页面。  
在 **Artifacts** 部分，下载 `rootfs-*.zip`、`u-boot-sheng-*.zip` 和 `sha256sums-*`（GitHub Actions 会将原始 `.img` 文件压缩为 zip 归档）。

---

## 高级配置

当您通过 `workflow_dispatch` 触发 **Build Fedora RootFS** 工作流时，可以使用以下输入参数：

### 通用设置

| 参数 | 说明 | 选项 | 默认值 |
|------|------|------|--------|
| **Fedora Version** | 要安装的 Fedora 版本 | `44` / `45` / `rawhide` | `45` |
| **Desktop** | 要安装的桌面环境 | `GNOME` / `KDE Plasma` / `Denial` / `server` | `GNOME` |
| **GNOME Mobile** | 使用 @mobility/gnome-mobile COPR 的 GNOME Mobile（自动启用 COPR）。各 Fedora 版本的包可用性不同——详见下方**严重警告**，构建前请查看 [COPR Monitor](https://copr.fedorainfracloud.org/coprs/g/mobility/gnome-mobile/monitor/)。 | `true` / `false` | `false` |
| **Plasma Mobile** | 使用 Plasma Mobile 界面而非 Plasma Desktop（仅 Desktop=KDE Plasma 时有效）。已配合 plasma-login-manager 测试可用。 | `true` / `false` | `false` |
| **Denial: Mobile mode** | Denial：使用 Mobile 模式（类似 Android 平板的 UI）而非 Desktop 模式（仅 Desktop=Denial 时有效）。 | `true` / `false` | `true` |
| **Denial: 插件管理器** | 一并安装 Denial 的插件管理器与插件构建工具（仅 Desktop=Denial 时有效）。增加约 82 MB，本镜像未对其做过其他验证。 | `true` / `false` | `false` |
| **Quiet Boot** | `off` 详细输出（默认），`on` 静默+splash，`all` 静默条目在前、详细条目在后 | `off` / `on` / `all` | `off` |
| **SELinux** | SELinux 模式。`permissive` 删除配置文件（libselinux 无配置时即 permissive）；`enforcing` 保留 Fedora 自带配置；`disabled` 完全关闭。 | `disabled` / `permissive` / `enforcing` | `permissive` |
| **Plymouth theme** | 启用 Quiet Boot 时使用的 Plymouth 主题（仅在 Quiet Boot 开启时生效） | `default` / `none` / `plymouth-theme-charge` / `plymouth-theme-breeze` / `plymouth-theme-spinner` / `plymouth-theme-spinfinity` / `plymouth-theme-solar` / `plymouth-theme-fade-in` | `default` |
| **Autologin** | 创建的用户是否自动登录 | `true` / `false` | `true` |
| **Username** | 非 root 用户的用户名 | 字符串 | `username` |
| **Hostname** | 系统主机名 | 字符串 | `xiaomi-sheng` |
| **System language** | 系统语言环境 | `None (C.UTF-8)` / `en_US.UTF-8` / `zh_CN.UTF-8` / `zh_TW.UTF-8` / `ja_JP.UTF-8` / `ko_KR.UTF-8` / `de_DE.UTF-8` / `fr_FR.UTF-8` / `es_ES.UTF-8` / `ru_RU.UTF-8` | `None (C.UTF-8)` |
| **Boot mode** | Fedora 从哪个分区启动：`single` 从 `userdata` 启动，`dual` 需要 `linux` 分区 | `single (userdata)` / `dual (linux)` / `custom` | `single (userdata)` |
| **Custom partition** | 分区名称（boot_mode=custom 时必填） | 任意分区名称 | *（空）* |
| **Extra packages** | 额外安装的软件包（空格分隔） | 字符串 | *（空）* |

> **SELinux 提示**：选择 `permissive` 或 `enforcing` 时，首次启动会 relabel 文件系统并自动重启一次，这是 SELinux 的正常行为，等它完成即可。

> **🚫 严重警告**
> 
> - **Fedora 44**：COPR 已不再构建 `fedora-44`（只有 45 和 rawhide 的 chroot）。GNOME Mobile 无法组装，构建会**直接失败**，不会回退到 Fedora 官方 GNOME；等 COPR 发布 fedora-44 的 chroot 后即可恢复。
> - **Fedora 45 / rawhide**：完整移动套件——gnome-shell、mutter、gnome-settings-daemon **51.2.mobile.8**（2026-12-07 构建）——在 aarch64 与 x86_64 上均可用。
> - **如果不确定**，请先查看 [COPR Monitor](https://copr.fedorainfracloud.org/coprs/g/mobility/gnome-mobile/monitor/) 确认包是否可用。
> 
> **截至 2026 年 12 月，Fedora 45 与 rawhide 完全支持 GNOME Mobile。**

### 启动流程

rootfs 通过 U-Boot 启动：U-Boot 镜像刷到 `boot_b`（单系统两个槽都刷），从文件系统的 `/boot/extlinux/extlinux.conf` 启动 Linux，不生成 `boot.img`。

- **产物** —— `rootfs.img` 和 `boot-uboot-sheng.img`；U-Boot 镜像刷到 `boot_b`（单系统两个槽都刷），rootfs 刷到 `linux`/`userdata`。
- **内核更新** —— `dnf upgrade`；`/boot/sheng/vmlinuz` 和 `sheng.dtb` 原地更新，`extlinux.conf` 保持不变。
- **菜单** —— `/boot/sheng-bootmenu.env`；菜单项由 rootfs 提供，覆盖 U-Boot 内置的 "Boot NixOS"。

### 内核与固件

内核（`kernel-sm8550`）和固件不再作为输入项，统一来自
`.github/workflows/rootfs.yml` 里 `SHENG_PACKAGES_REPO` 的对应版本 Release
（`fedora-44-rpm`、`fedora-45-rpm` 或 `fedora-rawhide-rpm`）。要换内核或固件就指向自己的 fork。

> **注意**  
> - 要使用自定义密码，您**必须**在运行工作流之前创建名为 `ROOTFS_PASSWORD` 的仓库密钥。  
> - 如果未设置 `ROOTFS_PASSWORD`，密码将使用不安全的默认值：`password`。  
> - 如果选择 **Boot mode = `custom`**，您**必须**填写 **Custom partition** 字段。  

---

## 自定义内核

本仓库不再自己构建内核。要使用自己的内核：

1. fork [GhfunNiHe/sheng-fedora-packages](https://github.com/GhfunNiHe/sheng-fedora-packages)
2. 修改 `kernel-sm8550/kernel-sm8550.spec`（版本、config、补丁）并在那边构建
3. 发布包含 `kernel-sm8550-*.rpm` 的 Release
4. 把 `.github/workflows/rootfs.yml` 里的 `SHENG_PACKAGES_REPO` 指向你的 fork，并按 `fedora-44-rpm`、`fedora-45-rpm` 或 `fedora-rawhide-rpm` 命名发布 Release
5. 如果使用独立构建的自定义内核，要在 sheng COPR 仓库文件里加上 `excludepkgs=kernel-sm8550`，排除 COPR 里的 `kernel-sm8550`；否则安装或升级时 COPR 的内核会覆盖你的自定义内核

---

## 软件包

### 设备包（GhfunNiHe/sheng-fedora-packages）

按 Fedora 版本从对应的 Release 获取（`fedora-44-rpm`、`fedora-45-rpm`、
`fedora-rawhide-rpm`）：

| 软件包 | 说明 |
|--------|------|
| [kernel-sm8550](https://github.com/ianchb/sm8550-mainline) | 主线内核、DTB 以及预构建的单启动/双启动 boot 镜像 |
| [xiaomi-sheng-firmware](https://github.com/ianchb/sheng-firmware) | 设备固件（WiFi、蓝牙、DSP 等） |
| [sheng-device-support](https://github.com/GhfunNiHe/sheng-fedora-packages) | 合并的设备支持包：WLAN/挂起/音频配置、devauth、充电模式、THP、键盘助手和背光 |
| [alsa-xiaomi-sheng](https://github.com/map220v/alsa-ucm-conf) | ALSA UCM2 音频配置 |
| [sheng-sensors](#) | 传感器配置、udev 规则和 SensorPD 服务 |
| [xiaomi-mipps-auth](https://github.com/ianchb/xiaomi-mipps-auth) | MIPPS 快充认证 |
| [xiaomi-pen-status](https://github.com/ianchb/xiaomi-pen-status) | 手写笔连接/电池状态显示 |
| [xiaomi-sheng-fingerprint](https://github.com/ianchb/xiaomi-sheng-fingerprint) | FPC1553 指纹传感器支持（libfprint + fprintd） |
| [libssc](https://codeberg.org/DylanVanAssche/libssc) | Qualcomm Sensor Core 用户空间库（带等待 QMI 服务的补丁） |
| [libva-v4l2-iris](https://github.com/FFT-infra/qualcomm-iris-vaapi) | Iris VA-API 驱动 |

### 其他来源

| 软件包 | 来源 | 说明 |
|--------|------|------|
| iio-sensor-proxy | [pocketblue/common](https://copr.fedorainfracloud.org/coprs/pocketblue/common/) | 启用 SSC 的代理；Fedora 官方同名包已被排除 |
| fastrpc / fastrpc-services | Fedora | Qualcomm FastRPC 库和 DSP 守护进程 |
| [sheng-gnome-fix](https://github.com/mumuxiao722/sheng-gnome-fix) | 本项目的 Release | GNOME 自动旋转、电源键息屏锁屏、系统级禁用挂起 |
| [denial-iio-bridge](https://github.com/mumuxiao722/denial-iio-bridge) | 本项目的 Release | 把 `iio-sensor-proxy` 包装成 `org.steinerd`，让 Denial 自动旋转；临时方案，直到 [denialwm/denial#391](https://github.com/denialwm/denial/issues/391) 解决 |

---

## 更新软件包

镜像内保留了两个 COPR 仓库（sheng-fedora-packages 和 pocketblue/common），常规系统升级即可拿到新版本：

```bash
sudo dnf upgrade --refresh
```

- `kernel-sm8550` 的 `%posttrans` 会更新 `/boot/sheng/vmlinuz`、`sheng.dtb` 并刷新 `depmod`；重启后生效，`extlinux.conf` 不会被改动。
- `libcamera`、`libcamera-gstreamer`、`pipewire-plugin-libcamera` 和 `iio-sensor-proxy` 来自 COPR：Fedora 官方同名包已写进 `excludepkgs`，升级不会把它们换回官方版本。
- 如果某个包是当初用 Release RPM 手动装的，执行一次 `sudo dnf distro-sync <包名>` 切到 COPR 版本，后续升级才会继续跟随仓库。

> **⚠️ 不要取消这些排除。** Fedora 官方的 `iio-sensor-proxy`、`libcamera*` 和
> `pipewire-plugin-libcamera` 是通过 Fedora 仓库文件里的 `excludepkgs` 有意挡住的。
> 官方构建没有 SSC 传感器支持和 sheng 的相机 helper，取消排除再升级会把它们换回来，
> 自动旋转和两颗摄像头都会失效。

---

## 刷入设备

### 前提条件

- 设备已**解锁 bootloader**
- 已安装 **TWRP** 恢复模式
- 计算机已正确设置 `fastboot`

> **警告**  
> 以下步骤会修改设备分区，可能导致设备变砖或数据丢失。请备份重要数据并确保您理解每个命令。

### 分区设置

TWRP 不一定自带 `parted`。这里使用 [alghiffaryfa19 的静态编译版本](https://github.com/alghiffaryfa19/Linux-xiaomi-sheng/blob/sheng/parted)（32 位 ARM，sha256 `14fcc974bb9c87d26174a9bbe15659cf07d3a63eb5f950aaf1158257244f7b43`），下载后按下面的命令推送。

1. **双启动（保留现有系统）**  
   这会删除并重建 `userdata`，请先备份 Android 数据。下面以 256G 设备为例，起始偏移和分界点请按自己的分区布局调整。

   ```bash
   # 在电脑上
   adb push parted /tmp

   # 在 TWRP 终端里
   adb shell
   chmod +x /tmp/parted
   /tmp/parted /dev/block/sda
   ```

   `parted` 里依次执行：

   ```text
   print                                  # 查看分区，记下 userdata 编号（最左边，例如 29）
   rm 29                                  # 删除 userdata
   mkpart userdata ext4 12.7GB 140.7GB    # Android 128G
   mkpart linux ext4 140.7GB -0MB         # 剩余空间给 Fedora
   print                                  # 确认：29 = userdata，30 = linux
   quit
   ```

2. **单启动（完全替换系统）**  
   直接使用 `userdata` 分区安装 Fedora（将擦除所有先前数据）。

### 刷入镜像

以下命令假设：
- 您将使用 **slot B** 启动 Fedora
- Fedora 分区命名为 **linux**

```bash
# 1. 擦除 dtbo
fastboot erase dtbo_b

# 2. 刷入 boot 镜像
fastboot flash boot_b boot-uboot-sheng.img

# 3. 将根文件系统刷入 linux 分区
fastboot flash linux rootfs.img

# 4. 重启
fastboot reboot
```

重启后，设备应从 slot B 启动并进入 Fedora。

---

## 已知问题

### Denial

1. **登录界面没有软键盘** – greetd 的 `agreety` 是纯文本 greeter。开启自动登录时设备直接进入 Denial 自己的锁屏；但注销后会回到 `agreety`，需要物理键盘才能输入密码。

### GNOME Mobile

1. **各 Fedora 版本的包状态不同** – 详见 [Advanced Configuration](#advanced-configuration) 下方的**严重警告**，构建前请查看 [COPR Monitor](https://copr.fedorainfracloud.org/coprs/g/mobility/gnome-mobile/monitor/)。截至 2026 年 12 月，Fedora 45 与 rawhide 完全支持，Fedora 44 没有 COPR chroot。
2. **随机崩溃回到 GDM** – GNOME Mobile 可能会随机崩溃并返回 GDM 登录界面。这是上游问题，在 Debian 上也可复现。
3. **GDM 密码输入框不可见** – GDM 登录界面的密码输入框可能显示为空白，但实际可以输入。这也是上游问题，在 Debian 上同样存在。

---

## 致谢

本项目得益于以下优秀工作：

- **[map220v](https://github.com/map220v)** – TWRP、主线内核移植以及使 Linux 能够在小米平板 6S Pro (sheng) 上运行的众多设备特定适配
- **[ianchb](https://github.com/ianchb)** – 维护 [debian-sheng](https://github.com/ianchb/debian-sheng)、[sm8550-mainline](https://github.com/ianchb/sm8550-mainline) 和 [sheng-firmware](https://github.com/ianchb/sheng-firmware)；本项目的内核源码/配置、用户态驱动和设备包都基于这些工作
- **[alghiffaryfa19](https://github.com/alghiffaryfa19)** – Qualcomm 传感器配置文件（sheng-sensors-file），以及用于调整分区的静态编译 [`parted`](https://github.com/alghiffaryfa19/Linux-xiaomi-sheng/blob/sheng/parted)
- **[slhssb](https://github.com/slhssb)** – 键盘背光驱动和用户态工具（xiaomi-sheng-keyboard-backlight）
- **[GhfunNiHe](https://github.com/GhfunNiHe)** – [sheng-fedora-packages](https://github.com/GhfunNiHe/sheng-fedora-packages)：本项目使用的设备包、内核和 U-Boot 打包都来自这里，另外还有自动分区扩容（growfs）实现
- **[SushyDev](https://github.com/SushyDev)** – sheng 的 U-Boot 移植（[SushyDev/u-boot](https://github.com/SushyDev/u-boot)）和 [nixos-sheng](https://github.com/SushyDev/nixos-sheng)，U-Boot 启动链基于这些工作
- **[Murkiness4095](https://github.com/Murkiness4095)** – [arch-sheng](https://github.com/Murkiness4095/arch-sheng) 和 bring-up 阶段使用的预编译 U-Boot 镜像，以及 [nixos-sheng](https://github.com/Murkiness4095/nixos-sheng) 里的 `prefer-abl-memory-layout` U-Boot 补丁

---

## 相关项目

- [debian-sheng](https://github.com/ianchb/debian-sheng) - 小米平板 6S Pro 的 Debian 版本
- [sm8550-mainline](https://github.com/ianchb/sm8550-mainline) - SM8550 主线内核及其 sheng 配置
- [sheng-firmware](https://github.com/ianchb/sheng-firmware) - 设备固件文件
- [sheng-fedora-packages](https://github.com/GhfunNiHe/sheng-fedora-packages) - 设备包以及内核/U-Boot 打包
- [u-boot](https://github.com/SushyDev/u-boot) - sheng 的 U-Boot 移植
- [Linux-xiaomi-sheng](https://github.com/alghiffaryfa19/Linux-xiaomi-sheng) - 分区说明和静态编译的 parted
- [xiaomi-sheng-keyboard-backlight](https://github.com/slhssb/xiaomi-sheng-keyboard-backlight) - 键盘背光驱动和工具
- [sheng-gnome-fix](https://github.com/mumuxiao722/sheng-gnome-fix) - GNOME 旋转、合盖和电源键辅助
