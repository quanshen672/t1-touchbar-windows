# MacBookPro14,3（T1）Touch Bar Windows 自研路线：阶段 0 调研

## 结论

值得继续。此前直接安装 DFRDisplayKm / awalol UMDF 失败，不代表 T1 硬件没有可用的显示通道。
公开的 Linux T1Bridge 源码已经给出 T1 专用接口与协议；之前的分支把 T2 的 MI_01 当成所有
Apple DFR 的显示接口，这是匹配错对象。Windows 自己已经能把 T1 切到显示配置并枚举出该接口，
只是没有驱动绑定它。

本阶段只做了源码阅读、本机只读 HID 查询和文档分析，没有改动任何驱动或 USB 配置。

## 来自公开源码的证据

来源：`standardagents/t1bridge`，`kernel/t1-cfgsel/t1_cfgsel.c`、`kernel/appletbdrm-t1/`、
`crates/t1-touchbar-hw/`。内核目录为 GPL-2.0；上层 Rust 的仓库许可见其 LICENSES。

### 1. T1 的显示接口不是 MI_01

`t1_cfgsel.c` 对 `Apple VID 05AC / PID 8600` 的显示配置要求：

- 配置有 8 个接口描述；
- 显示接口号 **3**，接口类 VIDEO/AUDIO_VIDEO，有 Bulk IN `0x85`、Bulk OUT `0x02`；
- 接口 4 是 CDC-NCM 控制，接口 5 是 NCM 数据，Bulk IN `0x86`、OUT `0x04`；
- 接口 7 是 Apple SEP（vendor-specific subclass `0xf9`, protocol `0x11`），
  Bulk IN `0x88`、OUT `0x05`。

Windows INF 的 `USB\VID_05AC&PID_8600&MI_NN` 中的 NN 是 USB 接口号。因此 T1 显示候选是
`MI_03`，不是 DFRDisplayKm 写的 `MI_01`。T1Bridge 的 Linux 驱动匹配 `PID 8600` 的
AV 类接口，并在 probe 时动态取该接口的 Bulk IN/OUT。

### 2. T1 和 T2 的 bulk 显示协议有差别

`appletbdrm_protocol.h` 与 `appletbdrm.c` 表明两者共享基本消息格式：

- 小端请求头：`u16 2`、`u16 0x1512`（简单请求）或 `u16 0x12`（帧请求）、长度等；
- 查询 `GINF`，校验像素格式/尺寸；发 `REDY`；清屏 `CLRD`；帧更新后等 `UDCL`；
- 帧为 RGB/BGR888，按 T1 固件坐标轴交换/翻转。

T1 专用处理在原版 DFR 中没有：

- probe 后先对 Bulk OUT/IN 两个端点 **clear halt**；
- 读响应最多尝试 **8 次**（T2 默认的严格路径不同）；
- T1 的 `UDCL` 回复**不与当前帧的 timestamp 做等值检查**（源码注释明确）；
- 休眠前有 T1 专用 park：发两次 `CLRD`，通过接口 6 的 HID SET_REPORT 控制传输
  （`bmRequestType=0x21`, `bRequest=0x09`, `wValue=0x0303`, `wIndex=6`,
  起始字节 `03 01 f4 01`，共 15 字节）后再次 `CLRD`；恢复路径在 `appletbdrm_resume.h`。

这些差异说明不能直接把 T2 的 DFRDisplayKm.sys 换一个 INF ID 就当作 T1 驱动，必须做协议适配。

### 3. T1 触摸的识别方式

`t1-touchbar-hw/c/t1_touchbar_digitizer.c` 通过 Linux hidraw 找：

- BUS_USB；
- VID `05ac`、PID `8600`；
- HID 报告描述符长度 **782 字节**。

`src/digitizer.rs` 的解析是 52 字节 payload，前 40 字节为 10 个 4 字节 contact slot，
每槽低 4 位 id、bit4 tip、bit5 in-range，后面还有 vendor tail 被忽略。
T1Bridge 的触摸报告与 Windows 上的可达性仍需在配置 2 下实测。

## 本机已有观察（2026-12-24）

### 默认配置（原厂 Apple 驱动正常）

`pnputil` / PnP 显示父设备 `USB\VID_05AC&PID_8600` 下只有：

- `MI_00`：FaceTime HD Camera（usbvideo）；
- `MI_02`：Apple Touch Bar（AppleDFR / HidUsb）；
- `MI_03`：HID 集合（input/hidserv）。

