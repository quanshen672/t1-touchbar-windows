# T1 Touch Bar for Windows · AI 读版

[人读版与下载](./README.md) · [安装边界和回滚](./SCOPE_AND_CAVEATS.md) · [变更记录](./CHANGELOG.md) · [历史交接](./HANDOVER.md)

## 接手时先确认

- 基线为 TouchBarStudio v1.0.4、UMDF v2.7.0.0。先查当前分支、提交、工作区改动及实际运行路径。源码、发布包和开机自启程序可能在不同目录。预编译包只带运行文件，以下路径相对源码仓库根目录。
- 实机基线为 MacBookPro14,3、T1 USB `05AC:8600`、Windows 11 x64 Build 26200。配置 2 下 `MI_02` 为 53 字节 HID 触摸，`MI_03` 为显示。配置 1 的 `MI_03` 是 HID，禁止绑定显示驱动。
- 本版仅更新应用。常规回归不需要写注册表、安装证书、重绑 USB 或更换驱动。涉及硬件变更时先核对 [SCOPE_AND_CAVEATS.md](./SCOPE_AND_CAVEATS.md) 和备份。历史文档中的盘符、实例 ID、OEM 编号不能直接套用。

## 按问题定位

| 入口 | 文件与检查点 |
| --- | --- |
| 应用 | `prototype/touchbar-studio-t1/TouchBarStudio/`。配置见 `Config.cs`，检查异常文件保留、备份恢复和读取失败时的写保护。 |
| 快捷键 | `Actions.cs` 的 `SendKey` 为独立扩展键指定 E0 扫描码。测试副本拦截 `keybd_event`，核对按下和松开参数，不向前台应用注入按键。 |
| 触摸与切页 | `TouchInput.cs`、`MainForm.cs`、`Renderer.cs`。切页前终止拖动并保存亮度。常驻 Esc 来自布局，不写入页面配置。 |
| Fn 与恢复 | `FnKeyMonitor.cs`、`MainForm.cs`、`DfrDevice.cs`。查询断开时释放 Fn，恢复时清除帧缓存，立即重绘并在随后三个计时周期重试。 |
| 协议与驱动 | `prototype/t1-protocol/` 与 `prototype/t1-umdf/DFRDisplayKm/`。显示帧为 2170×60 RGB24，列主序、底行向上。电源转换见 `Device.c`。 |

## 离线验证

在源码根目录使用 Windows PowerShell，需 .NET 10 SDK、Python 3、VS 2022 C++ 工具链。协议构建脚本使用 Community 默认路径。

```powershell
dotnet build .\prototype\touchbar-studio-t1\TouchBarStudio\TouchBarStudio.csproj -c Release
python .\tools\test_studio.py
Push-Location .\prototype\t1-protocol
try {
    .\build.bat
    if ($LASTEXITCODE -eq 0) { python -m unittest discover }
} finally { Pop-Location }
```

v1.0.4 基线为应用 31 项、协议及状态机与触摸解析 40 项。应用测试使用临时副本，不连接真实设备。不要把模拟电源事件计作实机验证。

## 仍需实机确认

1. 在无时钟的静态页进入 S3，唤醒后不触摸，观察画面能否自动恢复。
2. 按住 Fn 睡眠，睡眠期间松开。唤醒后检查原页，再按放 Fn 验证切换。另查 Fn+F1 是否双输入。
3. S4 与内置 LCD 的 WMI 调光尚未验证。Touch Bar 调光属于软件渲染，不能据此判断 LCD 亮度。
4. Blender 实机复测可用空白临时场景的快捷键录入框，确认识别为 Delete 而非 Numpad Period，取消录入即可。

发布前核对标签、应用版本和 ZIP 内容，保留旧版本。发布后核对远端提交、Release 和附件校验值。个人配置、私钥、凭据和本机备份不得打包。
