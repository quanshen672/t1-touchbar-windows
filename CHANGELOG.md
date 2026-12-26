# Changelog

## 2026-12-26 (v1.0.4)

修复独立 Delete、Insert、Home、End、Page Up、Page Down、方向键、Print Screen 和 Win 修饰键的扩展键标志。按下和松开均发送对应扫描码，避免在 Blender 等程序中把 Del 当成小键盘句点。已有 `del` 和 `delete` 配置无需修改。

新增 19 项快捷键检查，应用 31 项及协议相关 40 项全部通过。实机已确认 Blender 正确识别 Main 页的 Del。未改动驱动和页面布局。

## 2026-12-26 (v1.0.3)

- 配置改用同目录临时文件和原子替换，保留上一版 config.json.bak。损坏的 JSON 和含空页面、空列表、空条目的配置会另存为 config.json.invalid-*，优先恢复备份。无法读取时避免覆盖原件。
- 切页前提交 Touch Bar 亮度并清除拖动状态。按下 Fn 时重新查找同名页面，支持改名及删除后重建。
- Fn 查询断开、挂起或恢复时释放临时页。唤醒后清除画面缓存并立即重绘，随后三个计时周期重试。
- 应用版本改为 1.0.3，驱动保持 2.7.0.0。原有 40 项离线测试及新增 12 项应用检查通过，真实 S3 边界场景仍待验证。

## 2026-12-25 (v1.0.2)

### TouchBarStudio for T1

- **常驻 Esc 键**：`Renderer.Layout` 在每个页面最左侧固定渲染 110px 的 `Esc` 键（`Hotkey=esc`），不写入 `config.json` 页面列表；所有页面（Main/Media/Edit/System/More/Fn/自定义页）以及自动切页都始终显示，点击发送系统 Esc。
- **布局自适应**：为左侧 Esc 预留 110px + 间距；当页面内容总宽度超出剩余区域（如 Main、Fn）时按比例缩小 tile 宽度，避免挤出屏幕。
- `Fn` 页恢复为 12 个 F1–F12 键（不再放页内 Esc；旧配置中自动加入的页内 Esc 会被清理）；`EnsureFnPage` 仍负责自动创建 Fn 页。

## 2026-12-25 (v1.0.1)

### TouchBarStudio for T1

- **Fn 临时切页**：新增 `FnKeyMonitor.cs`，后台监听 `\\.\AppleDFR` 的 `IOCTL_DFR_QUERY_FN_KEY`（Apple 原厂 `AppleSPIKeyboard.sys` 会把 Fn 按下/松开经 `IOCTL_DFR_KBD_FN_PRESSED/RELEASED` 发给 DFR 驱动）；按住物理 Fn 时自动切到 `Fn` 页（F1–F12），松开恢复原页面；`EnsureFnPage` 首次启动自动创建并保存 `Fn` 页；Fn 按住期间暂停自动上下文切页。
- **Touch Bar 自身亮度**：新增 `ItemType.TouchBarBrightness` 与 `AppConfig.TouchBarBrightness`；`Renderer.Render` 在输出帧前按 0–100% 软件压暗，`System` 页默认加入 300px 滑块；拖动实时生效并保存到 `config.json`；编辑器右键菜单新增「Touch Bar 亮度滑块」。
- 默认 `System` 预设页包含 Touch Bar 亮度滑块；本机配置额外在 `More` 页加入 `System` 入口（Main → More → System）。
- 实机验证：Fn 按下/松开切页与恢复、F1–F12 按钮、Touch Bar 亮度滑块拖动均通过；模拟 IOCTL 与物理 Fn 双重验证。
- 说明：屏幕亮度仍使用原 WMI `Brightness` 滑块，本机 WMI 当前读数 0，Boot Camp 下可能不生效，待后续处理。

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