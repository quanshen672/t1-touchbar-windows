# Third-Party Notices / 上游来源与许可

本项目基于以下开源项目与库。许可证原文见 `third_party/licenses/`。

## 1. 上游项目与移植关系

### 1.1 imbushuo/DFRDisplayKm（原始项目）

- 作者：Bingxing Wang（GitHub: [imbushuo](https://github.com/imbushuo)）
- 仓库：<https://github.com/imbushuo/DFRDisplayKm>
- 许可证：MIT（原文见 `third_party/licenses/Asylbek2006m-DFRDisplayKm-MIT.txt` 中的原始版权行）
- 用途：Touch Bar DFR 显示协议、设备接口 GUID、IOCTL 定义、帧头与帧缓冲布局的来源；本项目的驱动 ABI 与 `TouchBarStudio` 兼容层均沿用该接口。

### 1.2 awalol/DFRDisplayKm-UMDF（UMDF 2 移植）

- 作者：awalol（基于 imbushuo 原始实现）
- 仓库：<https://github.com/awalol/DFRDisplayKm-UMDF>
- 许可证：MIT（`third_party/licenses/awalol-DFRDisplayKm-UMDF-MIT.txt`）
- 用途：**本项目驱动工程的直接移植基础**。`prototype/t1-umdf/DFRDisplayKm/` 中的 UMDF 2.15 驱动框架、WDF USB 传输实现、INF 结构与构建/签名方式来自该仓库；本项目增加了 T1 传输层、`t1-protocol` 集成、D0Entry/D0Exit 电源处理、INF 硬件 ID 修改以及手工 MSVC 构建脚本。

### 1.3 Asylbek2006m/DFRDisplayKm（Aibek Malikov fork，TouchBarStudio 来源）

- 作者：Aibek Malikov（Айбек Маликов），基于 Bingxing Wang 的原始项目
- 仓库：<https://github.com/Asylbek2006m/DFRDisplayKm>
- 许可证：MIT（`third_party/licenses/Asylbek2006m-DFRDisplayKm-MIT.txt`）
- 用途：**TouchBarStudio 与 `DFRDisplayUm.Interop` 的移植来源**。`prototype/touchbar-studio-t1/TouchBarStudio/` 与 `prototype/touchbar-studio-t1/DFRDisplayUm.Interop/` 复制自该 fork；本项目适配了 T1 触摸筛选、简体中文、托盘图标、单实例、自启反馈、语言/主题勾选等修改。

### 1.4 standardagents/t1bridge（协议参考）

- 作者：T1Bridge contributors
- 仓库：<https://github.com/standardagents/t1bridge>
- 许可证：仓库整体 MIT（`third_party/licenses/t1bridge-MIT.txt`）；其中 Linux 内核 `appletbdrm` 等部分为 GPL-2.0-only / GPL-2.0-or-later（`third_party/licenses/t1bridge-kernel-NOTICE.md`）
- 用途：**仅作协议/时序参考**（GINF/REDY/CLRD、UDCL、park 控制传输序列、USB 配置 2 接口布局等公开描述）。本项目的 `prototype/t1-protocol` 按公开协议描述重新实现为独立 C 模块，**未将 T1Bridge 的 Linux 内核 GPL 代码复制到 Windows 驱动中**。

### 1.5 仅作阅读参考

- [imbushuo/DFRContentHost](https://github.com/imbushuo/DFRContentHost)：用于理解 HID digitizer 报告/触点数据布局；本项目未复制其代码。

## 2. 第三方库

| 库 | 版本 | 作者 | 许可证 | 用途 |
| --- | --- | --- | --- | --- |
| **HidSharp** | 2.1.0 | James F. Bellinger | Apache License 2.0 | TouchBarStudio 读取 T1 触摸 HID 设备（`TouchInput.cs`） |
| **System.Management** | 9.0.0 | Microsoft | MIT | TouchBarStudio 查询前台进程等 WMI 信息 |

- Apache-2.0 原文见 `third_party/licenses/Apache-2.0.txt`；HidSharp 源码：<https://github.com/IntergatedCircuits/HidSharp>（原项目页面 <https://www.zer7.com/software/hidsharp>）。
- .NET 10 / Windows SDK / WDK 运行时与开发组件由使用者自行安装，本仓库未重新分发其安装包；构建产物中若包含 .NET 运行时文件，遵循 Microsoft 的 .NET 许可证（MIT）。

## 3. 许可证文本

`third_party/licenses/` 中保存了：

- `Asylbek2006m-DFRDisplayKm-MIT.txt` — 原始 DFRDisplayKm + Aibek Malikov fork 修改的 MIT 许可（含 Bingxing Wang 与 Aibek Malikov 版权声明）
- `awalol-DFRDisplayKm-UMDF-MIT.txt` — awalol UMDF 移植的 MIT 许可（Bingxing Wang 版权）
- `t1bridge-MIT.txt` — T1Bridge 仓库 MIT 许可
- `t1bridge-kernel-NOTICE.md` — T1Bridge 内核部分 GPL 说明
- `Apache-2.0.txt` — HidSharp 使用的 Apache 2.0 许可原文

## 4. 本项目许可

本项目新增的代码与文档采用 MIT License，见根目录 `LICENSE`。上游代码的版权与许可声明继续适用于对应文件；如二者冲突，以上游许可证为准。