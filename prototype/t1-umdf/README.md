# t1-umdf

T1 iBridge（`USB\VID_05AC&PID_8600&MI_03`）Touch Bar 的 UMDF 2.15 显示驱动，基于 [awalol/DFRDisplayKm-UMDF](https://github.com/awalol/DFRDisplayKm-UMDF)（MIT）移植修改。

- 版本：**2.7.0.0**（`DFRDisplayUmdf.inf`）
- 实测环境：MacBookPro14,3 + Windows 11 x64 Build 26200，USB Configuration 2，系统安装为 `oem116.inf`（具体编号以本机为准）

## 相对上游的主要修改

- 新增 `T1UmdfTransport.c/.h`：实现 `T1_TRANSPORT` 回调：
  - `reset_endpoints`：`WdfUsbTargetPipeResetSynchronously`（Bulk OUT → Bulk IN，1000 ms）；
  - `write`：复用同步 Bulk 写（短写失败）；
  - `read`：复用同步 Bulk 读 + 65 字节缓冲，返回实际长度并做容量钳制；
  - `control`：新增 `T1UmdfControl`，用 `WdfUsbTargetDeviceSendControlTransferSynchronously` 发送 park 的 HID SET_REPORT（`bmRequestType=0x21`）。
- `include/Device.h`：`DEVICE_CONTEXT` 内嵌 `T1_DISPLAY_STATE`。
- `Device.c`：
  - `D0Entry`：初始化 T1 传输（clear halt、GINF→REDY→CLRD）、更新宽高、补一次 CLRD、黑帧清屏；
  - `D0Exit`：仅当 `Display.ready && TargetState == WdfPowerDeviceD3`（真 S3）执行 `T1DisplayPark`；`D3Final`（重启/禁用/关机）跳过，避免 T1 停住导致下次 GINF 失败（Code 10）。
- `DfrDisplay.c`：发帧改走 `T1FrameRequestSize` / `T1DisplaySendFrame`（单次写 + 最多 8 次 UDCL 读取，接受陈旧时间戳）。
- `DFRDisplayUmdf.inf`：仅匹配 `USB\VID_05AC&PID_8600&MI_03`；`DFRUsbCcgp.inf` 用于配置 2 切换。
- 新增 `build-t1-umdf.cmd` 与 `Sign-T1Driver.ps1`：手工 MSVC + WDK 构建、自签名证书、Inf2Cat 与签名。

## 构建

需要 Windows SDK 10.0.28000.3231 + WDK 10.1.28000.2526（或修改脚本中的 `KITVER`/路径）和 MSVC：

```bat
build-t1-umdf.cmd
powershell -NoProfile -ExecutionPolicy Bypass -File .\Sign-T1Driver.ps1
```

输出目录：`build/DFRDisplayUmdf/x64/Release/`

- `DFRDisplayUmdf.dll`
- `DFRDisplayUmdf.inf` / `DFRUsbCcgp.inf`
- `dfrdisplayumdf.cat` / `dfrusbccgp.cat`
- `T1DFRDisplay.cer`（开发证书公钥）

## DANGER

**不要在原厂 USB Configuration 1 下安装 `DFRDisplayUmdf.inf`**：配置 1 的 `MI_03` 是正常的 Apple HID 集合，不是显示接口；只有复合父设备已经切到配置 2 并确认 `MI_03` 为显示接口后才能绑定。

安装、证书信任和回滚步骤见仓库根目录的 `SCOPE_AND_CAVEATS.md`、`docs/CONFIG2_FINDINGS.md` 和 `HANDOVER.md`。