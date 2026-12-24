# tools

T1 Touch Bar 研究与验证用的 Python 脚本（只读探针、发帧测试、触摸→显示闭环演示）。仅使用 Python 3 标准库与 Windows `ctypes`，无需额外 pip 依赖。`t1_touch_probe.py` / `t1_touchbar_demo.py` 需要先构建 `prototype/t1-protocol/build/T1Protocol.dll`。

| 脚本 | 作用 |
| --- | --- |
| `t1_usb_descriptor_dump.py` | 只读 dump T1 USB 配置/接口描述符 |
| `t1_hid_probe.py` | 只读枚举 HID 集合与报告描述符 |
| `t1_frame_test.py` | 通过 `IOCTL_DFR_UPDATE_FRAMEBUFFER` 发送 2170×60 测试帧（白色 / 三色条 / RGB） |
| `t1_touch_probe.py` | 读取 MI_02 digitizer 输入报告并用 `T1Protocol.dll` 的 `T1ParseTouchInput` 解析 |
| `t1_touchbar_demo.py` | 触摸→显示闭环演示：读取触摸点并实时渲染到 Touch Bar |

注意：

- `t1_frame_test.py` 需要自研 `DFRDisplayUmdf.inf` 显示驱动已安装；
- 这些脚本依赖 Windows 设备路径/IOCTL 与实机状态，不应在没有备份和驱动回滚方案的情况下随意运行；
- 历史运行日志见 `docs/`（其中包含测试机路径已脱敏）。