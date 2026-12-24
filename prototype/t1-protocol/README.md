# t1-protocol

纯 C、无 OS 依赖的 T1 Touch Bar 协议/状态机/触摸解析模块，供 UMDF 驱动、测试 DLL 和离线测试共用。

## 文件

- `T1Protocol.h/.c`：GINF/REDY/CLRD 32 字节请求、帧请求头/footer、UDCL 校验、帧大小计算；
- `T1Display.h/.c`：显示状态机与传输回调（`reset_endpoints` / `write` / `read` / `control`）；
  - `T1DisplayInitialize`：clear halt → GINF → 最多 8 次有界读取（65 字节缓冲）→ REDY → CLRD；
  - `T1DisplaySendFrame`：校验矩形 → 组帧 → 单次 Bulk 写 → 最多 8 次读取等 40 字节 UDCL；
  - `T1DisplayClear` / `T1DisplayPark` / `T1DisplayShutdown`；
- `T1Touch.h/.c`：52/53 字节 HID digitizer 报告解析与坐标缩放；
- `build.bat`：用 MSVC 构建 `build/T1Protocol.dll` 供 Python 测试加载；
- `test_t1_protocol.py`（9 项）、`test_t1_display.py`（17 项，含模拟 T1 设备）、`test_t1_touch.py`（14 项）。

## 构建与测试

```bat
build.bat
python test_t1_protocol.py
python test_t1_display.py
python test_t1_touch.py
```

需要 MSVC `cl.exe`（x64 Native Tools 命令提示符或已配置好环境变量）与 Python 3。

## 说明

- 本模块参考 T1Bridge 的公开协议描述与 MIT 许可的 awalol/DFRDisplayKm-UMDF wire helpers 重新实现，未使用 OS API、不执行 USB I/O；
- 驱动构建时通过 `T1_PROTOCOL_WITH_CRT` 宏跳过 CRT stub，且不导出 DLL 符号。

预期结果：`9 + 17 + 14 = 40` 项通过（历史输出见 `docs/phase1-test-results.txt`、`phase2-test-results.txt`、`phase3-test-results.txt`）。