只读 HID 探针 `tools/t1_hid_probe.py` 的实测结果（`docs/probe-hid-stock.json`）：

| Usage Page | Usage | 输入字节 | 输出字节 | 特征字节 | 描述符 |
|---|---:|---:|---:|---:|---|
| 0x0001 | 0x0006 | 9 | 2 | 0 | 28 字节 |
| 0x000c | 0x0001 | 2 | 0 | 0 | 查询被 HID 栈拒绝（error 1） |
| 0xff12 | 0x0001 | 10 | 0 | 116 | 查询 error 1 |

默认配置没有 782 字节的触摸集合；访问报告描述符全程只用 CreateFile + HidD/HidP 查询，
没有写 report。部分系统键盘/厂商集合拒绝描述符读取，是正常的访问控制结果。

### 之前短暂的配置 2 实测

安装临时 USB 复合配置包并重启后，Windows 父设备枚举为 oem107，接口实际出现：

- MI_00 FaceTime Camera：仍 Started；
- MI_02 Apple Touch Bar：原 AppleDFR 报 Code 10 `0xC00000B9`；
- **MI_03 iBridge：未知设备 Code 28，没有驱动**；
- MI_04 usbncm Code 10；MI_05 NCM Data Code 28；MI_06 HID Started；MI_07 SEP Code 28。

当时的实验目标是寻找 MI_01，因此结论是失败并回滚。结合 T1Bridge 源码重新解释：
- Windows 的 `OriginalConfigurationValue=1` 确实切到了含 8 个接口预期的配置；
- Windows 不把 UVC 的 streaming alternate setting 单独枚举成 PnP 设备，因此只看见 7 个节点；
- MI_03 就是 T1Bridge 所说的 AV 类显示接口；它当时只是没有匹配驱动。
- 这些接口里 MI_04/05（NCM）、MI_07（SEP）与 T1Bridge 的清单一致，也可作为配置选对的旁证。

配置 2 会让原厂 Touch Bar HID 不可用，这是它把同一复合设备切到不同 USB 配置的副作用；
仅适合开发时隔离测试，不能直接当日常状态。

## 建议的 Windows 实现

### 上层

保留 Asylbek2006m/DFRDisplayKm 的 MIT 上层：
- `TouchBarStudio` 渲染器、配置、按钮动作可以继续用；
- 新驱动保留原设备接口 GUID `{2003cacd-9e7c-477c-ab06-a5a8bbb1a63e}` 与旧 IOCTL ABI，
  这样 UI 改动最小；
- 上层不直接碰 USB bulk/HID，只通过受控的驱动接口提交帧与读取触摸，避免权限过大的用户态进程。

### 下层（待开发/待实机）

方案 A（优先）：以 awalol 的 UMDF 2.15 代码为起点，而不是把 Asylbek 的 KMDF 测试签名驱动
当最终形态。修改/增加 T1 传输后端：

1. 显示 INF 匹配 `USB\VID_05AC&PID_8600&MI_03`（用接口类/兼容 ID 更稳），不要匹配 MI_01；
2. UMDF 队列串行化，NativeUSB 取 Bulk IN/OUT；启动时 clear halt、发 GINF、处理 8 次回复、
   发 REDY、清屏；只对 T1 放宽 UDCL timestamp 匹配；
3. 帧请求 footer、16 字节对齐、坐标变换按照 T1Bridge 协议实现并做纯离线单测；
4. 睡眠/唤醒：先实现显式关闭，再移植 T1 park/resume；不要在未经验证时做自动写控制报告；
5. 触摸：配置 2 下枚举 782 字节 HID 集合，用户态 HID reader 按 52 字节报告解析，
   驱动只接受有界 contact 字段；若 Windows HID 不暴露该集合，再做 T1 HID filter/UMDF 方案。

方案 B：继续 Asylbek 的 KMDF 驱动，只把它改造成 T1 后端。开发快但需要 Test Signing、关闭
Secure Boot；且该分支 README 自己声明未实机验证，不建议作为日常安装形态。

### 必须先做的下一步

1. **不要先装驱动或动系统配置。** 先把 T1Bridge 的 T1 显示/触摸流程与现有 DFRDisplayKm
   的差异整理成可测试消息序列。
