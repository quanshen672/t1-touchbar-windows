# 配置 2 实测结果与结论（2026-12-24，已更正 Class_10 误读）

> **更正说明（重要）**：本文档早先版本把 Windows 兼容 ID 中的 `Class_10` 误读为十进制 10
> （CDC-Data）。实际上兼容 ID 中的类号是**十六进制**：`Class_10` = `0x10` =
> `USB_CLASS_AUDIO_VIDEO`，而 CDC-Data 是 `0x0a`（同表 MI_05 的 `Class_0a`）。
> 依据：
> - Windows SDK `shared\usbspec.h`（10.0.28000.0）：
>   `#define USB_DEVICE_CLASS_CDC_DATA 0x0A`、
>   `#define USB_DEVICE_CLASS_AUDIO_VIDEO 0x10`；
> - Linux `include/uapi/linux/usb/ch9.h`：
>   `USB_CLASS_CDC_DATA = 0x0a`、`USB_CLASS_VIDEO = 0x0e`、`USB_CLASS_AUDIO_VIDEO = 0x10`；
> - 同一张实测表里 MI_05 是 `Class_0a`（CDC-Data），MI_03 是 `Class_10`，两者不同类。

---

## 结论

**配置 2 就是 T1Bridge `t1_cfgsel.c` 描述的 8 接口显示配置。**

- `t1_cfgsel_is_display_configuration()` 要求：`bNumInterfaces == 8`；接口 3（`T1_DISPLAY_INTERFACE`）
  为 `USB_CLASS_AUDIO_VIDEO (0x10), 0, 0` 且带 Bulk IN `0x85` / Bulk OUT `0x02`；接口 4 为
  NCM 控制（`0x02/0x0d/0`，0 端点）；接口 5 为 NCM 数据 alt 1（`0x0a/0/1`，Bulk `0x86`/OUT）；
  接口 7 为 SEP（`0xff/0xf9/0x11`）。
- 配置 2 的 Windows 实测共有 **7 个 PnP 节点，对应 8 个 USB 接口（0~7）**：MI_00 是 UVC
  合并接口（接口 0 UVC Control + 接口 1 UVC Streaming，由 IAD 合并成一个 PnP 设备），
  其余 MI_02~MI_07 一一对应接口 2~7。逐项对比：

| USB 接口 | Windows 实测（配置 2） | `t1_cfgsel.c` 要求 | 一致 |
|---|---|---|---|
| 接口 0+1 | MI_00 `Class_0e`（UVC Control + Streaming，IAD 合并） | UVC Control + Streaming（占 2 个接口） | 一致 |
| 接口 2 | MI_02 `Class_03` HID（Apple Touch Bar） | HID Touch Bar | 一致 |
| 接口 3 | MI_03 `Class_10` / Sub `00` / Prot `00` = **0x10 Audio/Video** | `USB_CLASS_AUDIO_VIDEO (0x10), 0, 0` | 完全一致 |
| 接口 4 | MI_04 `Class_02/0d`（NCM 控制） | `USB_CLASS_COMM (0x02), NCM (0x0d), 0` | 一致 |
| 接口 5 | MI_05 `Class_0a / 00 / 00`（CDC-Data） | `USB_CLASS_CDC_DATA (0x0a), 0, 1 (alt 1)` | 一致 |
| 接口 6 | MI_06 `Class_03` HID | HID | 一致 |
| 接口 7 | MI_07 `Class_ff/f9/11`（SEP） | `VENDOR_SPEC (0xff), 0xf9, 0x11` | 一致 |

因此：

- **`DFRDisplayUmdf.inf` 匹配 `USB\VID_05AC&PID_8600&MI_03` 是正确的**，不是误配；
- `DFRUsbCcgp.inf` 的 `OriginalConfigurationValue` 应为 **1**（0 基配置索引：0=配置 1 原厂，
  1=配置 2，2=配置 3），该值在配置 2 实验与配置 3 实验中都验证了语义：
  - 值 1 → 重启后枚举出配置 2（7 个 PnP 节点 / 8 USB 接口，含 MI_03 `Class_10`）；
  - 值 2 → 重启后枚举出配置 3（5 个 PnP 节点，无 AV 类接口，已排除）。

## 配置 2 实测表（原始数据）

