> **AI 读版 · 历史交接附录**　先看 [当前维护入口](./README_AI.md) 和 [人读版](./README.md)。下文保留早期测试现场，路径和状态可能过期。v1.0.4 见第 8.6 节。


# T1 Touch Bar Windows 驱动研究 — 交接文档

> 更新时间：2026-12-24 深夜（最终验证完成）
> 机器：MacBookPro14,3（Apple T1 iBridge，USB `05ac:8600`）
> 项目目录：`t1-dfr-research/`；D: 盘副本：`D:\t1-dfr-research\`、`D:\t1-dfr-research-2026-12-24.zip`

---

## 1. 一句话现状

**Windows 下 Apple T1 Touch Bar 自研 UMDF 驱动已实机跑通显示与 S3 睡眠恢复。**
当前系统处于 USB 配置 2，复合父设备 `oem108.inf`（`OriginalConfigurationValue=1`），
显示接口 MI_03（`USB\VID_05AC&PID_8600&MI_03`，Class 0x10 `USB_CLASS_AUDIO_VIDEO`）绑定
`DFRDisplayUmdf.inf` **v2.7.0.0（`oem116.inf`）**，Status OK；2170×60 帧可显示（全白与
红/绿/蓝三色条均经用户目视确认，像素字节序 R,G,B）；真实 S3 睡眠/唤醒的 park → rearm
链路已通过（日志存档 `backup/sleep-resume-trace.bin`）。

**触摸输入**：配置 2 下 MI_02（Apple Touch Bar）移除 `AppleDFR` LowerFilters 后以 inbox HidUsb 工作，
暴露 53 字节 digitizer HID 集合（usage_page 0x000d/usage 0x0005）；`tools/t1_touch_probe.py` 实测
200 条触摸报告全部被 `T1ParseTouchInput` 解析成功（单指滑动，raw x 2808→16685、y=63，缩放 px y=29.3），
日志 `docs/touch-probe-config2.log`；`tools/t1_touchbar_demo.py` 进一步打通触摸→显示闭环：
1212 条报告（max_contacts=2）实时重绘 1195 帧，用户确认单指光标跟手、双指同时显示两种颜色光标
（日志 `docs/touchbar-demo.log`）。**尚未把触摸接入 Windows 系统光标/手势或第三方 TouchBar 应用。**
**TouchBarStudio 已适配并实机运行**：复制上游 `DFRDisplayKm-master` 的 TouchBarStudio 到
`prototype/touchbar-studio-t1/`，仅改 `TouchInput.cs`（PID 0x8302→0x8600，并按 53 字节输入报告筛选
digitizer 集合），显示 IOCTL/GUID 复用自研 UMDF 驱动；.NET 10 编译通过，默认界面（时钟/滑块/亮度/音量）
显示正常、方向正确、窗口状态栏 `Touch: active`、点击有反应、**滑块拖动正常**（用户反馈“基本都正常”）。
启动脚本 `Run-TouchBarStudio.cmd`。尚未完成：自定义更多页面/动作的深度测试、休眠测试（本机休眠被禁用）。

---

## 2. 目录结构

```
t1-dfr-research/
├─ HANDOVER.md                          # 本文件
├─ docs/
│  ├─ T1_WINDOWS_FEASIBILITY.md         # 主文档：阶段 0~6 全记录
│  ├─ CONFIG2_FINDINGS.md               # 配置 2/3 实测、Class_10 更正、最终验证与回滚警告
│  ├─ probe-hid-stock.json              # 原厂 HID 集合只读探针结果
│  ├─ probe-usb-descriptors.json        # 配置 1 只读描述符 dump
│  ├─ probe-usb-descriptors-config2.json / -config3.json  # 配置 2/3 下尝试 dump（仅返回索引 0）
│  ├─ phase1/2/3-test-results.txt       # 离线测试输出记录
├─ prototype/
│  ├─ t1-protocol/                      # 纯 C 协议/状态机/触摸解析（无 OS 依赖）
│  │  ├─ T1Protocol.h/.c                # 报文构造/校验、GINF/UDCL 校验
│  │  ├─ T1Display.h/.c                 # 显示状态机 + 传输回调 + Park/Clear + ParkReport
│  │  ├─ T1Touch.h/.c                   # 触摸报告解析（52/53 字节）
│  │  ├─ build.bat                      # MSVC 构建测试 DLL
│  │  ├─ test_t1_protocol.py            # 9 项
│  │  ├─ test_t1_display.py             # 17 项（含 park 序列、模拟 T1 设备）
│  │  ├─ test_t1_touch.py               # 14 项
│  │  └─ build/T1Protocol.dll           # 测试 DLL（共 40 项通过）
│  └─ t1-umdf/                          # UMDF 2.15 驱动（基于 awalol/DFRDisplayKm-UMDF）
│     ├─ DFRDisplayKm/                  # 驱动源码
│     │  ├─ T1UmdfTransport.c/.h        # T1_TRANSPORT → WDF 管道/控制传输适配
│     │  ├─ Device.c / DfrDisplay.c     # D0Entry rearm / D0Exit park / 发帧 T1 路径
│     │  ├─ DFRDisplayUmdf.inf          # 匹配 USB\VID_05AC&PID_8600&MI_03，DriverVer 2.7.0.0
│     │  ├─ DFRUsbCcgp.inf              # 复合父设备配置切换包（OriginalConfigurationValue=1）
│     │  └─ ...
│     ├─ build-t1-umdf.cmd              # 手工 MSVC + WDK tracewpp/rc 构建
│     ├─ Sign-T1Driver.ps1              # 自签名（证书 + DLL/CAT）
│     ├─ README.md                      # 驱动说明与状态
│     └─ build/DFRDisplayUmdf/x64/Release/  # DLL/INF/CAT/CER 产物
├─ tools/
│  ├─ t1_frame_test.py                  # 发帧工具（白色/三色条/任意 rgb，IOCTL_DFR_UPDATE_FRAMEBUFFER）
│  ├─ t1_hid_probe.py                   # 只读 HID 探针
│  └─ t1_usb_descriptor_dump.py         # 只读 USB 描述符 dump
├─ backup/
│  ├─ stock-2026-12-24/                 # 原厂备份（oem42 包、Enum/类键 .reg、设备快照）
│  ├─ LIVE-TEST-STATE.md                # 当前实机状态、验证记录、回滚步骤
│  ├─ sleep-resume-trace.bin            # S3 睡眠/唤醒驱动调试日志（16 字节/条：tag,a,b,c）
│  ├─ rollback.cmd / rollback-log*.txt
└─ upstream/                            # 参考源码（T1Bridge Linux、awalol UMDF、Asylbek KMDF）
```

---

## 3. 已完成技术成果

### 3.1 协议层 `T1Protocol.c`
- GINF/REDY/CLRD 32 字节请求、帧请求（60 字节头 + 像素 + 80 字节 footer，16 字节对齐）、
  UDCL 确认校验（T1 不校验时间戳）；与 T1Bridge 逐字节对齐；9 项离线测试通过。

### 3.2 显示状态机 `T1Display.c`
- `T1DisplayInitialize`：clear halt → GINF → 最多 8 次有界读取（65 字节缓冲，跳过陈旧/不匹配应答）
  → 校验 65 字节 GINF → REDY → CLRD；
- `T1DisplaySendFrame`：矩形边界检查 → 组帧 → 单次 Bulk 写 → 8 次有界读取等 40 字节 UDCL；
- `T1DisplayClear`：发送 CLRD 键（32 字节）；
- `T1DisplayPark`（新增）：CLRD ×2 → `control(0x21, 0x09, 0x0303, 6, 15 字节报告)` → CLRD ×1；
  即使 control 失败也会发最后 CLRD 并返回 `T1_ERR_IO`；
- 传输回调：`reset_endpoints` / `write` / `read` / `control`（可选，仅 park 使用）；
- 17 项离线测试（含 park 顺序/控制包/失败路径、`SimulatedT1Device` 整段会话）。

### 3.3 触摸解析 `T1Touch.c`
- 52/53 字节报告解析（10 个 4 字节 contact 槽 + 12 字节 vendor tail）、id/tip/in-range、
  坐标范围、重复 id 校验；14 项离线测试通过（尚未接入真实 HID 输入）。

### 3.4 UMDF 驱动 `prototype/t1-umdf/`（v2.7.0.0）
- `T1UmdfTransport.c`：reset = `WdfUsbTargetPipeResetSynchronously`（OUT→IN，1000ms）；
  write/read 复用同步 Bulk 助手（读带容量钳制）；新增 `T1UmdfControl` 用
  `WdfUsbTargetDeviceSendControlTransferSynchronously` 发送 park 的 HID SET_REPORT（`bmRequestType=0x21`）；
- `Device.c`：
  - `D0Entry`：`T1UmdfInitializeTransport` → 额外一次 `T1DisplayClear`（rearm）→ 更新宽高/格式 →
    `DFRDisplayClear` 全黑帧清屏；任何一步失败返回错误（设备 Code 10）；
  - `D0Exit`：**仅当 `Display.ready && TargetState == WdfPowerDeviceD3`（S3 睡眠）** 执行
    `T1DisplayPark`，随后 `Sleep(100)` 与 `T1DisplayShutdown`；
    设备重启/禁用/关机（`WdfPowerDeviceD3Final`）跳过 park（实测该路径 park 会让 T1 停住，
    紧接着的 GINF 8 次读取全是旧 16/40 字节应答 → rearm 失败 Code 10）；
- `DfrDisplay.c`：`DFRDisplayTransferFrameBuffer` 用 `T1FrameRequestSize` + `T1DisplaySendFrame`；
- `DFRDisplayUmdf.inf`：匹配 `USB\VID_05AC&PID_8600&MI_03`，`DriverVer=12/24/2026,2.7.0.0`；
- 构建：Windows SDK 10.0.28000.3231 + WDK 10.1.28000.2526，`build-t1-umdf.cmd`（MSVC cl/link +
  tracewpp + rc），`Inf2Cat` Errors/Warnings None；
- 签名证书：`CN=T1 DFRDisplay UMDF Development`，指纹 `631F16A14D15828D95854B3834D1EBF13D4D0577`，
  私钥在 `CurrentUser\My`，公钥在 `LocalMachine\Root` 与 `TrustedPublisher`。

---

## 4. 实机验证结果（重要）

### 4.1 USB 配置结论
| 配置 | PnP 节点/USB 接口 | 是否符合 `t1_cfgsel.c` 显示配置 |
|---|---|---|
| 1（原厂） | 3 / 4 | 否（摄像头 + HID 键盘 + HID 鼠标） |
| 2（`OriginalConfigurationValue=1`） | 7 / 8 | **是，逐项吻合**：MI_00 UVC(IAD 合并 0+1)、MI_02 HID Touch Bar、MI_03 **Class_10 (0x10 AUDIO_VIDEO)/0/0**、MI_04 NCM 控制、MI_05 CDC-Data(0x0a)、MI_06 HID、MI_07 SEP(0xff/f9/11) |
| 3（`OriginalConfigurationValue=2`） | 5 / 5 | 否（无 AV 类接口） |

> 更正：Windows 兼容 ID 的类号是十六进制；`Class_10` = 0x10 = `USB_CLASS_AUDIO_VIDEO`
> （Windows SDK `usbspec.h`：`USB_DEVICE_CLASS_AUDIO_VIDEO 0x10`；CDC-Data 是 0x0a）。

### 4.2 显示链路（已通过）
- 安装 `DFRDisplayUmdf.inf` 到 MI_03 后立即 Status OK、ProblemCode 0，驱动 `PrepareHardware`
  选中 MI_03 单接口并找到 Bulk IN/OUT；`D0Entry` 握手与黑帧清屏成功；
- `tools/t1_frame_test.py` 发送 2170×60 全白帧 → **Touch Bar 亮起白色**（目视确认）；
- 三色条帧 `(255,0,0)/(0,255,0)/(0,0,255)` → **从左到右红/绿/蓝**（目视确认），
  确认像素字节序 R,G,B（3 字节/像素，直接透传），左右方向正常。

### 4.3 S3 睡眠/唤醒（已通过，日志 `backup/sleep-resume-trace.bin`）
- 睡前 D0Exit：TargetState = 4 (`WdfPowerDeviceD3`) → park：CLRD×2 写入成功、控制传输
  0x21/0x09/0x0303/index 6 返回 Status=0 / 15/15 字节、CLRD×1 成功，ParkResult=0；
- 醒来 D0Entry：PreviousState = 4 (`WdfPowerDeviceD3`) → clear halt OUT/IN 成功、GINF 65 字节、
  REDY、CLRD、额外 CLRD、黑帧 390752 字节 + UDCL 全部成功，设备 OK；
- 唤醒后三色条帧再次目视可见；**最终 2.7.0.0 + TouchBarStudio 运行状态下再次 S3 睡眠/唤醒，用户确认恢复正常**；
- 底/顶方向：TouchBarStudio 的列主序底行向上排列在 T1 上方向正确，用户确认底/顶正常。

### 4.4 设备重启 `pnputil /restart-device`（已通过）
- D0Exit TargetState = 5 (`WdfPowerDeviceD3Final`) → 跳过 park → D0Entry rearm 成功，Status OK；
- 调试曾证明：D3Final 下若 park，下一次 D0Entry 的 GINF 8 次读取全是旧的 16/40 字节应答，
  拿不到 65 字节 GINF，`T1DisplayInitialize` 返回 STATUS_DEVICE_DATA_ERROR → Code 10。

### 4.5 触摸输入（已通过单指实测）
- 配置 2 下 MI_02（`USB\VID_05AC&PID_8600&MI_02`）原绑 `oem59.inf` AppleDFR；其根键 `LowerFilters=AppleDFR`
  导致 Code 10。备份并删除该值、重启设备后 MI_02 Status OK，栈 `HidUsb → usbccgp`，
  HID 集合 `HID\VID_05AC&PID_8600&MI_02`：`usage_page=0x000d / usage=0x0005`，input report = **53 字节**；
- `tools/t1_touch_probe.py` 读取 200 条报告（0 错误）：byte0 report_id=0x00、`count=1`、`tip=1`、`in_range=1`，
  contact id 6/7/9，raw x 2808→16685（滑动）、raw y=63；`T1ScaleTouchContact` 缩放 2170×60 →
  px x 223.9→1102.4、px y 29.3，`scale_rc=0`；日志 `docs/touch-probe-config2.log`；
- 这验证了 `T1ParseTouchInput` 的 53 字节路径与真实 Windows HID 报告布局；并进一步用
  `tools/t1_touchbar_demo.py` 做了触摸→显示闭环：1212 条报告（1206 条有触点，max_contacts=2）实时重绘
  1195 帧，用户目视确认单指光标跟手、双指同时出现两种颜色的光标；帧缓冲列主序 RGB24
  `offset=(x*60+y)*3` 经实测确认（日志 `docs/touchbar-demo.log`）。尚未接入系统光标/应用。

### 4.6 TouchBarStudio 适配（已实机运行）
- 来源：`upstream/src/DFRDisplayKm-master`（Aibek Malikov fork of imbushuo/DFRDisplayKm），复制到
  `prototype/touchbar-studio-t1/`；.NET 10 SDK（10.0.405）通过 winget 安装；
- 仅改 `TouchInput.cs`：`GetHidDeviceOrNull(0x05ac, 0x8302)` → `GetHidDevices(0x05ac, 0x8600)`
  且筛选 `GetMaxInputReportLength() == 53` 的 digitizer 集合；`dotnet build -c Release` 0 错误；
- 启动用 `Run-TouchBarStudio.cmd`（底层 `dotnet TouchBarStudio.dll`；AppHost exe 直接从 PowerShell
  启动不稳定）；当前运行中的进程：`dotnet`，窗口标题 “Touch Bar Studio”；
- 用户实机反馈：Touch Bar 显示默认界面（时钟、滑块、亮度/音量等），**方向正常**，窗口状态栏
  `Touch: active`，**点击有反应**；滑块拖动等待复测；
- 其帧缓冲写法为“列主序、每列从底行向上 RGB24”，实机方向正确，与我们的列主序结论一致并补充了
  y 方向（self demo 用了列顶向下，仅因 y 居中未暴露差异）。

---

## 5. 复现步骤

### 5.1 离线测试（无需硬件）
```powershell
cd prototype\t1-protocol
cmd /c build.bat
python test_t1_protocol.py      # 9 项
python test_t1_display.py       # 17 项
python test_t1_touch.py         # 14 项  总计 40 项
```

### 5.2 构建与签名
```powershell
cd prototype\t1-umdf
cmd /c build-t1-umdf.cmd
powershell -NoProfile -ExecutionPolicy Bypass -File .\Sign-T1Driver.ps1
```

### 5.3 安装（仅在配置 2 下）
1. 确认 USB 已在配置 2：父设备 `oem108.inf`、`OriginalConfigurationValue=1`、枚举 7 个节点；
2. 证书进 `LocalMachine\Root` / `TrustedPublisher`（`certutil -addstore ...`）；
3. 管理员：`pnputil /add-driver ...\DFRDisplayUmdf.inf /install`（当前发布名 `oem116.inf`）；
4. 确认 MI_03 Status OK，然后：
```powershell
python tools\t1_frame_test.py            # 2170x60 全白
python tools\t1_frame_test.py bars       # 左红/中绿/右蓝
python tools\t1_frame_test.py 2170 60 0 0 0  # 清黑
```

---

## 6. 已知限制与后续方向

- **触摸输入**：已打通 HID 读取、解析、单指/双指验证与触摸→显示闭环演示（见第 4.5 节）；配置 2 下 MI_02
  原厂 `oem59.inf` AppleDFR 下层过滤驱动启动失败（Code 10），需先移除 MI_02 根键
  `LowerFilters = AppleDFR` 才能让 inbox HidUsb 暴露 53 字节 digitizer 集合（备份
  `backup/mi02-LowerFilters.txt`；回滚时需加回）。尚未把触摸报告接入 Windows 系统级输入/光标或
  TouchBarStudio；手势（滑动/长按识别）未实现。
- **TouchBarStudio 兼容**：驱动保留了 `IOCTL_DFR_UPDATE_FRAMEBUFFER` / `CLEAR_FRAMEBUFFER` /
  `QUERY_FN_KEY` 等接口；未实机跑过 TouchBarStudio。Fn 键通知（IOCTL_DFR_KBD_FN_*）未验证。
- **休眠**：本机休眠被禁用（虚拟机监控程序），只验证了 S3 待机；`WdfPowerDevicePrepareForHibernation`
  路径未处理。
- **陈旧应答**：每次 D0Entry 的 GINF 读取可能先收到旧的 16/32/40 字节应答；8 次上限内实测最多
  用 7 次读到 GINF。若未来出现更多残留应答，需要重新评估读取上限或先清空 IN 管道。
- **回滚危险**：`DFRDisplayUmdf.inf` 按硬件 ID 匹配 `PID_8600&MI_03`，配置 1 下 MI_03 是原厂 HID；
  回滚配置 1 前必须先删显示驱动包 `oem116.inf`（见第 7 节）。
- 本机 `bcdDevice=0x0101`；配置 2 端点描述符仍无法经 hub IOCTL 直接 dump（工具只返回配置索引 0），
  但驱动成功找到 Bulk IN/OUT 且 GINF/帧/控制传输均成功。

---

## 7. 当前系统状态与回滚

### 当前状态
- 复合父设备 `USB\VID_05AC&PID_8600\5&1F3E3F24&0&3`：`oem108.inf`（`dfrusbccgp.inf`），
  `OriginalConfigurationValue = 1`（配置 2）；
- MI_03 `USB\VID_05AC&PID_8600&MI_03\6&C3BB1E1&4&0003`：`oem116.inf`（`DFRDisplayUmdf.inf` v2.7.0.0），Status OK；
- 驱动存储中与 T1 相关的包：`oem108.inf`(dfrusbccgp)、`oem116.inf`(dfrdisplayumdf)；
- 证书指纹 `631F16A14D15828D95854B3834D1EBF13D4D0577` 在 `LocalMachine\Root` 与 `TrustedPublisher`；
- MI_02（Apple Touch Bar）：根键 `LowerFilters` 已删除（备份 `backup/mi02-LowerFilters.txt`，原值 `AppleDFR`），
  当前 Status OK，栈 `HidUsb → usbccgp`，53 字节 digitizer HID 集合可用；
- 临时调试文件/注册表值已清理；原厂备份在 `backup/stock-2026-12-24/`。

### 回滚到原厂配置 1（顺序很重要）
1. 管理员：`pnputil /delete-driver oem116.inf /uninstall /force`（**先删显示驱动包**，避免切回配置 1
   后显示驱动抢绑 MI_03 HID 接口）；
2. 管理员：`pnputil /delete-driver oem108.inf /uninstall`（返回 3010 需重启）；
3. 恢复 MI_02 原厂过滤驱动：管理员
   `reg add "HKLM\SYSTEM\CurrentControlSet\Enum\USB\VID_05AC&PID_8600&MI_02\6&C3BB1E1&4&0002" /v LowerFilters /t REG_MULTI_SZ /d AppleDFR /f`
   （`backup/mi02-LowerFilters.txt` 为原值备份）；
4. 确认复合父设备回到 `oem42.inf`；必要时设备管理器“从磁盘安装”
   `backup\stock-2026-12-24\oem42\appleusbcompositedevice.inf`；
5. 删除 `HKLM\SYSTEM\CurrentControlSet\Enum\USB\VID_05AC&PID_8600\5&1F3E3F24&0&3\Device Parameters\OriginalConfigurationValue`；
6. `certutil -delstore Root 631F16A14D15828D95854B3834D1EBF13D4D0577` 和
   `certutil -delstore TrustedPublisher 631F16A14D15828D95854B3834D1EBF13D4D0577`；
7. 重启；核对 Apple 设备问题数 0、复合父设备 `oem42.inf`、无 `OriginalConfigurationValue`、
   配置 1 的 MI_00/02/03 全部 OK 且 MI_02 驱动为 oem59 AppleDFR。

---

## 8. 2026-12-25 追加：v1.0.1（Fn 切页 + Touch Bar 亮度）

### 8.1 Fn 键临时切页

- 通道：`AppleSPIKeyboard.sys`（硬件 `SPI\VID_05AC&PID_0278&MI_01`）在 Fn 按下/松开时向 `\\.\AppleDFR` 发送 `IOCTL_DFR_KBD_FN_PRESSED (0xb4042404)` / `IOCTL_DFR_KBD_FN_RELEASED (0xb4042408)`；
- 自研显示驱动 `DFRDisplayUmdf` 已内置 Fn 状态队列，用户态通过 `IOCTL_DFR_QUERY_FN_KEY (0x80866010)` 读取 1 字节状态（`01` 按下 / `00` 松开），**无需改驱动**；
- `TouchBarStudio/FnKeyMonitor.cs`：后台线程打开 `\\.\AppleDFR`，循环下发查询 IOCTL，失败时 500–1500ms 自动重连（覆盖睡眠/唤醒/设备重启）；
- `MainForm.cs`：
  - 启动时 `EnsureFnPage()` 查找或自动创建 `Fn` 页（12 个 `Hotkey` 项 F1–F12，`Hotkey=f1..f12`，`Width=170`），并 `Save()` 到 `%APPDATA%\TouchBarStudio\config.json`；
  - `ApplyFnState(true)` 记录当前页并 `SelectPage(_fnPage)`；`ApplyFnState(false)` 仍在 Fn 页时恢复原页；
  - Fn 按住期间跳过 `AutoSwitchPage()`，避免自动上下文切页打断；关闭窗口时 `_fnMonitor.Dispose()`。
- 实测：模拟 Fn IOCTL 下拉 12 项、松开恢复 10 项；用户物理 Fn 键实测切页与恢复均正常，F1–F12 点击有效。

### 8.2 Touch Bar 自身亮度（软件调光）

- 根因：T1 DFR USB 协议/现有驱动未实现独立的 OLED 亮度/背光命令；但 Touch Bar 的显示内容完全由主机逐帧发送，可以在应用层压暗；
- `Config.cs`：`ItemType.TouchBarBrightness` 枚举 + `AppConfig.TouchBarBrightness`（默认 100）；默认 `System` 预设页加入 300px 滑块；
- `Renderer.cs`：`Render()` 在绘制完所有 tile 后按 `TouchBarBrightness` 用黑色半透明覆盖层压暗整帧（0% 全黑、100% 原始）；`DrawTile` 用滑块控件绘制该条目；
- `MainForm.cs`：滑块拖动（`IsDraggable` / `ApplyDrag`）实时更新 `SystemState.TouchBarBrightness` 与 `_cfg.TouchBarBrightness`，松开保存；右键菜单新增「Touch Bar 亮度滑块」；
- `Loc.cs`：补充简体中文/俄语/吉尔吉斯语字符串；
- 本机配置额外在 `More` 页加入 `Page:System` 入口，Touch Bar 上路径为 `Main → More → System`；
- 实测：用户拖动「Touch Bar 亮度」滑块正常变暗/变亮，设置可保存。

### 8.3 v1.0.2：常驻 Esc

- 需求：用户要求 Touch Bar 的 Esc 常驻；`Esc` 不应只属于 Fn 页或某个页面；
- 实现：`Renderer.Layout` 维护一个静态 `EscItem`（`Hotkey=esc`, `Label="Esc"`, `Width=110`），每次布局都在 `Margin` 处先添加它，不写入 `config.json`；
- 为 Esc 预留 `EscWidth + Gap` 后，对页面左右对齐项计算可用宽度；当总宽度超过剩余空间时等比缩放每个 tile 宽度（下限 20px），Main/Fn 等满宽页面自动紧缩；
- 触摸命中直接使用含 Esc 的 `_tiles`，点击会走 `Activate` 的 `Hotkey` 分支发送 Esc；编辑器列表仍只显示页面自身项目；
- `Fn` 页只保留 F1–F12（170px 基准宽度，布局自动缩放）；`EnsureFnPage` 会移除旧版自动加入的页内 Esc 并恢复宽度。

### 8.4 已知边界 / 后续

- 屏幕亮度 `ItemType.Brightness` 仍走 Windows WMI（`root\wmi` 的 `WmiMonitorBrightnessMethods`）；本机读取 `CurrentBrightness=0`，Boot Camp 下是否真正生效需实测，若不生效需要改用 Boot Camp/Apple 亮度接口或改发亮度键；
- Fn 切页依赖原厂 `AppleSPIKeyboard.sys`；若替换/禁用该驱动则 Fn 事件停止；
- 按住 Fn 进睡眠再唤醒、Fn+F1 是否同时触发物理 F1 双输入等边界仍建议回归验证。

### 8.5 v1.0.3 应用稳定性更新

- 配置改用同目录临时文件和原子替换，保留上一版 config.json.bak。损坏的 JSON 和含空页面、空列表、空条目的配置会另存为 config.json.invalid-*，优先恢复备份。无法读取时避免覆盖原件。
- 切页前提交 Touch Bar 亮度并清除拖动状态。按下 Fn 时重新查找同名页面，支持改名及删除后重建。
- Fn 查询断开、挂起或恢复时释放临时页。唤醒后清除画面缓存并立即重绘，随后三个计时周期重试。
- 应用版本改为 1.0.3，驱动保持 2.7.0.0。原有 40 项离线测试及新增 12 项应用检查通过，真实 S3 边界场景仍待验证。

回归步骤：在无时钟的静态页睡眠并恢复，不触摸时应自动重绘。再按住 Fn 睡眠，在睡眠期间松开，恢复后应显示原页面，再次按下和松开 Fn 应能正常切换。

### 8.6 v1.0.4 扩展键修复

修复独立 Delete、Insert、Home、End、Page Up、Page Down、方向键、Print Screen 和 Win 修饰键的扩展键标志。按下和松开均发送对应扫描码，避免在 Blender 等程序中把 Del 当成小键盘句点。已有 `del` 和 `delete` 配置无需修改。

本机 MapVirtualKeyW(0x2E, 4) 返回 0x53。独立 Delete 使用 E0 53，按下标志 1、松开标志 3。19 项新增测试验证发送参数，实机已确认 Blender 正确识别 Main 页的 Del。