2. 准备 Windows SDK/WDK（目前只有 VS/MSVC，`Windows Kits\10\Include/Lib/bin` 缺失），
   编译只针对 T1 的离线协议测试（GINF 尺寸校验、帧对齐、UDCL 8 次重试、时间戳放宽）。
3. 在可回滚的维护窗口测试：先保留已导出的 Apple `oem42` 复合父驱动备份（已存于 `backup/stock-2026-12-24/oem42/`，另含 Enum/类驱动注册表快照与设备状态快照），再切换配置 2，
   只绑定 MI_03 的未签名测试驱动；每次测试结束恢复 `OriginalConfigurationValue` 并重启。
   在此之前不承诺不会影响 Touch Bar/相机；所有写入型 HID 报告（park/resume）默认关闭。
4. 显示成功后，再单独测试 782 字节 HID 触摸、Fn、亮度、休眠唤醒、冷启动。

## 边界与授权

- T1Bridge 是 Linux 实现，不代表 Windows 可直接复用其内核代码；协议事实可以用于独立实现，
  直接复制 GPL 内核代码则需遵守 GPL-2.0。上层 Asylbek 代码为 MIT，保留版权即可。
- 当前只完成调研、只读 HID 探针、离线协议/状态机/触摸解析回归，以及一份**已编译并用开发证书签名、未安装**的 UMDF T1 驱动原型（`prototype/t1-umdf/`）；没有安装驱动、没有验证显示或触摸。
- 之前所有实验的系统状态已经恢复：Apple Touch Bar、摄像头、TouchPad Precision、GPU 均正常，
  问题设备为 0。不要将这些研究步骤当作已安装功能。

## 阶段 1：独立协议模块与离线回归（已完成）

新增 `prototype/t1-protocol/`：

- `T1Protocol.h/.c`：不依赖 WDF/SDK 的无状态报文工具，不会打开或写入设备；
- `build.bat`：用本机 VS 2022 的 MSVC 编译为 `build/T1Protocol.dll`；
  该测试 DLL 不导入 CRT/Windows SDK 库，因此仍可在缺少 SDK/WDK 的研究机上运行；
- `test_t1_protocol.py`：ctypes 调用编译后的 DLL，离线验证全部结果。

已实现并通过 9 项 unittest：

1. 帧长度按 16 字节对齐、像素大小边界与溢出拒绝；
2. GINF/REDY/CLRD 32 字节通用请求编码；
3. GINF 两种宽高方向（宽图、竖置设备坐标）的提取，以及错误尺寸/格式拒绝；
4. T1 允许的 GINF 回复不依赖 T2 的固定响应头/Rev；
5. UDCL 仅要求 40 字节且 key 为 UDCL，接受旧时间戳（T1Bridge T1 语义）；
6. 对不匹配的合法消息返回“再读”，不把旧 UDCL 当 GINF；
7. 有界 8 次读取的模拟：两个旧消息后收到正确 GINF；
8. 帧请求头部、像素区、80 字节 footer、64 位 frame ID 的逐字段布局；
9. 空指针/短容量/错误像素数等调用不会修改输出缓冲区。

运行方式：

```powershell
cmd /c prototype\t1-protocol\build.bat
python prototype\t1-protocol\test_t1_protocol.py
```

验证范围必须保持诚实：测试使用的是公开布局和合成响应（其中 GINF 基础样本源自 awalol
MIT 测试里的 T2 捕获，T1 只验证其布局与放宽后的 T1 规则）；没有向真实 T1 发过这些报文，
未验证 T1 GINF 的具体宽高/方向、面板是否点亮、UDCL 是否抖动或固件异常。

## 阶段 2：显示状态机与传输回调（离线，已完成）

新增 `prototype/t1-protocol/T1Display.h/.c`：不依赖 WDF/Windows SDK 的显示状态机，
USB 传输通过三个同步回调注入。后续 UMDF 驱动只需实现以下回调，不需要改状态机逻辑
（接口号与端点来自 `t1bridge` 的 `t1_cfgsel.c`：显示接口 3，Bulk IN `0x85`，Bulk OUT `0x02`）：

| 回调 | 职责（供后续 UMDF 接入） |
|---|---|
| `reset_endpoints(context)` | 初始化第一步，对 Bulk OUT `0x02` 与 Bulk IN `0x85` 执行 clear halt；失败返回非 0。可为空（测试可省略）。 |
| `write(context, buffer, length)` | 向 Bulk OUT `0x02` 同步写完整请求，超时 1000 ms；须校验实际写入长度等于 `length`，短写返回非 0。 |
| `read(context, buffer, capacity, timeout_ms, actual)` | 从 Bulk IN `0x85` 同步读，`capacity` 总是 65 字节、`timeout_ms` 为 1000；成功返回 0 并写 `*actual`，短读是合法结果。 |