| PnP 节点 | 兼容 ID（class/subclass/protocol） | 驱动 | 状态 |
|---|---|---|---|
| MI_00 | `Class_0e` UVC（IAD 合并接口 0+1） | usbvideo | OK |
| MI_02 | `Class_03/01/01` HID（Apple Touch Bar） | oem59 AppleDFR | Code 10 |
| MI_03 | `Class_10/00/00`（**0x10 USB_CLASS_AUDIO_VIDEO**） | 无 | Code 28 |
| MI_04 | `Class_02/0d` NCM 控制 | usbncm | Code 10 |
| MI_05 | `Class_0a/00/00`（0x0a CDC-Data） | 无 | Code 28 |
| MI_06 | `Class_03` HID | HidUsb | OK |
| MI_07 | `Class_ff/f9/11` SEP | 无 | Code 28 |

> 配置 2 下 Apple Touch Bar（MI_02，oem59 AppleDFR）是 Code 10，可能因为原厂 AppleDFR
> 驱动只在配置 1 下工作；这不影响显示接口 MI_03 的绑定。

## 配置 3 实测表（已排除）

| PnP 节点 | 兼容 ID（class/subclass/protocol） | 驱动 | 状态 |
|---|---|---|---|
| MI_00 | `Class_0e` UVC | usbvideo | OK |
| MI_02 | `Class_03/01/01` HID（Apple Touch Bar） | oem59 AppleDFR | OK |
| MI_03 | `Class_03` HID | HidUsb | OK |
| MI_04 | `Class_02/0d` NCM 控制 | usbncm | Code 10 |
| MI_05 | `Class_0a/00/01` CDC-Data | 无 | Code 28 |

配置 3 只有 5 个接口，没有 AV 类（0x10）接口，不符合 `t1_cfgsel.c` 的 8 接口条件。

## 配置 1（原厂）描述符 dump（只读）

`tools/t1_usb_descriptor_dump.py`（hub IOCTL `USB_GET_DESCRIPTOR_FROM_NODE_CONNECTION`，只读）：

- `bNumConfigurations = 3`，`bConfigurationValue = 1`（当前），`bcdDevice = 0x0101`；
- 配置 1（469 字节，4 个接口）：

| 接口 | class/sub/prot | 端点 |
|---|---|---|
| MI_0 | 0x0e / 0x01 / 0x00（Video Control） | — |
| MI_1 | 0x0e / 0x02 / 0x00（Video Streaming，alt 0） | Bulk IN 0x81 |
| MI_2 | 0x03 / 0x01 / 0x01（HID boot keyboard） | Interrupt IN 0x83 |
| MI_3 | 0x03 / 0x00 / 0x01（HID mouse） | Interrupt IN 0x85 |

- 配置 2 和配置 3 的描述符在配置 1 下**读不到**：hub IOCTL 对非当前配置返回 WinError 31
  （设备不响应）。要在配置 2 当前生效时才能 dump 到配置 2 的完整描述符（含端点）。

## 唯一尚未实机确认的边界

- 配置 2 下 **MI_03 内部的端点描述符**（预期 Bulk IN `0x85` / Bulk OUT `0x02`）尚未直接读到，
  因为之前 descriptor dump 都是在配置 1/3 下做的，非当前配置报 WinError 31；
- 切到配置 2 后，可在配置 2 当前生效时用 `tools/t1_usb_descriptor_dump.py` 读取完整描述符
  并核对端点；随后把 `DFRDisplayUmdf.inf` 绑定到 MI_03，即可进入端点打开与 GINF 握手验证。

## 当前进度（2026-12-24 晚）

- 已把 `DFRUsbCcgp.inf` 的 `OriginalConfigurationValue` 改回 **1**（选配置 2），重新 Inf2Cat
  （Errors: None / Warnings: None）并重签（证书指纹 `631F16A14D15828D95854B3834D1EBF13D4D0577`，
  私钥仍在 `CurrentUser\My`）；
- 已重新把该证书加入 `LocalMachine\Root` 与 `TrustedPublisher`，`signtool /pa /c` 验证通过；
- 已通过 `pnputil /add-driver DFRUsbCcgp.inf /install` 安装，发布名 `oem108.inf`，返回 3010
  （需重启生效）；当前复合父设备 `USB\VID_05AC&PID_8600\5&1F3E3F24&0&3` 驱动为 `oem108.inf`，
  `OriginalConfigurationValue = 1`；
