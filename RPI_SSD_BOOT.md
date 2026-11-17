# 树莓派 USB-SSD 启动部署笔记（JMicron UAS + 首启残留双坑）

> 2026-11-17 调通：树莓派 + 128G SSD（JMicron JMS578 硬盘盒，VID:PID=`152d:0578`）跑 Raspberry Pi OS（bookworm），主机名 `feudal`。
> 全程 Windows 上离线修 bootfs 完成，没接串口。

## 结论速查

最终生效的 `cmdline.txt`（bootfs 根目录，整文件就一行，参数空格分隔）：

```
console=serial0,115200 console=tty1 root=PARTUUID=<各自的> rootfstype=ext4 fsck.repair=yes rootwait usb-storage.quirks=152d:0578:u plymouth.ignore-serial-consoles cfg80211.ieee80211_regdom=CN
```

`config.txt` 追加 `enable_uart=1`（留着串口调试后门，无害）。

## 坑 1：JMicron JMS578 的 UAS 在派上跑崩

- **症状**：开机卡死，屏幕滚 `Controller never released inhibit bit(s)` + `I/O error, dev sda, sector NNNN op 0x0:(READ)`。
- **判断**：盘插 Windows，分区表正常（512M FAT32 `bootfs` + 大块 `Unknown`=ext4），报错扇区在 Windows 下裸读也正常 → **不是盘坏，是转接桥 UAS 模式和派不兼容**。JMS578 是树莓派上最经典的 UAS 翻车芯片。
- **修**：`cmdline.txt` 加 `usb-storage.quirks=152d:0578:u`，强制回 usb-storage(BOT) 模式。速度略降，换稳定。
- 查 VID:PID（Windows PowerShell）：

  ```powershell
  Get-PnpDeviceProperty -InstanceId '<SCSI设备ID>' -KeyName 'DEVPKEY_Device_Parent'
  # 得到 USB\VID_152D&PID_0578\...
  ```

- quirks 还不够再依次试：换足功率电源 → 插 USB 2.0 黑口 → 硬盘盒独立供电 hub。

## 坑 2：首启跑完了，但 cmdline 清理残留 → 二次开机黑屏

- **症状**：quirks 修好后第一次开机能跑，之后黑屏、无 SSH、连不上 WiFi、网段里扫不到。
- **根因**：首启该清理的三参数没清掉，留在 cmdline.txt 里：

  ```
  systemd.run=/boot/firmware/firstrun.sh systemd.run_success_action=reboot systemd.unit=kernel-command-line.target
  ```

  二次开机又进 `kernel-command-line.target` 这个最小 target → 去找已被 firstrun 自删的 `firstrun.sh` → 找不到、success_action 不触发 → **卡在最小 target 永远不进正常系统**。看起来就是黑屏死机，其实系统「活着」但没起任何服务。
- **修**：bootfs 插回电脑，把上面三个 `systemd.*` 参数从 `cmdline.txt` 整行删掉。

## 首启进度判读标记（bootfs 是 FAT32，Windows 直接看）

不开机也能判断首启跑到哪步：

| 标记 | 含义 |
|---|---|
| `firstrun.sh` 还在 + cmdline 有 `resize` | 首启没跑成（多半死在坑 1） |
| `firstrun.sh` 已删 | firstrun 跑完（主机名/SSH/WiFi 已写好） |
| `resize` 关键字消失 + PARTUUID 变了 | 分区扩容完成（resize 重写分区表换新 PARTUUID） |
| cmdline 多出 `cfg80211.ieee80211_regdom=CN` | `set_wlan` 的 country 参数生效过 |
| `systemd.*` 参数还在 | 清理步骤没跑 → 会中坑 2 |

其他可验证的：扇区号 × 512 = 字节偏移，PowerShell `[System.IO.File]::OpenRead('\\.\PhysicalDriveN')` + `Position` + `Read` 可在 Windows 下定点裸读验证坏道嫌疑。

## 部署时的预期行为

- Imager 写的 `firstrun.sh` 首启做三件事：设主机名、enable ssh、写 WiFi nmconnection（`imager_custom` 分支），最后 `rm -f` 自己。
- 首启完成后 `systemd.run_success_action=reboot` **自动重启一次是正常流程**，不是又坏了。
- `ssh.txt`（空文件）+ `userconf.txt` 是 Imager 写的 SSH/账号配置，别删。
- `network-config` 全注释是正常模板，RPi OS 实际用 NetworkManager 的 `preconfigured.nmconnection`（在 ext4 rootfs 里，Windows 看不到）。

## 换 U 盘当启动盘（重刷流程，2026-11-17 验证）

