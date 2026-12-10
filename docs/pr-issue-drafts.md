# PR / Issue 文案（待审）

状态：未提交。改完后告诉我发给谁、发哪一段。

- PR 分支：`mumuxiao722/sheng-fedora-packages:fixes`（基于 upstream main，2 个提交）
- PR 目标：`GhfunNiHe/sheng-fedora-packages:main`
- 我们自己的 issue：`mumuxiao722/fedora-sheng#5`
- 对方仓库 issue：`GhfunNiHe/sheng-fedora-packages`

---

## 1. PR

### 标题

````text
修复音频与 WLAN：补上 UCM conf.d、依赖 alsa-utils、放宽 WLAN MAC 检查
````

### 正文

````markdown
## 背景

我这边在 fedora-sheng 新开的完全使用本仓库构建的 Release 的分支构建 rootfs，这边实测两处问题：

1. 声音：`/proc/asound/cards` 正常，但 PipeWire 只有 "Dummy Output"，
   `speaker-test` 报 `no backend DAIs enabled for MultiMedia1 Playback`。
2. WLAN：`sheng-wlan.service` 启动失败，`ath12k_wifi7` 没有被加载，开机无 WiFi。

## 原因

1. `alsa-xiaomi-sheng` 的 payload 里有
   `usr/share/alsa/ucm2/conf.d/sm8550/Xiaomi-Pad6SPro.conf`（指向
   `../../Xiaomi/sheng/Xiaomi-Pad6SPro.conf` 的符号链接），但 `%install`
   只拷了 `Xiaomi/sheng` 目录，`%files` 也没有这个文件。UCM 通过
   `conf.d/<驱动>/<card longname>.conf` 匹配声卡，缺了它 UCM 不生效。
2. `sheng-audio-init.service` 有 `ConditionPathExists=/usr/bin/amixer`，
   镜像里没有 `alsa-utils` 时整个服务被跳过，numid 277 的路由不会设置。
3. `sheng-wlan.service` 的 `ExecStartPre=test -r .../wlan_mac.bin` 是硬失败。
   有些机器的 `/mnt/persist/kiwi_v2` 是空的（没有出厂 MAC 文件），导致
   `ath12k_wifi7` 也不加载，直接没有 WiFi。

## 改动

- `alsa-xiaomi-sheng` 1.0-3：安装 `conf.d/sm8550/Xiaomi-Pad6SPro.conf`
  符号链接，并加入 `%files`。
- `sheng-fedora-configs` 1-5：
  - `Requires: alsa-utils`（`sheng-audio-init` 需要 `amixer`）。
  - `sheng-wlan.service`：`ExecStartPre=-...`，MAC 文件缺失时仍加载
    `ath12k_wifi7`，由 ath12k 自行回退到随机 MAC。

## 验证

Fedora 44 / Xiaomi Pad 6S Pro (sheng) / kernel-sm8550 7.2.6：

- 补上 UCM 后 `wpctl status` 出现 Speaker / Headphones / DisplayPort 三个 sink，
  `pw-play` 正常出声。
- 删除 `/mnt/persist/kiwi_v2/wlan_mac.bin` 后重启，`sheng-wlan.service`
  不再失败，`ath12k_wifi7` 正常加载，WiFi 可用（MAC 随机）。

## 说明

WiFi 的“持久 MAC”仍依赖 `persist/kiwi_v2/wlan_mac.bin`；这个 PR 只保证
文件缺失时 WiFi 不会整体不可用，不在打包层伪造 MAC。
````

---

## 2. 回复 mumuxiao722/fedora-sheng#5

````markdown
我目前已经在 `fc44-sheng-packages` 上把设备包全部换成你的 `sheng-afe0a62`
Release 构建了一份 rootfs（只保留 `xiaomi-sheng-keyboard-backlight` 一个
本仓库自建的包）。

设备实测：

- 传感器、触摸正常
- WiFi 和声音不可用

排查后都是打包层面的问题：

- 声音：`alsa-xiaomi-sheng` 没有安装
  `conf.d/sm8550/Xiaomi-Pad6SPro.conf`，UCM 不生效，PipeWire 只有
  Dummy Output；另外 `sheng-audio-init` 需要 `alsa-utils`。
- WiFi：`sheng-wlan.service` 在 `persist/kiwi_v2/wlan_mac.bin` 缺失时硬失败，
  连带 `ath12k_wifi7` 不加载。

我在 PR 里补齐了这几处，麻烦你 review 一下。
````

---

## 3. 对方仓库 issue：Fedora 45 / rawhide

### 标题

````text
请求：构建 chroot 增加 Fedora 45 / rawhide
````

### 正文

````markdown
目前 `.copr` 和 `copr-build.yml` 只有 `fedora-44-aarch64`，Release 资产也都是 fc44。

我这边 `fedora-sheng` 还在维护 45/rawhide 的 rootfs，想直接使用你的包，麻烦考虑：

1. `.copr` 项目增加 `fedora-45-aarch64`、`fedora-rawhide-aarch64`，
   `copr-build.yml` 的 `--chroot` 同步。
2. Release 资产带 `fc45` / `fc46` 后缀，或按 Fedora 版本分 Release，
   方便下游固定 tag。
3. libssc 继续在仓库内构建 0.4.4 就行（带 `wait_for_qmi_service.patch`），
   不一定要用 pocketblue 的 0.4.1。
4. fastrpc 官方包在 F45 / rawhide 都是 1.0.10，`fastrpc-services` 里有
   `/usr/bin/adsprpcd`，`sheng-sensors` 的 unit 和 `hexagon-dsp` 符号链接
   可以直接复用。
5. rawhide 能构建出来即可，不要求长期稳定。
````

---

## 4. 对方仓库 issue：键盘背光

### 标题

````text
请求：把键盘背光控制（xiaomi-sheng-keyboard-backlight）加入打包
````

### 正文

````markdown
现在 fedora-sheng 里头还留了个自己构建的包：
`xiaomi-sheng-keyboard-backlight`（来自 slhssb/xiaomi-sheng-keyboard-backlight），
提供 `kbd-backlight` / `kbd-backlight-sync`、user service 和 udev 规则。

如果这个也放进 sheng-fedora-packages，我这边就可以把最后一个自建包也去掉，
完全使用你的 Release。

内容很小：

- `/usr/local/sbin/kbd-backlight`、`kbd-backlight-sync`
- `/etc/kbd-backlight-sync.conf`
- `/usr/lib/systemd/user/kbd-backlight-sync.service`
- `/usr/lib/udev/rules.d/90-kbd-backlight.rules`
- `Requires: python3, systemd`

或者我直接提 PR
````