状态机行为（与 `t1bridge` 的 `appletbdrm_protocol.h` / `appletbdrm_resume.h` 对齐）：

1. `T1DisplayInitialize`：reset_endpoints → 写 32 字节 GINF → 至多 8 次成功读取中等待 65 字节 GINF → 校验 bpp=24、`ABGR` 像素格式、`width/height`、`bytes_per_row == width*3` 与帧尺寸上限 → 写 REDY → 写 CLRD。
2. `T1DisplaySendFrame`：校验矩形在 GINF 报告的设备坐标系内（`x + w <= width`、`y + h <= height`）→ 构造 60 字节帧头 + 像素 + 80 字节 footer（16 字节对齐，footer 标签与 frame ID 完整写入）→ 一次 Bulk 写 → 至多 8 次成功读取中等待 40 字节 UDCL（不比较时间戳，T1 固件可能返回旧时间戳）。
3. 接收缓冲固定 65 字节：即使 UDCL 阶段收到 65 字节旧报文（例如迟到的 GINF），也按“消息键/长度不匹配就再读”处理，不会被短缓冲截断或直接报 I/O 错。
4. 任一次 `read`/`write`/`reset_endpoints` 回调返回非 0 立即失败，不重试；8 次都没有匹配报文才返回 `T1_ERR_BAD_RESPONSE`；校验失败（如 GINF 内容非法）直接返回 `T1_ERR_BAD_RESPONSE`，不继续写 REDY/CLRD（与 T1Bridge 读层按 key+长度 接受、随后 get_information 校验失败即 probe 失败一致）。

测试（`test_t1_display.py`，阶段 2 结束时 13 项，阶段 3 另加 park 用例后为 14 项）：

- 纯内存模拟传输 `FakeTransport` 覆盖初始化顺序、旧报文重试、第 9 条才到即失败、非法 GINF、超长读取/读错误/写错误/reset 错误、缺回调、重初始化失败清状态、帧字段与自动 frame ID、UDCL 8 次有界重试、帧矩形越界、拒绝调用不消耗 frame ID、clear/shutdown；
- `SimulatedT1Device` 校验每条主机写入的帧布局/footer 并返回旧时间戳 UDCL，跑通 “GINF → REDY → CLRD → 两帧 → CLRD → shutdown” 整段会话。

本轮接手时上一轮因额度耗尽停在“已写完 `test_t1_display.py`、尚未运行”的位置；实际运行时
10 项中有 2 项失败，均定位为测试用例自身问题（不是 C 代码缺陷），已修复：

- 原 `test_initialization_sequence_and_reply_retry` 把 65 字节、GINF 键但 bpp=0 的非法报文当作可跳过的旧报文；按 T1Bridge 语义这与 `test_invalid_ginf_...` 冲突。现改用 40 字节、GINF 键的错误长度报文作为旧报文。
- 原 `test_oversized_read_and_io_error_fail_boundedly` 里 `init()` 无参会把 `replies` 重置为 `[ginf()]`，导致读/写/reset 错误分支实际没有被触发；现拆成独立 transport 逐项断言。

同时做了两处实现加固（均有回归覆盖）：`T1ReadExpected` 统一使用 65 字节接收缓冲；`T1DisplaySendFrame` 增加 GINF 几何边界检查，并把 `next_frame_id` 的递增移到组帧成功之后。由于 DLL 以 `/NODEFAULTLIB` 链接，`T1Protocol.c` 补了一个 `memcpy` 桩（`/O2` 下编译器会为缓冲拷贝生成 `memcpy` 调用）。

阶段 2 完成时离线回归总数：9（报文）+ 13（状态机）= 22 项，结果见 `docs/phase2-test-results.txt`。运行方式：

```powershell
cmd /c prototype\t1-protocol\build.bat
python prototype\t1-protocol\test_t1_protocol.py
python prototype\t1-protocol\test_t1_display.py
```

