# T1 Touch Bar for Windows · 人读版

**v1.0.4 · [已发布版本](https://github.com/quanshen672/t1-touchbar-windows/releases) · [版本记录](./CHANGELOG.md) · [AI 读版](./README_AI.md)**

让 Windows 下的 T1 MacBook Pro 使用 Touch Bar 显示、触摸、常驻 Esc、按住 Fn 切换 F1–F12 和软件调光。

**先确认设备。** 仅在 2017 款 15 英寸 MacBook Pro（MacBookPro14,3、T1 `05AC:8600`）和 Windows 11 x64 Build 26200 上做过实机验证。请勿用于 T2 或 Apple 芯片机型。应用需要 **.NET 10 桌面运行时（x64）**。不支持 Touch ID。

> **首次安装有驱动风险。** 这是非官方项目，使用自签名驱动。先备份原厂驱动和注册表，读完[安装风险与回滚步骤（第 4 节）](./SCOPE_AND_CAVEATS.md)。原厂 USB 配置 1 的 `MI_03` 属于 HID，**禁止在配置 1 下安装显示驱动**。

## 选你的情况

| 我的情况 | 接下来怎么做 |
| --- | --- |
| 已装 v2.7.0.0 驱动，显示和触摸正常 | **只更新应用，无需重装驱动。** 备份 `%APPDATA%\TouchBarStudio\config.json`，右键托盘图标退出。保留旧目录，将压缩包中完整的 `TouchBarStudio` 文件夹放到原运行路径，再启动 `TouchBarStudio.exe`。 |
| 首次安装 | 核对上面的机型和风险，按下方「安装与使用提示」操作。切到 USB 配置 2 并确认 `MI_03` 是显示接口后，才能安装显示驱动。 |
| 想退回旧版 | 仅更新过应用时，退出托盘程序，换回旧目录和配置备份。若改过驱动，按[回滚顺序](./SCOPE_AND_CAVEATS.md)操作，勿直接卸载复合父设备。 |

**日常操作**　按住 Fn 显示功能键，松开返回。默认在 `Main → System` 调 Touch Bar 亮度。关闭窗口会留在托盘，右键图标可彻底退出。

**本版改动**　修复独立 Delete、Insert、Home、End、Page Up、Page Down、方向键、Print Screen 和 Win 修饰键的扩展键标志。按下和松开均发送对应扫描码，避免在 Blender 等程序中把 Del 当成小键盘句点。已有 `del` 和 `delete` 配置无需修改。 驱动仍为 v2.7.0.0。

## 当前状态（2026-12-26）

v1.0.4 已通过 31 项应用和 40 项协议相关检查。快捷键测试截获发送参数，实机已确认 Blender 能将 Main 页的 Del 正确识别为 Delete。变更详见 [CHANGELOG.md](./CHANGELOG.md)。在 Windows 上运行 `python tools/test_studio.py` 可在临时副本中执行应用离线回归检查。静态页面唤醒和按住 Fn 睡眠仍待实机复测。

已在 MacBookPro14,3 + Windows 11 专业工作站版（Build 26200）实机验证：

| 模块 | 状态 | 说明 |
| --- | --- | --- |
| Touch Bar 显示 | ✅ 已实机验证 | 自研 UMDF 2.15 驱动 `DFRDisplayUmdf.dll` v2.7.0.0，绑定 `USB\VID_05AC&PID_8600&MI_03`；2170×60 RGB24、列主序底行向上；全白与红/绿/蓝三色条目视确认 |
| 触摸输入 | ✅ 已实机验证 | 配置 2 下 `MI_02` 交给系统 inbox `HidUsb`，暴露 53 字节 HID digitizer；单指/双指触摸、点击、拖动均验证 |
| S3 睡眠/唤醒 | ✅ 已实机验证 | 睡前 `D0Exit` 发 park（CLRD×2 + HID SET_REPORT + CLRD），唤醒 `D0Entry` rearm（clear halt + GINF/REDY/CLRD + 黑帧清屏）；设备重启/禁用（`D3Final`）跳过 park |
| TouchBarStudio | ✅ 已实机验证 | 已适配 T1（PID 0x8600 + 53 字节 digitizer 过滤）、简体中文界面、托盘图标、单实例重开、开机自启与设置勾选反馈 |
| Fn 键临时切页 | ✅ 已实机验证 | Apple 原厂 `AppleSPIKeyboard.sys` 把 Fn 按下/松开事件发给 `\\.\AppleDFR`；`FnKeyMonitor` 用 `IOCTL_DFR_QUERY_FN_KEY` 监听，按住 Fn 临时切到 `Fn` 页（F1–F12），松开恢复原页面 |
| 常驻 Esc 键 | ✅ 已实现 | `Renderer.Layout` 在**每个页面最左侧**固定渲染一个 110px 的 `Esc` 键（`Hotkey=esc`，不写入页面配置）；页面内容宽度按可用空间自动等比缩放，翻页/切上下文时 Esc 始终存在 |
| Touch Bar 自身亮度 | ✅ 已实机验证 | `System` 页新增「Touch Bar 亮度」滑块（0–100%），在渲染帧时做软件调光并保存到 `config.json` 的 `TouchBarBrightness`，不修改驱动/硬件协议 |
| 协议/状态机离线测试 | ✅ 通过 | `9 + 17 + 14 = 40` 项全过（见 `docs/phase*-test-results.txt`） |

## 适用范围

**适用：**

- **MacBookPro14,3**（2017 15-inch MacBook Pro with Touch Bar，Apple T1 iBridge，USB `05ac:8600`）；
- Windows 10/11 **x64**；本次实测为 Windows 11 专业工作站版 Build 26200；
- USB **Configuration 2**（复合父设备 `OriginalConfigurationValue = 1`，使用 `DFRUsbCcgp.inf` 切换后）；
- 只需要 **Touch Bar 显示 + 触摸 + 桌面 TouchBarStudio** 的场景。

**不适用 / 未验证：**

- 其他 T1 机型（MacBookPro13,2 / 13,3 / 14,2）理论同平台但**未实机验证**；T2 机型、Apple Silicon Mac、macOS / Boot Camp 原厂配置**不适用**；
- Touch ID / Apple USB SEP、NCM 虚拟网卡、AAP Server / SerialPort 等 T1 其他功能**不提供**；
- 休眠（S4）、自定义 TouchBarStudio 复杂动作未完整验证；
- 不适合作为生产/无人值守环境驱动；Windows 更新、Apple 固件或电源策略变化都可能导致失效。

详见 [SCOPE_AND_CAVEATS.md](./SCOPE_AND_CAVEATS.md)。

## 注意事项（必读）

1. **驱动是自签名开发证书**：`T1 DFRDisplay UMDF Development`，不是 WHQL/公开受信签名。需要把构建产生的 `T1DFRDisplay.cer` 导入本机 `LocalMachine\Root` 与 `LocalMachine\TrustedPublisher`，或为测试环境开启测试签名；不要分发私钥。
2. **切勿在原厂配置 1 下安装 `DFRDisplayUmdf.inf`**：配置 1 的 `MI_03` 是正常工作的 HID 集合，误绑会抢占原厂 HID。必须先将复合父设备切到配置 2 并确认 `MI_03` 为 AV/显示接口后再安装。
3. **`MI_02` 需要移除 `AppleDFR` LowerFilters**：原厂 `oem59.inf` 会导致配置 2 下 `MI_02` Code 10；删除前先备份根键 `LowerFilters` 原值。
4. **不要卸载/删除复合父设备和正常的 `MI_02/MI_03`**；换配置或回滚时按顺序删除驱动、恢复 `LowerFilters`、删除 `OriginalConfigurationValue` 再重启（完整步骤见 `docs/CONFIG2_FINDINGS.md` 和 `HANDOVER.md`）。
5. **目录完整性级别**：若项目目录是从压缩包/受控环境恢复，可能带 `Low Mandatory Level` 标签，导致 exe 以 Low 完整性运行，托盘图标注册失败、配置/日志写不进去。执行：
   ```powershell
   icacls "<项目目录>" /setintegritylevel "(OI)(CI)Medium" /T /Q
   ```
6. **设备管理器里的 NCM Data / Apple USB SEP Interface / 带感叹号的网络设备**是 T1 其他接口，和 Touch Bar 无关，可忽略；`AAP Server` / `SerialPort` 是蓝牙配件服务，状态正常。
7. 本仓库**不包含**个人机器备份、私钥、原厂驱动包或完整上游仓库；相关状态/回滚说明在 `docs/` 与 `HANDOVER.md` 中。

## 参考了什么 / 移植了什么

本项目是站在以下开源工作上完成的，**不是从零实现**。许可证原文保存在 `third_party/licenses/`，更完整的说明见 [THIRD_PARTY_NOTICES.md](./THIRD_PARTY_NOTICES.md)。

| 上游项目 | 作者 | 链接 | 许可证 | 与本项目的关系 / 用到的内容 |
| --- | --- | --- | --- | --- |
| **DFRDisplayKm**（原始 Touch Bar 驱动） | Bingxing Wang / imbushuo | <https://github.com/imbushuo/DFRDisplayKm> | MIT | Touch Bar DFR 协议、设备接口 GUID `{2003cacd-9e7c-477c-ab06-a5a8bbb1a63e}`、`IOCTL_DFR_*`、16 字节帧头与 RGB24 布局的源头；本项目的显示 ABI 与其保持兼容 |
| **DFRDisplayKm-UMDF** | awalol（基于 imbushuo 原始实现） | <https://github.com/awalol/DFRDisplayKm-UMDF> | MIT | **移植基础**：`prototype/t1-umdf/DFRDisplayKm/` 是它的 UMDF 2.15 驱动工程的 T1 适配副本；复用 WDF USB 传输与驱动框架、INF 结构、构建/签名思路，新增 T1 传输层、协议状态机集成与电源 park/rearm |
| **DFRDisplayKm**（Aibek Malikov fork） | Aibek Malikov（Айбек Маликов），基于 Bingxing Wang | <https://github.com/Asylbek2006m/DFRDisplayKm> | MIT | **TouchBarStudio 移植来源**：`prototype/touchbar-studio-t1/` 的 `TouchBarStudio` 与 `DFRDisplayUm.Interop` 来自该 fork；本项目适配 T1 触摸、简体中文、托盘、单实例、自启与图标 |
| **T1Bridge** | T1Bridge contributors（standardagents） | <https://github.com/standardagents/t1bridge> | 仓库 MIT；Linux 内核 `appletbdrm` 部分 GPL-2.0-only | **协议/时序参考**：T1 GINF/REDY/CLRD、UDCL、park 序列、配置 2 接口布局等公开描述；本项目据此重新实现独立 C 协议/状态机模块，**未复制 Linux 内核 GPL 代码进 Windows 驱动** |
| 其他阅读参考 | — | imbushuo/DFRContentHost 等 | — | 仅用于理解 HID digitizer 报告布局等，不包含其代码 |

**本项目新增/修改的主要内容：**

- `prototype/t1-protocol/`：纯 C、无 OS 依赖的 T1 协议/显示状态机/触摸解析 + Python 离线测试（40 项，`T1Protocol.c`、`T1Display.c`、`T1Touch.c`）；
- `prototype/t1-umdf/`：UMDF 传输回调 `T1UmdfTransport.c`、`D0Entry` rearm / `D0Exit` park（仅 S3）、`DFRDisplayTransferFrameBuffer` 单次发帧 + UDCL、INF 改为匹配 `05ac:8600&MI_03`、手工 MSVC 构建脚本与签名脚本；
- `prototype/touchbar-studio-t1/`：`TouchInput.cs`（PID 0x8600 + 53 字节 HID 过滤）、`Loc.cs`（简体中文 + 状态提示）、`MainForm.cs`（中文菜单、语言/自启反馈、托盘、单实例显示、自启路径回退、Fn 页面切换、Touch Bar 亮度滑块）、`Program.cs`（第二次启动用命名事件唤出旧实例）、`Theme.cs`（显示勾选标记）、`FnKeyMonitor.cs`（监听 `\\.\AppleDFR` 的 Fn 按下/松开）、`Config.cs`/`Renderer.cs`/`SystemControls.cs`（Fn 页/软件亮度配置与渲染、所有页面常驻 Esc 与自动缩放布局）、`Assets/TouchBarStudio.ico`、`DFRDisplayUmdf.inf` 等；
- `tools/`：只读 USB 描述符/HID 探针、发帧测试、触摸探针、触摸→显示闭环演示脚本；
- `docs/`：配置 2/3 实测、可行性研究、测试记录。

## AI 协作说明

- **主导开发与调试：DeepSeek + GLM**（方案设计、协议/驱动实现、TouchBarStudio 适配、问题定位与构建验证）。
- **代码审查 / 缺陷发现：Gemini**（审查阶段发现关键 BUG，随后由主导模型与实机日志复核并修正）。
- **需求、实机操作与最终验收：人类维护者**（MacBookPro14,3 实机完成显示、触摸、S3、触控交互和界面验证）。

AI 协作产出的结论均以离线测试、实测日志和实机现象交叉验证；欢迎通过 Issue 指正。

## 目录结构

```text
.
├─ README.md                    # 本文件
├─ README_AI.md                 # AI 读版，维护与验证入口
├─ SCOPE_AND_CAVEATS.md         # 适用范围、注意事项、回滚与设备管理器说明
├─ THIRD_PARTY_NOTICES.md       # 上游来源、许可证与移植清单
├─ LICENSE                      # 本项目 MIT 许可（含上游版权声明索引）
├─ CHANGELOG.md                 # 2026-12-24/25 变更记录
├─ HANDOVER.md                  # 历史交接文档（详细实测记录）
├─ docs/                        # 配置 2/3 实测、可行性文档、探针与测试结果
├─ tools/                       # 只读探针、发帧、触摸→显示闭环 Python 工具
├─ prototype/
│  ├─ t1-protocol/              # 纯 C 协议/状态机/触摸解析 + 离线测试
│  ├─ t1-umdf/                  # UMDF 2.15 驱动源码、构建与签名脚本
│  └─ touchbar-studio-t1/       # T1 适配版 TouchBarStudio (C#/.NET 10)
└─ third_party/licenses/        # 上游许可证原文（MIT、Apache-2.0 等）
```

## 构建

### 1. 协议/状态机离线测试

需要 MSVC（`cl.exe`）：

```bat
cd prototype\t1-protocol
build.bat
python test_t1_protocol.py
python test_t1_display.py
python test_t1_touch.py
```

### 2. UMDF 驱动（x64）

需要 Windows SDK 10.0.28000.3231 + WDK 10.1.28000（或自行修改 `build-t1-umdf.cmd` 中路径/版本），以及 MSVC：

```bat
cd prototype\t1-umdf
build-t1-umdf.cmd
powershell -NoProfile -ExecutionPolicy Bypass -File .\Sign-T1Driver.ps1
```

产物在 `prototype/t1-umdf/build/DFRDisplayUmdf/x64/Release/`：`DFRDisplayUmdf.dll`、`DFRDisplayUmdf.inf`、`DFRUsbCcgp.inf`、两个 `.cat`、`T1DFRDisplay.cer`。

> 说明：`build-t1-umdf.cmd` 当前硬编码了常见的 VS 2022 Community 与 Windows Kits 路径；如你的安装位置不同请自行调整。WDK 未注册 VS platform toolset 时可直接用它手工 `cl`/`link`/`tracewpp`/`rc` 构建。

### 3. TouchBarStudio

需要 .NET SDK 10：

```powershell
cd prototype\touchbar-studio-t1\TouchBarStudio
dotnet build TouchBarStudio.csproj -c Release --nologo
```

输出：`bin\Release\net10.0-windows10.0.19041.0\TouchBarStudio.exe`。也可使用 `prototype\touchbar-studio-t1\Run-TouchBarStudio.cmd` 直接启动已构建的 exe。

## 安装与使用提示

完整步骤与风险说明请阅读 [SCOPE_AND_CAVEATS.md](./SCOPE_AND_CAVEATS.md)、`docs/CONFIG2_FINDINGS.md` 和 `HANDOVER.md`。核心顺序：

1. 备份原厂驱动、设备状态与注册表；
2. 将 T1 复合父设备切到 USB 配置 2（`DFRUsbCcgp.inf` / `OriginalConfigurationValue=1`），确认 `MI_03` 变为显示接口；
3. 信任 `T1DFRDisplay.cer`（或启用测试签名），安装 `DFRDisplayUmdf.inf` 到 `MI_03`；
4. 备份并移除 `MI_02` 根键 `LowerFilters = AppleDFR`，重启设备让系统 `HidUsb` 接管触摸；
5. 运行 `TouchBarStudio.exe`（预编译包也可双击 `Run.cmd`），在设置里选择简体中文并按需开启开机自启。

日常使用补充：

- **常驻 Esc**：每个 Touch Bar 页面最左侧固定显示 `Esc` 键，点击发送系统 Esc；它不占用页面编辑列表，也无法被页面切换/自动上下文切页隐藏。
- **Fn 临时切页**：按住物理键盘左下角 **Fn**，Touch Bar 切到 `Fn` 页（F1–F12），松开恢复原页面；启动时若无 `Fn` 页会自动创建并保存。Fn 事件依赖 Apple 原厂 `AppleSPIKeyboard.sys` 发给 `\\.\AppleDFR` 的按键通知，`FnKeyMonitor` 在后台监听 `IOCTL_DFR_QUERY_FN_KEY`。
- **Touch Bar 自身亮度**：Touch Bar 路径 `Main → System`（旧配置可在编辑器右键菜单添加「Touch Bar 亮度滑块」），拖动「Touch Bar 亮度」滑块 0–100% 即时生效并自动保存到 `%APPDATA%\TouchBarStudio\config.json` 的 `TouchBarBrightness`。
- **屏幕亮度**：原有 `Brightness` 滑块走 Windows WMI；本机 Boot Camp 下 WMI 当前读数固定为 0，屏幕亮度控制可能不生效，与 Touch Bar 自身亮度滑块无关。

## 已知限制

- 只验证了 S3 睡眠/唤醒，**休眠（S4）未验证**（本机休眠被禁用）；
- 只验证了 x64 构建与 Windows 11 Build 26200；Windows 10/其他版本未实测；
- Fn 键切页依赖 Apple 原厂 `AppleSPIKeyboard.sys` 的按键通知（发给 `\\.\AppleDFR` 的 `IOCTL_DFR_KBD_FN_*`）；若替换/禁用原厂 SPI 键盘驱动，Fn 切页会失效；
- Touch Bar 亮度是软件渲染调光（压暗 RGB 帧），不是 OLED 面板硬件背光控制；屏幕亮度滑块依赖 WMI，Boot Camp 下可能不生效；
- 自定义更多 TouchBarStudio 动作未完整测试；
- 没有实现 NCM、SEP、Touch ID、AAP/Serial 等接口；
- 驱动未 WHQL 签名，必须自签名/测试签名；
- 回滚、目录完整性级别、设备管理器未知设备等详见 [SCOPE_AND_CAVEATS.md](./SCOPE_AND_CAVEATS.md)。

## 许可

本项目新增代码与文档以 **MIT License** 发布，详见 [LICENSE](./LICENSE)；包含/基于的上游项目版权与许可证（MIT / Apache-2.0）见 [THIRD_PARTY_NOTICES.md](./THIRD_PARTY_NOTICES.md) 与 `third_party/licenses/`。

Apple、Touch Bar、MacBook Pro 等商标归 Apple Inc. 所有；本项目与 Apple 无关联。