- 62G HP U 盘（`VID:PID=03f0:2003`，同样要走 `usb-storage.quirks` 禁 UAS，quirks 可逗号串多个：`usb-storage.quirks=152d:0578:u,03f0:2003:u`），另加 `rootdelay=15` 给枚举时间。
- **别把别的盘的 bootfs 整盘照搬**：`root=PARTUUID=` 指向原盘分区表直接起不来；rootfs 的 fstab 也按 by-partuuid 找分区，mount 失败→systemd-udevd 等一连串服务全 FAILED→连 emergency 都进不去。要换启动介质就重刷镜像。
- 无 Imager 裸刷：镜像下 xz 用 Python `lzma` 解压流式写 `\\.\PhysicalDriveN`；写之前要 `diskpart clean`（ removable 盘不能 Set-Disk -IsOffline，挂载的卷会导致 Bad file descriptor）。写完 `Update-Disk` 即识别新分区。
- TUNA 有镜像：`mirrors.tuna.tsinghua.edu.cn/raspberry-pi-os-images/`，国内直连快。
- **Trixie 镜像自带 cloud-init**：bootfs 的 `user-data`/`network-config`/`meta-data` 是模板，直接替换成真实配置（hostname/users/passwd hash + wifi netplan）即可完成初始化，**比 firstrun.sh 链路干净**，不再需要 `systemd.run`/`systemd.unit` 参数（也就不会踩坑 2）。再补 `userconf.txt` + `ssh.txt`（空文件）双保险：建用户、开 SSH 都有独立兜底。
- 刷好的 cmdline 参考：`console=serial0,115200 console=tty1 root=PARTUUID=<镜像自带> rootfstype=ext4 fsck.repair=yes rootwait resize usb-storage.quirks=03f0:2003:u rootdelay=15`。

## 排查手段备忘

- **看派在不在网**：本机 ping 主机名不通不代表死机（不在同一 WiFi 就永远不通）。可靠做法：本机 IP 段并发 ping 扫全段，再 `arp -a` 查树莓派 OUI：`b8-27-eb` / `dc-a6-32` / `e4-5f-01` / `d8-3a-dd` / `28-cd-c1` / `2c-cf-67`。
- **串口看启动日志**（系统没起来时唯一可靠窗口）：`enable_uart=1` + cmdline 有 `console=serial0,115200`，USB-TTL 适配器接 GPIO14(TX, pin8)/GPIO15(RX, pin10)/GND(pin6)，115200 8N1，3V3 脚别接。PuTTY 开 COM 口即看。
- **去 `quiet splash`**：排障期在 cmdline 里删掉这两个参数，错误直接上屏；稳定后可加回。
- **网线直连**：派和电脑对插网线，两头配同段静态 IP 直接 SSH，绕开 WiFi 不确定性。

## cloud-init 不一定会重跑改过的 user-data（2026-11-17 踩坑）

Trixie 镜像的 cloud-init **首启会消费** `user-data`（hostname/用户能设上），但之后改 `user-data`/`network-config` 再 bump `meta-data` 的 `instance_id`，**runcmd/write_files 不一定生效**——实测埋的 `/boot/firmware/ci-ran.txt` 标记两次都没写出来，WiFi 也一直没按新配置连上（8G 白牌 U 盘 + Pi 4B + 2026-10-06 trixie-lite）。

**可靠退路 = firstrun.sh + systemd.run**（systemd 内核参数机制，不经过 cloud-init，SSD 上 imager 原生验证过）：

1. bootfs 放一个 `firstrun.sh`（**必须 LF 换行**，CRLF 会坏 shebang；脚本里直接 `cat > /etc/NetworkManager/system-connections/*.nmconnection` 写连接、chmod 600、`systemctl enable ssh`）
2. cmdline 追加：`systemd.run=/boot/firmware/firstrun.sh systemd.run_success_action=reboot systemd.unit=kernel-command-line.target`
3. 开机脚本在早期 target 跑完 → 脚本里自删 `firstrun.sh` + sed 清掉 cmdline 里三个 `systemd.*` 参数（**必须清，不然重蹈坑 2 黑屏**）→ 自动重启 → NM 读连接文件自动连
4. 脚本开头 `exec >>/boot/firmware/firstrun.log 2>&1; set -x`：日志直接落 bootfs，失败后 Windows 下能读，排障闭环

注意：`systemd.run` 阶段 NetworkManager/sshd 还没起，脚本里 `nmcli connection up` 之类的会失败——**连不上没关系，文件落地就行，重启后 autoconnect 生效**。

## WiFi 连接文件要点

- WPA3-only 路由器（H2E）`key-mgmt=wpa-psk` 连不上，要 `key-mgmt=sae` + `ieee80211w=2`。不确定就写两份 nmconnection 设不同 `autoconnect-priority`，NM 自己挑能关联上的
- ssid 中文没问题，nmconnection 文件用 UTF-8 写即可
- `rfkill unblock all` + `raspi-config nonint do_wifi_country CN` 别漏，软锁/没设国家码也是常见连不上原因

## 其他补充

- **Pi 4B 新批次 WiFi MAC 是 `98-fe-54` 开头**，ARP 扫 OUI 时别漏了它（之前列表不全导致差点漏判上线）
- `vcgencmd get_throttled`：`0x0` 正常；非零按位看——0x1 当前欠压、0x2 当前频率受限、0x4 当前降频、0x10000/0x40000 历史欠压/降频。`0x50005` = 正在欠压+降频且有历史 → **换 5V/3A 电源**，欠压会连带 USB 掉盘、WiFi 射频罢工等一堆灵异问题
- Windows 下 SSH 到派：`pip install paramiko` 后 `SSHClient.connect` 就能脚本化跑验收命令
