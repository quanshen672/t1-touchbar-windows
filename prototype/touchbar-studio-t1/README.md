# touchbar-studio-t1

T1 适配版 **TouchBarStudio**（Windows Forms / .NET 10），源码来自 [Asylbek2006m/DFRDisplayKm](https://github.com/Asylbek2006m/DFRDisplayKm)（MIT，Aibek Malikov fork，原项目 Bingxing Wang / imbushuo），以及同仓库的 `DFRDisplayUm.Interop`。

## 目录

- `TouchBarStudio/`：应用源码（`TouchInput.cs`、`Loc.cs`、`MainForm.cs`、`Program.cs`、`Theme.cs`、`DfrDevice.cs`、`Actions.cs` 等）与 `Assets/TouchBarStudio.ico`
- `DFRDisplayUm.Interop/Interop/`：设备发现与 IOCTL 封装（沿用上游）
- `Run-TouchBarStudio.cmd`：直接启动已构建的 `TouchBarStudio.exe`

## 相对上游的修改

1. **触摸适配 T1**
   - `TouchInput.cs`：HID VID/PID 从 T2 的 `0x05ac/0x8302` 改为 `0x05ac/0x8600`；
   - 筛选 `GetHidDevices(0x05ac, 0x8600)` 中 `GetMaxInputReportLength() == 53` 的集合（usage_page `0x000d` / usage `0x0005` 的 digitizer），避开同 PID 的 `0xff12` vendor 集合。
2. **显示接口**：GUID `2003cacd-9e7c-477c-ab06-a5a8bbb1a63e` 与 `IOCTL_DFR_UPDATE_FRAMEBUFFER` / `IOCTL_DFR_CLEAR_FRAMEBUFFER` 保持不变，与 `t1-umdf` 驱动一致。
3. **简体中文**：`Loc.cs` 支持 `en/ru/ky/zh`，新增 161 条简体中文翻译；语言菜单加入「简体中文」，`auto` 在 zh-CN 下自动选择中文。
4. **设置菜单反馈**：`Theme.cs` 修复 `ShowImageMargin=false` 隐藏勾选标记的问题（增加 `ShowCheckMargin=true`）；「随 Windows 启动」切换后状态栏提示已开启/已关闭/更新失败，并修正自启 exe 路径。
5. **开机自启**：`SetAutoStart` 写入 `HKCU\Software\Microsoft\Windows\CurrentVersion\Run\TouchBarStudio` = `"<exe>" --hidden`。
6. **单实例激活**：关闭按钮隐藏到托盘；`Program.cs` 用命名事件 `TouchBarStudio.ShowEditor` 让第二次启动唤出已有实例的编辑器窗口（`--takeover` 保留给管理员重启等待旧实例退出）。
7. **托盘图标**：`MainForm.cs` 改用原生 `Shell_NotifyIcon` 注册到主窗口消息回调，新增 `Assets/TouchBarStudio.ico`（多尺寸 32bpp BMP DIB）；关闭到托盘首次弹气泡提示。
8. **Low Integrity 说明**：若项目目录带 `Low Mandatory Level`，exe 会以 Low 完整性运行，导致 `Shell_NotifyIcon` 失败、自启/配置/日志写不进去；请执行仓库根目录 `SCOPE_AND_CAVEATS.md` 中的 `icacls` 修复。

## 构建

需要 .NET SDK 10：

```powershell
cd TouchBarStudio
dotnet build TouchBarStudio.csproj -c Release --nologo
```

输出：`TouchBarStudio\bin\Release\net10.0-windows10.0.19041.0\TouchBarStudio.exe`。

依赖：`HidSharp 2.1.0`（Apache-2.0）、`System.Management 9.0.0`（MIT）。

## 运行

- 使用 `Run-TouchBarStudio.cmd`，或直接双击编译出的 `TouchBarStudio.exe`；
- 首次运行前确保 `t1-umdf` 驱动已绑定到 `MI_03`、`MI_02` 已由系统 `HidUsb` 接管；
- 配置文件：`%APPDATA%\TouchBarStudio\config.json`；关闭窗口后程序留在托盘，彻底退出请右键托盘图标 →「退出」。