诚实边界：以上全部使用合成报文与内存模拟传输；没有向真实 T1 发送过任何报文，没有绑定 UMDF 驱动（阶段 2 当时本机尚无 SDK/WDK，UMDF 驱动原型到阶段 4 才编译出来），没有验证面板点亮、GINF 实际尺寸/方向、帧格式兼容性、UDCL 抖动或 clear halt 真实行为。T1 的 park/resume 电源流程与 782 字节 HID 触摸集合的实机访问见下节。

## 阶段 3：触摸解析与休眠 park 报文（离线补充，已完成）

等 WDK 期间先把不依赖 Windows 驱动编译器的部分补完。

### 新增模块

- `prototype/t1-protocol/T1Touch.h/.c`：T1 触摸条 782 字节 HID 集合对应的 52 字节输入报告解析（规则取自 `t1bridge/crates/t1-touchbar-hw/src/digitizer.rs` 与 `c/t1_touchbar_digitizer.c`）：
  - 52 字节 payload = 10 个 4 字节 contact slot + 12 字节 vendor tail（tail 忽略）；`T1ParseTouchInput` 同时接受带 1 字节 report ID 的 53 字节缓冲（去掉首字节后按 52 字节解析，对应 Linux hidraw 的归一化）；
  - 每槽：flags bit0-3=id，bit4=tip，bit5=in-range，bit6-7 必须为 0；x 为小端 u16 且 ≤32767，y 为 u8 且 ≤127；只输出 `tip || in_range` 的槽；活动 id 重复则拒绝；非活动槽的 flags/x/y 同样校验但不输出；任何失败都把输出报告清零；
  - `T1ScaleTouchContact`：按 `x*(width-1)/32767`、`y*(height-1)/127` 缩放（与 T1Bridge 测试一致：2170×60 时 raw 32767/127 → 2169/59；101×51、raw 16384/64 → 50.001526/25.196850）。
  - 注意：以上来自 Linux 源码，Windows 上 782 字节 HID 集合是否枚举、报告是 52 还是 53 字节均尚未实测。
- `T1BuildParkReport()`（在 `T1Display.h/.c`）：生成 T1 休眠 park 的 15 字节 HID SET_REPORT 报告 `{03 01 f4 01, 0×11}`；控制传输字段常量 `T1_PARK_REQUEST_TYPE=0x21`、`T1_PARK_REQUEST=0x09`、`T1_PARK_VALUE=0x0303`、`T1_PARK_INTERFACE=6`。T1Bridge 的序列是 CLRD×2 → 该控制传输 → CLRD；唤醒 rearm 是 clear halt 两条 Bulk 管道 → 正常 GINF/REDY/CLRD 初始化 → 再补一次 CLRD。**只实现了报文构造函数，没有 park/resume I/O，也没有接入电源状态机。**

### 测试

- `test_t1_touch.py`（14 项）：结构体布局、活动/非活动槽、vendor tail 忽略、恰好 52 字节、52/53 字节输入、保留位、x/y 越界、重复活动 id、10 个活动 contact、失败清零与参数检查、两端点缩放、轴向无关缩放、非法尺寸/contact 拒绝。
- `test_t1_display.py` 增至 14 项：新增 `T1BuildParkReport` 的精确字节、大缓冲只写前 15 字节、容量不足/空指针拒绝。
- `T1Touch.c` 因用到 double，在无 CRT 的 `/NODEFAULTLIB` DLL 里补了 `_fltused` 哨兵；否则链接报 `LNK2001 _fltused`。`build.bat` 已把 `T1Touch.c` 编入 `T1Protocol.dll`。

阶段 3 结束时的离线回归：9（报文）+ 14（状态机/park）+ 14（触摸）= 37 项，结果见 `docs/phase3-test-results.txt`。

### 下一步 UMDF 接线（设计；阶段 4 已落地并编译）

（以下是阶段 3 当时的接线约定；当时本机尚无 SDK/WDK，这条设计随后在阶段 4 落地为 `prototype/t1-umdf/` 并已编译通过。）