- **尚未重启**，当前接口仍是原厂配置 1 的 3 个（MI_00/02/03），均 OK。

## 重启后的验证步骤（配置 2 当前配置）

1. 确认配置 2 枚举出 7 个 PnP 节点（8 USB 接口），重点记录 MI_03 的兼容 ID
   （应为 `USB\COMPAT_VIDAC_05ac&Class_10&SubClass_00&Prot_00`）；
2. `python tools\t1_usb_descriptor_dump.py` 在当前配置 2 下 dump 完整描述符，核对接口 3 的端点
   是否为 Bulk IN `0x85` / Bulk OUT `0x02`；
3. 若端点吻合：安装 `DFRDisplayUmdf.inf`（匹配 `USB\VID_05AC&PID_8600&MI_03`；需先确认签名
   信任仍在），pnputil 返回 3010 后重启（或让 PnP 立即重启设备），检查 MI_03 是否变为
   OK（驱动已启动 = D0Entry 中的 clear halt + GINF/REDY/CLRD 握手成功）或记录 Code 10
   的具体失败位置；
4. 驱动成功启动后，再验证发帧 / 实际显示（`DFRDisplayUmdf` 用户态接口 / TouchBar 显示工具）；
5. 任何失败都按 `backup/LIVE-TEST-STATE.md` 回滚到配置 1 原厂状态。

## 回滚方法（配置 2 实验后如需回滚）

1. 管理员：`pnputil /delete-driver oem108.inf /uninstall`（如装了显示驱动包，先删其 oemNN.inf）；
2. 确认复合父设备回到 `oem42.inf`；必要时用设备管理器“从磁盘安装”
   `backup\stock-2026-12-24\oem42\appleusbcompositedevice.inf`；
3. 删除 `HKLM\SYSTEM\CurrentControlSet\Enum\USB\VID_05AC&PID_8600\5&1F3E3F24&0&3\Device Parameters\OriginalConfigurationValue`；
4. `certutil -delstore Root 631F16A14D15828D95854B3834D1EBF13D4D0577` 和
   `certutil -delstore TrustedPublisher 631F16A14D15828D95854B3834D1EBF13D4D0577`；
5. 重启；核对 Apple 设备问题数 0、复合父设备 `oem42.inf`、无 `OriginalConfigurationValue`。

## INF 现状

- `DFRUsbCcgp.inf`：`OriginalConfigurationValue = 1`（选配置 2）；
- `DFRDisplayUmdf.inf`：匹配 `USB\VID_05AC&PID_8600&MI_03`（正确；仅应在配置 2 下安装）；
- `T1UmdfTransport.c` / `T1Display.c`：传输协议（Bulk 0x85/0x02、GINF/REDY/CLRD、
  8 次有界读取、UDCL 不校验时间戳）保持不变。
---

## 实机验证结果（2026-12-24 22:30 左右，重启进入配置 2 后）

- 已重启（LastBootUpTime 2026-12-24 22:26:28），`OriginalConfigurationValue = 1`，复合父设备 `oem108.inf`；
- 配置 2 枚举确认：7 个 PnP 节点（MI_00/02/03/04/05/06/07，对应 8 个 USB 接口）；MI_03 兼容 ID
  `USB\COMPAT_VIDAC_05ac&Class_10&SubClass_00&Prot_00`（0x10 = `USB_CLASS_AUDIO_VIDEO`），Code 28；
- `tools/t1_usb_descriptor_dump.py` 在配置 2 下仍只返回配置索引 0（bConfigurationValue=1，4 接口），
  索引 1/2 返回 WinError 31，未能直接读到配置 2 端点描述符；
- 安装 `DFRDisplayUmdf.inf`（`pnputil /add-driver ... /install`，发布名 `oem109.inf`）返回 0，
  **MI_03 立即启动成功**：Status OK、ProblemCode 0、DriverDesc “Touch Bar Display (UMDF 2)”、
  DriverInfPath `oem109.inf`、Stack `\Driver\WUDFRd,\Driver\usbccgp`、DN_STARTED=True；
  - 驱动 PrepareHardware 用 `WdfUsbTargetDeviceSelectConfig(SINGLE_INTERFACE)` 选中 MI_03 的接口，
    并成功找到 Bulk IN 与 Bulk OUT 两个管道（否则会 STATUS_INVALID_DEVICE_STATE / Code 10）；
  - D0Entry 调用 `T1UmdfInitializeTransport` → `T1DisplayInitialize`（clear halt 两个 Bulk 管道、
    GINF → 8 次有界读取 → 校验 → REDY → CLRD），失败会返回错误并使设备 Code 10；
    设备 OK 说明握手成功，随后 D0Entry 的 `DFRDisplayClear`（全黑帧发送 + UDCL 确认）也成功；
