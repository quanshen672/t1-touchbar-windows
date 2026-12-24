# Changelog

## 2026-12-25

### TouchBarStudio for T1

- 简体中文化：`Loc.cs` 新增 161 条简体中文翻译，语言菜单加入「简体中文」，`auto` 在 zh-CN 系统自动选择中文。
- 设置菜单反馈：修复 `ShowImageMargin=false` 导致勾选标记不可见的问题（`ShowCheckMargin=true`）；「随 Windows 启动」切换后在状态栏显示「已开启 / 已关闭 / 更新失败」，并修正自启路径（dotnet.exe 启动时回退到同目录 exe）。
- 开机自启：写入 `HKCU\Software\Microsoft\Windows\CurrentVersion\Run\TouchBarStudio`，启动参数 `--hidden`。
- 单实例激活：关闭窗口只是隐藏到托盘；第二次启动通过命名事件 `TouchBarStudio.ShowEditor` 唤醒已有实例并退出，不再出现“启动不了”。
- 托盘图标：改用原生 `Shell_NotifyIcon` 注册到主窗口消息回调，新增自定义彩色图标 `Assets/TouchBarStudio.ico`（BMP DIB 多尺寸），关闭到托盘首次弹气泡提示。
- 修复 Low Integrity 问题：当项目目录继承 `Low Mandatory Level` 时 exe 以 Low 完整性运行，`Shell_NotifyIcon` 返回 `ERROR_ACCESS_DENIED` 且配置/日志写入失败；通过 `icacls ... /setintegritylevel (OI)(CI)Medium /T /Q` 解决，README 中已记录。

### 驱动与协议

- UMDF 驱动 v2.7.0.0：T1 传输层（clear halt、Bulk 读写、park 控制传输）、`D0Entry` rearm、`D0Exit` 仅 S3 park（`D3Final` 跳过）、单次发帧 + UDCL 确认；实机验证显示、触摸、S3 睡眠恢复、设备重启。
- 离线测试：协议 9 项 + 显示状态机 17 项 + 触摸解析 14 项，共 40 项通过。

## 2026-12-24

- 完成配置 2/3 USB 描述符与 HID 探针；确认配置 2 的 8 个 USB 接口（Windows 显示 7 个 PnP 节点）。
- 完成 UMDF 显示驱动点亮 Touch Bar（2170×60 全白/三色条）；触摸 HID 探针、触摸→显示闭环演示工具。
- 完成 TouchBarStudio 初版 T1 适配并实机验证默认界面、点击与滑块拖动。