- 现有 `DFRDisplayKmEvtDevicePrepareHardware` 的端点发现逻辑（Bulk IN/OUT、`WdfUsbTargetPipeSetNoMaximumPacketSizeCheck`）可复用；T1 目标是接口 3（AV 类）的 Bulk OUT `0x02` / Bulk IN `0x85`。需确认 `WdfUsbTargetDeviceSelectConfig` 在 MI_03 接口 PDO 下选中的确实是接口 3，而不是配置中的第一个接口。
- 三个回调对应：`reset_endpoints` → `WdfUsbTargetPipeResetSynchronously` 先 Out 后 In（1000 ms 超时，现有 D0Entry 已有相同写法）；`write` → `WdfUsbTargetPipeWriteSynchronously`，要求实际写入 == 请求长度；`read` → `WdfUsbTargetPipeReadSynchronously`，固定 65 字节缓冲、1000 ms 超时，返回实际字节数（短读合法）。
- `DFRDisplayEvtDeviceD0Entry` 的 T2 `GINF`/`REDY`/`CLRD` 流程可替换为一次 `T1DisplayInitialize`，成功后设置 `Width/Height/FrameBufferPixelFormat` 与 `DeviceReady`；`DFRDisplayTransferFrameBuffer` 直接调用 `T1DisplaySendFrame`。`TouchBarStudio` 发送的帧头已是 2170×60 设备坐标（`Renderer.W=2170, H=60`，像素已按列自底向上重排），与 GINF 的 width/height 语义一致。
- 电源：`D0Exit` 的 T1 park / 唤醒 rearm 只有在实机验证后才能启用；`T1BuildParkReport` 仅先备好报文。
- **INF 注意**：awalol 现有 `DFRDisplayUmdf.inf` 匹配 `PID_8600&MI_01`（T2 写法）。T1 应匹配接口 3；配置 1 下同一个 `MI_03` 是原厂 HID 集合（当前正在工作的环境光/输入集合），不能无条件抢占。该接口在配置 2 下的兼容 ID 为 `USB\COMPAT_VIDAC_05ac&Class_10&SubClass_00&Prot_00`（0x10 = `USB_CLASS_AUDIO_VIDEO`，注意不是 0x0e Video 类），更稳妥是按接口兼容 ID 匹配或在仅切换配置 2 的维护窗口绑定，并保留原厂 `oem42` 备份与 `OriginalConfigurationValue` 回滚步骤。

## 阶段 4：UMDF T1 驱动原型（已编译、开发证书签名，未安装/未实机验证）

工具链：通过 winget 安装了 Windows SDK 10.0.28000.3231 与 WDK 10.1.28000.2526（安装时由 UAC 提权）。该 WDK 的 Visual Studio 平台工具集（`WindowsUserModeDriver10.0`）没有注册进 VS 2022，直接 `msbuild DFRDisplayKm.vcxproj` 会报 `MSB8020`；因此新增 `prototype/t1-umdf/build-t1-umdf.cmd`，用 MSVC `cl`/`link` + WDK 的 `tracewpp`/`rc` 手工构建，再用 `Inf2Cat` 校验。

`prototype/t1-umdf/` 是 awalol UMDF 2.15 驱动项目的一份 T1 改编副本（`DFRDisplayKm-UMDF-master/src/DFRDisplayKm` 整体拷贝后修改），把阶段 2 的 `T1Display` 状态机真正接到 WDF 管道上。详细说明见 `prototype/t1-umdf/README.md`。