- 用户态工具 `tools/t1_frame_test.py` 通过 `GUID_DEVINTERFACE_DFRDisplayKm` 发送
  `IOCTL_DFR_UPDATE_FRAMEBUFFER`：2170×60 白色帧发送成功（IOCTL 返回 0），
  说明 GINF 解析出的尺寸为 2170×60、像素格式 0x52474241 匹配，整帧 Bulk 写 + UDCL 确认成功。
  视觉确认（Touch Bar 是否实际亮起）待用户确认。

结论：**配置 2 显示接口 MI_03 已绑上自研 UMDF 驱动并成功启动，T1 显示初始化与发帧链路实机打通。**

### 目视确认（用户反馈，2026-12-24 晚）

- 2170×60 全白帧：**Touch Bar 实际亮起白色** → 显示全链路实机验证通过；
- 三色条测试帧（工具按每像素 3 字节写入，左/中/右分别为 `(255,0,0)` / `(0,255,0)` / `(0,0,255)`）：
  用户反馈从左到右为 **红 / 绿 / 蓝** → 像素字节序为 **R,G,B**（3 字节/像素，与工具写入顺序一致），
  左右方向正常、无镜像。

### 最终验证（2026-12-24 深夜，驱动 2.7.0.0 / oem116.inf）

- S3 睡眠/唤醒实测成功：D0Exit TargetState=4 (WdfPowerDeviceD3) → park（CLRD×2、控制传输
  0x21/0x09/0x0303/index 6 15/15 字节、CLRD×1，返回 T1_OK）；D0Entry PreviousState=4 →
  clear halt OUT/IN、GINF 65 字节、REDY、CLRD、额外 CLRD、黑帧清屏 + UDCL 全部成功；
  唤醒后三色条帧目视可见（红/绿/蓝）；
- 设备重启/禁用/关机的 D0Exit TargetState=5 (WdfPowerDeviceD3Final)：必须在 D3Final 跳过 park
  （此时 USB 端口未挂起，park 后 T1 不响应 GINF，D0Entry 连续 8 次只能读到旧的 16/40 字节应答而失败）；
  最终驱动条件为 `Display.ready && TargetState == WdfPowerDeviceD3`；
- 最终驱动已移除临时文件日志，版本 2.7.0.0（oem116.inf），旧版驱动包已清理；
- 原始睡眠/唤醒日志存档 `backup/sleep-resume-trace.bin`。
- **回滚警告**：`DFRDisplayUmdf.inf` 匹配 `PID_8600&MI_03`；配置 1 下 MI_03 是原厂 HID 接口。
  回滚前必须先 `pnputil /delete-driver oem116.inf /uninstall /force` 再切回配置 1，否则会抢绑 HID。

### 触摸输入验证（2026-12-24 23:11，配置 2）

- 配置 2 下 MI_02（Apple Touch Bar，`USB\VID_05AC&PID_8600&MI_02`）原先绑定 oem59 AppleDFR 后为 Code 10；
  其根键 `LowerFilters = AppleDFR`（oem59.inf [HW] 写入）使 AppleDFR 作为下层过滤驱动启动失败；
- 备份并删除 MI_02 根键 `LowerFilters` 值后重启设备：MI_02 变为 Status OK，栈 `\Driver\HidUsb,\Driver\usbccgp`，
  生成 HID 集合 `HID\VID_05AC&PID_8600&MI_02\...`：
  - usage_page = 0x000d（Digitizers），usage = 0x0005（Touch Pad/屏幕），input_report_bytes = **53**；
  - `docs/probe-hid-config2-nofilter.json` 为此时 HID 元数据（另有 0xff12 vendor collection 10 字节输入/116 字节 feature）；
