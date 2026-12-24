# 适用范围与注意事项（SCOPE & CAVEATS）

本文档说明本项目**能在什么设备/系统上用、不能做什么、装之前必须知道什么、出问题怎么回滚**。发布或安装前请先读完。

## 1. 适用范围

| 项目 | 要求 / 已验证值 |
| --- | --- |
| 机型 | **MacBookPro14,3**（2017 15-inch MacBook Pro with Touch Bar）——已实机验证 |
| 控制器 | Apple T1 iBridge，USB `VID_05AC&PID_8600` |
| USB 配置 | **Configuration 2**（复合父设备 `OriginalConfigurationValue = 1`，`DFRUsbCcgp.inf`） |
| Windows | Windows 11 x64（实测 Build 26200，专业工作站版）；Windows 10 x64 理论可用但未实测 |
| 显示接口 | `USB\VID_05AC&PID_8600&MI_03`，Class `0x10`（AV），Bulk IN `0x85` / Bulk OUT `0x02` |
| 触摸接口 | `USB\VID_05AC&PID_8600&MI_02`，系统 inbox `HidUsb`，53 字节 digitizer 报告 |
| 驱动版本 | `DFRDisplayUmdf.inf` v2.7.0.0（发布机器上安装为 `oem116.inf`，以本机 `pnputil /enum-drivers` 为准） |
| 应用 | T1 适配版 TouchBarStudio（.NET 10，Windows Forms） |

**未验证 / 不适用：**

- MacBookPro13,2 / 13,3 / 14,2 等其他 T1 机型：硬件同属 `05ac:8600` 理论可尝试，但本项目**未在实机验证**；
- T2 机型（`05ac:8302` 等）、Apple Silicon Mac、iPhone/iPad：**不适用**；
- macOS、Linux、Boot Camp 原厂配置：**不适用**（Linux 可参考 T1Bridge）；
- Touch ID / SEP、NCM 网卡、AAP Server / SerialPort 等其他 T1/蓝牙接口：**本项目不提供驱动**。

## 2. 功能边界

| 功能 | 状态 | 说明 |
| --- | --- | --- |
| Touch Bar 显示（2170×60 RGB24） | ✅ 已验证 | 列主序、每列自底行向上；UI 方向正确 |
| 触摸点击 / 拖动 / 双指 | ✅ 已验证 | 通过系统 HID digitizer + TouchBarStudio |
| TouchBarStudio 默认页面 | ✅ 已验证 | 时钟、亮度、音量、蓝牙、电池、更多页等；简体中文；每页最左侧常驻 Esc；System 页含 Touch Bar 亮度滑块 |
| Fn 键临时切页（`IOCTL_DFR_KBD_FN_*` / `QUERY_FN_KEY`） | ✅ 已验证 | 按住 Fn 临时显示 F1–F12 页，松开恢复；依赖 Apple 原厂 `AppleSPIKeyboard.sys` |
| Touch Bar 自身亮度（软件调光） | ✅ 已验证 | 0–100% 压暗 RGB 帧，写入 `config.json`；非硬件背光控制 |
| 屏幕亮度滑块（WMI） | ⚠️ 存疑 | 本机 WMI `CurrentBrightness` 读回 0，Boot Camp 下可能不生效 |
| S3 睡眠 / 唤醒 | ✅ 已验证 | park → rearm，唤醒后屏幕恢复 |
| 设备重启 / 禁用 | ✅ 已验证 | `pnputil /restart-device`，D3Final 跳过 park |
| 休眠（S4） | ❌ 未验证 | 测试机休眠被禁用，不保证 |
| Fn 键通知（`IOCTL_DFR_KBD_FN_*`） | ✅ 已验证 | 原厂 SPI 键盘驱动发送、自研 DFR 驱动排队、TouchBarStudio `FnKeyMonitor` 消费 |
| TouchBarStudio 自定义复杂动作 | ⚠️ 部分 | 默认页面、点击、滑块拖动已验证；更多第三方动作未逐一测 |
| NCM / SEP / Touch ID / 音频 / 摄像头 | ❌ 不实现 | 与本项目显示/触摸链路无关 |
| WHQL / 公开受信签名 | ❌ 无 | 使用自签名开发证书，见下文 |

## 3. 安装前必须知道的事

### 3.1 自签名驱动与证书

- `Sign-T1Driver.ps1` 创建/复用自签名证书 `CN=T1 DFRDisplay UMDF Development`，签 `DFRDisplayUmdf.dll` 与 `.cat`；
- 新机器安装前需将导出的 `T1DFRDisplay.cer` 导入：
  - `LocalMachine\Root`（受信任的根证书颁发机构）
  - `LocalMachine\TrustedPublisher`（受信任的发布者）
- 或仅在测试机开启测试签名模式（并关闭 Secure Boot）；**不要把开发证书私钥提交到仓库或公开发布**；
- 证书过期/换机重新构建时需重新生成并信任。

### 3.2 配置切换风险