- 新增 `T1UmdfTransport.c`：`reset_endpoints` = 对 Bulk OUT 再 Bulk IN 调 `WdfUsbTargetPipeResetSynchronously`（1000 ms 超时）；`write` 复用 `DFRDisplaySendBufferSynchronously`（短写失败）；`read` 复用 `DFRDisplayGetBufferSynchronously`（65 字节缓冲，返回实际字节数）；`T1UmdfInitializeTransport` 调 `T1DisplayInitialize` 并把错误码映射成 `NTSTATUS`。
- `include/Device.h`：`DEVICE_CONTEXT` 内嵌 `T1_DISPLAY_STATE Display`，包含 `T1Display.h`。
- `Device.c`：`DFRDisplayEvtDeviceD0Entry` 去掉 T2 的 GINF/REDY/CLRD 与 100 次 GINF 重试，改为 `T1UmdfInitializeTransport` → 把 `Display.width/height` 写入上下文 → 用黑帧清屏；`FrameBufferPixelFormat` 固定为 `DFR_FRAMEBUFFER_FORMAT`（`ABGR`/`0x52474241`）。
- `DfrDisplay.c`：`DFRDisplayTransferFrameBuffer` 改用 `T1FrameRequestSize` + 一次 `T1DisplaySendFrame`（单次写、至多 8 次读取、接受旧时间戳 UDCL），删除 T2 的重传循环与 `DfrBuildFrameRequest` 调用。
- `DFRDisplayKm.vcxproj/.filters`：加入 `T1UmdfTransport.c`、`../../t1-protocol/T1Protocol.c`、`../../t1-protocol/T1Display.c`，增加 `../../t1-protocol` 头文件目录，并定义 `T1_PROTOCOL_WITH_CRT`（让 `T1Protocol.c` 在链接 CRT 的驱动构建里跳过 `memset`/`memcpy` 桩；测试 DLL 构建不受影响，重建后仍为 37 项通过）。
- `DFRDisplayUmdf.inf`：改为只匹配 `USB\VID_05AC&PID_8600&MI_03`，并在 INF 顶部和 README 写明危险点：**配置 1 下的 MI_03 是当前正常工作的 Apple HID 集合，不能原厂配置下安装此 INF**；只能在可回滚的配置 2 维护窗口绑定。`DFRUsbCcgp.inf`（父设备配置切换包）原样保留。
- 构建结果（`prototype/t1-umdf/build/DFRDisplayUmdf/x64/Release/`）：`DFRDisplayUmdf.dll` 27,136 字节，x64 Release；只导出 `FxDriverEntryUm`；依赖 `WppRecorderUM.dll`、`ntdll.dll` 和两条 api-ms-win-core 系统 DLL；全部 10 个 .c 编译无自有源码警告（只剩 SDK/WDF 头文件自带的宏重定义/对齐告警）。
- `Inf2Cat 10.0.28000.0 /driver:... /os:10_X64 /uselocaltime` 结果 **Errors: None / Warnings: None**，生成 `dfrdisplayumdf.cat`、`dfrusbccgp.cat`。
- `T1_PROTOCOL_WITH_CRT` 现在还让 `T1_PROTO_API` 变为空（`T1Protocol.h`），所以驱动 DLL 不再导出 T1 辅助函数；测试 DLL 构建仍导出它们，重建后 9+14+14=37 项测试继续全过。
- 构建日志在 `prototype/t1-umdf/build.log`。
- 签名（`prototype/t1-umdf/Sign-T1Driver.ps1`，已执行）：创建/复用自签名代码签名证书 `CN=T1 DFRDisplay UMDF Development`（`CurrentUser\My`，SHA256/RSA-3072，到期 2028-12-24，指纹 `631F16A14D15828D95854B3834D1EBF13D4D0577`）→ 签 DLL → Inf2Cat 重算目录哈希 → 签两个 `.cat` → 导出 `T1DFRDisplay.cer`。本机 `New-SelfSignedCertificate` 默认 provider 报 `NTE_PROV_TYPE_NOT_DEF`，脚本显式指定 `Microsoft Enhanced RSA and AES Cryptographic Provider` 后成功。证书**未**加入 `Root`/`TrustedPublisher`，因此 `signtool verify /pa` 报“根证书不受信任”属预期；脚本只做签名，不做任何安装。

诚实边界：驱动 **已编译 + Inf2Cat 通过 + 开发证书签名**，但**未安装、未实机运行**，证书未被系统信任；以下仍需在可回滚的实机维护窗口确认/修正：`WdfUsbTargetDeviceSelectConfig(SINGLE_INTERFACE)` 在 MI_03 接口 PDO 下是否真的选中接口 3；`T1ValidateInformation` 对 `bytes_per_row == width*3` 的要求在真实 T1 GINF 上是否成立；真实 GINF 的宽高/像素格式与 `TouchBarStudio` 2170×60 假设是否一致；`D0Exit` 的 T1 park 与唤醒 rearm 尚未接入；INF 的 `MI_03` 在配置 1 会抢占原厂 HID，绝不能在配置 1 下安装。

## 阶段 5：实机 USB 配置实验（2026-12-24，已更正 Class_10 误读）

通过 `DFRUsbCcgp.inf` 的 `OriginalConfigurationValue`（0 基配置索引：0=配置 1，1=配置 2，2=配置 3）做可回滚实机实验：