- 新增 `tools/t1_touch_probe.py`（以 overlapped ReadFile 读取 53 字节输入报告，调用 `T1Protocol.dll` 的
  `T1ParseTouchInput` / `T1ScaleTouchContact`）；用户手指在 Touch Bar 上触摸/滑动期间读到 **200 条报告，0 错误**：
  - 报告长度 53，byte0（report ID）= 0x00，`count=1`，`tip=1`，`in_range=1`；
  - contact id 随每次触摸变化（6、7、9…），raw x 随滑动变化（示例 2808→16685），raw y=63；
  - 缩放（2170×60）：px x 223.9→1102.4、px y 29.3（y 居中，符合单指沿条滑动）；`scale_rc=0`；
  - 日志存档：`docs/touch-probe-config2.log`；
- 说明：触摸报告解析链路已验证（53 字节含 report ID 路径），但尚未把触摸接入系统级输入/鼠标/触控逻辑，
  也未验证多指；恢复原厂触摸行为需把 MI_02 `LowerFilters` 加回 `AppleDFR`（备份 `backup/mi02-LowerFilters.txt`）。

### 触摸+显示闭环演示（2026-12-24 23:20，用户目视确认）

- 新增 `tools/t1_touchbar_demo.py`：读 digitizer HID 53 字节报告 → `T1ParseTouchInput`/`T1ScaleTouchContact`
  → 在 2170×60 帧缓冲里画彩色光标并通过 `IOCTL_DFR_UPDATE_FRAMEBUFFER` 发回显示；
- 实测日志 `docs/touchbar-demo.log`：`reports=1212 active_reports=1206 max_contacts=2 frames=1195`；
- 用户反馈：光标“完全可以跟着移动”，两指同时触摸出现“两个手指两种颜色”的光标；
- 帧缓冲布局经实测确认：**列主序 RGB24**，字节偏移 = `(x * 60 + y) * 3`（x=0 在左；y 方向未单独验证）；
- 说明：这是演示工具层面的闭环，尚未接入 Windows 系统光标/手势或第三方 TouchBar 应用。

### TouchBarStudio 适配（2026-12-24 23:5x，选项 1 实机验证）

- 安装 .NET 10 SDK（winget Microsoft.DotNet.SDK.10 10.0.405）；复制上游 DFRDisplayKm-master 的
  TouchBarStudio + DFRDisplayUm.Interop 到 `prototype/touchbar-studio-t1/`；
- 仅改 `TouchInput.cs`：HID VID/PID 0x8302→0x8600，并按 `GetMaxInputReportLength()==53`
  筛选 digitizer 集合（排除同 PID 的 0xff12 vendor 集合）；显示路径未改（GUID/IOCTL 与自研驱动一致）；
- `dotnet build -c Release` 0 错误；用 `dotnet TouchBarStudio.dll` 启动；
- 用户实机反馈：Touch Bar 出现默认 TouchBarStudio 界面（时钟/滑块/亮度/音量等），画面方向正确，
  窗口状态栏 `Touch: active`，点击有反应（滑动尚未测试）；
- 由此也确认帧缓冲像素排列与 TouchBarStudio 的“列主序、每列从底行向上”一致。
- 启动脚本：`prototype/touchbar-studio-t1/Run-TouchBarStudio.cmd`；说明 `README-T1.md`。

### TouchBarStudio 最终确认（2026-12-24 深夜）

- 用户反馈：滑块拖动正常，界面控件“基本都正常”；配合此前“显示/方向正常、Touch: active、点击有反应”，
  TouchBarStudio（适配 PID 8600 + 53 字节 digitizer 选择）在 T1 配置 2 + 自研 UMDF 显示驱动下功能可用；
- 结论：Windows 侧“驱动只管显示（IOCTL）+ Windows 内置 HID 驱动提供 digitizer + 用户态 TouchBarStudio
  负责 UI/触摸命中/动作”的完整链路已在 T1 实机跑通；复现入口 `prototype/touchbar-studio-t1/Run-TouchBarStudio.cmd`。

### 最终用户复测确认（2026-12-24 收尾）

- **底/顶方向确认正常**：TouchBarStudio 的“列主序、每列从底行向上”像素排列在 T1 面板上方向正确，y 轴方向确认；
- **睡眠恢复正常**：在最终 2.7.0.0 环境（TouchBarStudio 运行中）再次做 S3 睡眠/唤醒，唤醒后显示/触摸恢复正常；
- 至此显示、触摸、S3 park/rearm、TouchBarStudio 应用层全部在最终状态实机验证通过。