- **原厂配置 1 下 `MI_03` 是正常 HID，不是显示接口**。千万不要在配置 1 下安装 `DFRDisplayUmdf.inf`，否则会抢占原厂 HID；
- 切换配置 2 使用 `DFRUsbCcgp.inf` 把 `OriginalConfigurationValue` 设为 `1`（0 基索引：0=配置1，1=配置2，2=配置3）；
- 建议每次切换/装驱动前备份：
  - `pnputil /enum-drivers`
  - 父设备与 `MI_02` / `MI_03` 的设备实例注册表导出
  - 当前设备管理器状态
- 设备管理器里出现 `NCM Data`、`Apple USB SEP Interface`、带黄色感叹号的网络适配器（`MI_04/05`）以及蓝牙 `AAP Server`/`SerialPort` 是**预期现象**，不影响 Touch Bar；不要为了消感叹号去卸载父设备或动 `MI_02/MI_03`。

### 3.3 MI_02 触摸接口

- 配置 2 下 `MI_02` 原来绑 Apple 的 `oem59.inf`（`AppleDFR`），其根键 `LowerFilters=AppleDFR` 会导致 Code 10；
- 备份后删除该 `LowerFilters` 值并重启设备，系统 `HidUsb` 会接管，暴露 53 字节 digitizer 集合（usage_page `0x000d` / usage `0x0005`）。

### 3.4 目录 Low Integrity 问题（重要）

如果项目目录/压缩包是从受控环境复制而来，可能继承 `Low Mandatory Level` 完整性标签：

- 症状：TouchBarStudio 窗口能开，但**托盘图标不出现**、设置/配置和开机自启写不进去、日志写不进去；
- 原因：exe 以 Low 完整性运行，`Shell_NotifyIcon` 返回 `ERROR_ACCESS_DENIED (5)`；
- 修复（PowerShell）：
  ```powershell
  icacls "<项目目录>" /setintegritylevel "(OI)(CI)Medium" /T /Q
  ```
- 验证：`icacls <exe>` 应显示 `Medium Mandatory Level`；重新启动 exe 后任务栏应出现图标。

## 4. 回滚 / 卸载顺序

> 发布包的 `oemXX.inf` 编号因机器而异，务必先 `pnputil /enum-drivers` 查实际发布的 INF 名，不要照抄编号。

管理员命令提示符 / PowerShell：

1. 先删除显示驱动（避免配置 1 下抢绑 MI_03）：
   ```powershell
   pnputil /delete-driver oemXXX.inf /uninstall /force
   ```
2. 再删除复合设备配置切换包：
   ```powershell
   pnputil /delete-driver oemYYY.inf /uninstall
   ```
3. 恢复 `MI_02` 根键 `LowerFilters = AppleDFR`（使用安装前导出的 `.reg` 备份）；
4. 删除父设备 `Device Parameters\OriginalConfigurationValue`（或恢复原值）；
5. 如需彻底移除信任：从 `LocalMachine\Root` / `TrustedPublisher` 删除 `T1 DFRDisplay UMDF Development` 证书；
6. 重启系统，确认设备管理器回到原厂状态。

## 5. 设备管理器里的“未知设备”说明

| 设备 | 实际归属 | 说明 | 要不要处理 |
| --- | --- | --- | --- |
| `NCM Data`（`MI_05`）+ 带叹号的网络适配器（`MI_04`） | T1 的 CDC-NCM 虚拟网卡（控制+数据） | Windows 缺少完整 NCM 驱动，控制接口被识别为 Net 设备但启动失败 | 不需要，不影响 Touch Bar |
| `Apple USB SEP Interface`（`MI_07`） | T1 Secure Enclave 通道 | Windows 无 Apple SEP 驱动，无法驱动 | 不需要 |
| `AAP Server ×2`、`SerialPort ×2` | **蓝牙** `BTHENUM`（Apple 蓝牙配件服务），不是 T1 USB | 状态正常，只是无类驱动被归到“其他设备” | 不需要 |

真正的错误只有 `MI_04 / MI_05 / MI_07` 三项；`MI_02/MI_03/父设备` 正常即可。若确实想减少设备管理器黄色感叹号，可以右键**禁用**这些无关条目，但不要卸载父设备或删除驱动包。

## 6. 已知限制与排障

- **设备重启后 Code 10**：不要对 `D3Final` 执行 park；本项目只在 `TargetState == WdfPowerDeviceD3 (S3)` 时 park，重启/禁用/关机跳过；
- **再次双击快捷方式没反应**：程序关闭按钮只是隐藏到托盘；当前版本第二次启动会发命名事件唤出旧实例窗口（正常约 0.5 秒内出现）；彻底退出请用托盘右键 → 退出；
- **中文界面**：`Loc.cs` 支持 `en/ru/ky/zh`，默认 `auto` 在中文系统自动选 `zh`；
- **开机自启**：写入 `HKCU\Software\Microsoft\Windows\CurrentVersion\Run\TouchBarStudio = "<exe 全路径>" --hidden`；
- **Windows 更新/Apple 固件更新** 可能改变 USB 描述符、电源行为或驱动签名要求，升级前请备份。

## 7. 安全与合规

- 本仓库不包含 Apple 原厂驱动/固件、个人机器注册表备份、私钥或证书导出文件；
- 驱动与工具仅供研究与个人设备使用，**不提供任何明示或暗示的担保**；
- 使用前请确认你拥有设备、允许修改驱动与 USB 配置，并理解回滚步骤。