- **配置 1（原厂）**：4 个接口（UVC 0+1、HID 键盘、HID 鼠标）；
- **配置 2**：8 个接口（Windows 合并 MI_00 后为 7 个 PnP 节点）。MI_03 兼容 ID 为
  `USB\COMPAT_VIDAC_05ac&Class_10&SubClass_00&Prot_00` —— `Class_10` 是十六进制 **0x10 =
  `USB_CLASS_AUDIO_VIDEO`**（Windows SDK `usbspec.h`：`USB_DEVICE_CLASS_AUDIO_VIDEO 0x10`；
  CDC-Data 是 `0x0a`，同表 MI_05 为 `Class_0a`），与 T1Bridge `t1_cfgsel.c` 要求的接口 3
  （AV 类、Bulk IN 0x85 / OUT 0x02）**完全吻合**；接口 4/5 NCM、接口 7 SEP、接口 2/6 HID 也逐项一致；
- **配置 3**：5 个接口，无 AV 类接口，已排除。

结论：**配置 2 就是 T1 显示配置，`DFRDisplayUmdf.inf` 匹配 `PID_8600&MI_03` 正确。**
唯一尚未实机确认的边界是配置 2 下 MI_03 内部端点描述符（预期 Bulk 0x85/0x02），需在配置 2
生效后读取（非当前配置 hub IOCTL 报 WinError 31）。详见 `docs/CONFIG2_FINDINGS.md`。

## 阶段 6：驱动完善与实机睡眠验证（2026-12-24 深夜）

- 驱动加入 `T1DisplayPark()`（clear ×2 → HID SET_REPORT 控制传输 0x21/0x09/0x0303/index 6 15 字节 → clear）
  与 D0Entry rearm（初始化后额外一次 CLRD），对应 Linux `appletbdrm_t1_park`/`appletbdrm_t1_rearm`；
- 关键边界：仅在 D0Exit `TargetState == WdfPowerDeviceD3`（系统 S3 睡眠）时 park；
  `WdfPowerDeviceD3Final`（设备重启/禁用/关机）跳过 park，否则 USB 端口未挂起时 T1 停住、
  唤醒 rearm 的 GINF 会读不到（8 次有界读取全被旧 16/40 字节应答占用）；
- 真实 S3 睡眠/唤醒实测通过（park 控制传输 15/15 成功；rearm GINF/REDY/CLRD/额外 CLRD/黑帧全部成功）；
- 最终版本 2.7.0.0（oem116.inf）已安装并去除临时调试；证据与回滚见 `backup/LIVE-TEST-STATE.md`；
- 未完成：触摸输入（配置 2 下 MI_02 原厂 AppleDFR Code 10）、TouchBarStudio 兼容、休眠（本机休眠被禁用）。

## 阶段 7：触摸输入验证（2026-12-24 23:11）

- 删除 MI_02 根键 `LowerFilters=AppleDFR` 并重启设备后，MI_02 以 inbox HidUsb 启动，暴露 53 字节
  digitizer HID 集合（usage_page 0x000d, usage 0x0005）；
- `tools/t1_touch_probe.py` 实测读取 200 条报告并全部由 `T1ParseTouchInput` 解析成功（单指滑动；
  report_id=0x00、53 字节、raw x 2808→16685、y=63）；日志 `docs/touch-probe-config2.log`；
- 尚未接入系统输入，多指/触控手势未验证；回滚需恢复 MI_02 LowerFilters=AppleDFR。

## 阶段 8：触摸+显示闭环演示（2026-12-24 23:20）

- `tools/t1_touchbar_demo.py` 读取 digitizer 报告并实时在 Touch Bar 上绘制触摸光标；
  实测 1212 条报告 / max_contacts=2 / 1195 帧，用户确认单指跟手、双指双色光标；
  帧缓冲列主序 RGB24 `offset=(x*60+y)*3` 经实测确认；日志 `docs/touchbar-demo.log`。

## 阶段 9：TouchBarStudio 适配（2026-12-24）

- 按上游 DFRDisplayKm-master 的 TouchBarStudio 路线适配 T1：仅改触摸 HID 选择（PID 8302→8600，
  选择 53 字节 digitizer 集合），显示 IOCTL 复用自研 UMDF 驱动；.NET 10 编译通过；
- 实机：默认界面（时钟/滑块/亮度/音量）显示正常、方向正常、Touch: active、点击有反应；
  滑动待复测；详见 `prototype/touchbar-studio-t1/README-T1.md`。

## 阶段 9 最终确认

- TouchBarStudio 适配版在 T1 上点击、滑块拖动均正常，用户反馈“基本都正常”；阶段 9 完成。

## 阶段 10：最终复测

- 底/顶方向确认正常；最终 2.7.0.0 + TouchBarStudio 运行下 S3 睡眠/唤醒恢复正常。
