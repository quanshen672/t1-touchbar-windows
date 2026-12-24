using System;
using System.Collections.Generic;
using System.ComponentModel;
using System.Globalization;

namespace TouchBarStudio
{
    /// <summary>
    /// Runtime localization. Texts are looked up by their English source string, so a missing
    /// translation simply shows the English text. Supported: en (fallback), ru, ky, zh (Simplified Chinese).
    /// The language can be changed at any time; <see cref="Changed"/> tells the UI to refresh.
    /// </summary>
    public static class Loc
    {
        public static event Action Changed;

        static string _code = "en";
        static string _setting = "auto";

        /// <summary>"auto", "en", "ru", "ky" or "zh".</summary>
        public static string Setting => _setting;

        /// <summary>The language actually in use: "en", "ru", "ky" or "zh".</summary>
        public static string Code => _code;

        public static void Set(string setting)
        {
            _setting = string.IsNullOrEmpty(setting) ? "auto" : setting;
            string code = _setting;
            if (code == "auto")
            {
                code = CultureInfo.CurrentUICulture.TwoLetterISOLanguageName.ToLowerInvariant();
            }
            if (code.StartsWith("zh")) code = "zh";

            _code = code == "ru" || code == "ky" || code == "zh" ? code : "en";
            Changed?.Invoke();
        }

        public static string T(string english)
        {
            if (_code != "en" && !string.IsNullOrEmpty(english))
            {
                if (_code == "zh")
                {
                    if (ZhTable.TryGetValue(english, out var zh) && !string.IsNullOrEmpty(zh)) return zh;
                }
                else if (Table.TryGetValue(english, out var tr))
                {
                    string text = _code == "ru" ? tr[0] : tr[1];
                    if (!string.IsNullOrEmpty(text)) return text;
                }
            }

            return english;
        }

        public static string F(string english, params object[] args)
        {
            return string.Format(T(english), args);
        }

        static void A(Dictionary<string, string[]> d, string en, string ru, string ky)
        {
            d[en] = new[] { ru, ky };
        }

        static readonly Dictionary<string, string[]> Table = Build();

        static Dictionary<string, string[]> Build()
        {
            var d = new Dictionary<string, string[]>(StringComparer.Ordinal);

            // header, buttons
            A(d, "Tap a button in the preview to try it. Drop a program onto the window to add it.",
                "Нажмите кнопку в предпросмотре, чтобы проверить её. Перетащите программу в окно, чтобы добавить.",
                "Сынап көрүү үчүн алдын ала көрүүдөгү баскычты басыңыз. Кошуу үчүн программаны терезеге сүйрөңүз.");
            A(d, "Settings", "Настройки", "Жөндөөлөр");
            A(d, "Send to Touch Bar", "Отправить на Touch Bar", "Touch Bar'га жөнөтүү");
            A(d, "Clear", "Очистить", "Тазалоо");
            A(d, "Add item", "Добавить", "Кошуу");
            A(d, "App...", "Программа...", "Программа...");
            A(d, "Up", "Вверх", "Жогору");
            A(d, "Down", "Вниз", "Төмөн");
            A(d, "Remove", "Удалить", "Өчүрүү");
            A(d, "OK", "ОК", "ОК");
            A(d, "Cancel", "Отмена", "Жокко чыгаруу");

            // tray and menus
            A(d, "Open editor", "Открыть редактор", "Редакторду ачуу");
            A(d, "Restart as administrator", "Перезапустить от имени администратора", "Администратор катары кайра иштетүү");
            A(d, "Exit", "Выход", "Чыгуу");
            A(d, "Theme", "Тема", "Тема");
            A(d, "Follow Windows", "Как в Windows", "Windows сыяктуу");
            A(d, "Light", "Светлая", "Жарык");
            A(d, "Dark", "Тёмная", "Караңгы");
            A(d, "Language", "Язык", "Тил");
            A(d, "Automatic", "Автоматически", "Автоматтык");
            A(d, "Start with Windows", "Запускать вместе с Windows", "Windows менен бирге иштетүү");
            A(d, "Start minimized to tray", "Запускать свёрнутым в трей", "Трейге жыйылган абалда иштетүү");
            A(d, "Switch pages by active program", "Менять страницу по активной программе", "Активдүү программа боюнча барактарды алмаштыруу");
            A(d, "Bar background color...", "Цвет фона панели...", "Панелдин фонунун түсү...");
            A(d, "Add preset pages", "Добавить готовые страницы", "Даяр барактарды кошуу");
            A(d, "Open config folder", "Открыть папку настроек", "Жөндөөлөр папкасын ачуу");
            A(d, "About", "О программе", "Программа жөнүндө");
            A(d, "Driver: DFRDisplayKm by Bingxing Wang (MIT license).", "Драйвер: DFRDisplayKm, автор Bingxing Wang (лицензия MIT).", "Драйвер: DFRDisplayKm, автору Bingxing Wang (MIT лицензиясы).");
            A(d, "This fork and app: Aibek Malikov.", "Этот форк и приложение: Айбек Маликов.", "Бул форк жана тиркеме: Айбек Маликов.");
            A(d, "Rename...", "Переименовать...", "Атын өзгөртүү...");
            A(d, "Delete", "Удалить", "Өчүрүү");
            A(d, "Auto-switch for programs...", "Авто-переход для программ...", "Программалар үчүн авто-которуу...");

            // add item menu
            A(d, "Program or app", "Программа или приложение", "Программа же тиркеме");
            A(d, "Media key (play, volume...)", "Медиаклавиша (пуск, громкость...)", "Медиа баскыч (ойнотуу, үн...)");
            A(d, "Keyboard shortcut", "Сочетание клавиш", "Ыкчам баскычтар");
            A(d, "Command", "Команда", "Команда");
            A(d, "Website", "Сайт", "Сайт");
            A(d, "Clock", "Часы", "Саат");
            A(d, "Text label", "Текстовая метка", "Тексттик белги");
            A(d, "Switch to page", "Переход на страницу", "Баракка өтүү");
            A(d, "Lock screen", "Блокировка экрана", "Экранды кулпулоо");
            A(d, "Brightness slider", "Ползунок яркости", "Жарыктык жылдырмасы");
            A(d, "Touch Bar brightness slider", "Ползунок яркости Touch Bar", "Touch Bar жарыктык жылдырмасы");
            A(d, "Touch Bar brightness", "Яркость Touch Bar", "Touch Bar жарыктыгы");
            A(d, "Volume slider", "Ползунок громкости", "Үн жылдырмасы");
            A(d, "Media timeline (scrubber)", "Таймлайн медиа (перемотка)", "Медиа таймлайн (алдыга-артка)");
            A(d, "Microphone mute", "Отключение микрофона", "Микрофонду өчүрүү");
            A(d, "Quick actions", "Быстрые действия", "Тез аракеттер");
            A(d, "Copy", "Копировать", "Көчүрүү");
            A(d, "Paste", "Вставить", "Чаптоо");
            A(d, "Cut", "Вырезать", "Кесүү");
            A(d, "Undo", "Отменить", "Артка кайтаруу");
            A(d, "Redo", "Повторить", "Кайталоо");
            A(d, "Select all", "Выделить всё", "Баарын тандоо");
            A(d, "Clipboard history", "История буфера", "Буфер таржымалы");
            A(d, "Screenshot", "Скриншот", "Скриншот");
            A(d, "Task view", "Обзор задач", "Тапшырмаларды көрүү");
            A(d, "Show desktop", "Рабочий стол", "Иш такта");
            A(d, "Notifications settings", "Настройки уведомлений", "Эскертме жөндөөлөрү");

            // labels created for new items / presets
            A(d, "App", "Программа", "Программа");
            A(d, "Play/Pause", "Пуск/Пауза", "Ойнотуу/Тыныгуу");
            A(d, "Shortcut", "Сочетание", "Ыкчам баскыч");
            A(d, "Web", "Сайт", "Сайт");
            A(d, "Text", "Текст", "Текст");
            A(d, "Page", "Страница", "Барак");
            A(d, "Lock", "Блок", "Кулпу");
            A(d, "Brightness", "Яркость", "Жарыктык");
            A(d, "Volume", "Громкость", "Үн");
            A(d, "Mic", "Микрофон", "Микрофон");
            A(d, "Mic off", "Микрофон выкл.", "Микрофон өчүк");
            A(d, "Main", "Главная", "Башкы");
            A(d, "Media", "Медиа", "Медиа");
            A(d, "Edit", "Правка", "Түзөтүү");
            A(d, "System", "Система", "Система");
            A(d, "Back", "Назад", "Артка");
            A(d, "Prev", "Назад", "Мурунку");
            A(d, "Next", "Далее", "Кийинки");
            A(d, "Mute", "Без звука", "Үнсүз");
            A(d, "Vol -", "Тише", "Акырын");
            A(d, "Vol +", "Громче", "Катуураак");
            A(d, "Nothing is playing", "Ничего не играет", "Эч нерсе ойнолбойт");
            A(d, "Not supported", "Не поддерживается", "Колдоого алынбайт");

            // dialogs
            A(d, "New page", "Новая страница", "Жаңы барак");
            A(d, "Rename page", "Переименовать страницу", "Баракты кайра атоо");
            A(d, "Page name", "Название страницы", "Барактын аталышы");
            A(d, "A page with this name already exists.", "Страница с таким названием уже существует.", "Мындай аталыштагы барак мурунтан бар.");
            A(d, "At least one page is required.", "Нужна хотя бы одна страница.", "Жок дегенде бир барак керек.");
            A(d, "Delete page \"{0}\"?", "Удалить страницу «{0}»?", "«{0}» барагын өчүрөсүзбү?");
            A(d, "Choose programs", "Выберите программы", "Программаларды тандаңыз");
            A(d, "Programs and shortcuts|*.exe;*.lnk;*.bat;*.cmd|All files|*.*", "Программы и ярлыки|*.exe;*.lnk;*.bat;*.cmd|Все файлы|*.*", "Программалар жана ярлыктар|*.exe;*.lnk;*.bat;*.cmd|Бардык файлдар|*.*");
            A(d, "Program names separated by commas, for example: chrome, spotify. Leave empty to turn off.",
                "Имена программ через запятую, например: chrome, spotify. Оставьте пустым, чтобы отключить.",
                "Программалардын аттары үтүр менен, мисалы: chrome, spotify. Өчүрүү үчүн бош калтырыңыз.");
            A(d, "Programs for this page", "Программы для этой страницы", "Бул барак үчүн программалар");
            A(d, "No page named \"{0}\"", "Нет страницы с названием «{0}»", "«{0}» аттуу барак жок");

            // describe
            A(d, "Program: not set", "Программа: не задана", "Программа: берилген эмес");
            A(d, "Media: {0}", "Медиа: {0}", "Медиа: {0}");
            A(d, "Shortcut: {0}", "Сочетание: {0}", "Ыкчам баскыч: {0}");
            A(d, "Command: {0}", "Команда: {0}", "Команда: {0}");
            A(d, "Website: not set", "Сайт: не задан", "Сайт: берилген эмес");
            A(d, "Clock: {0}", "Часы: {0}", "Саат: {0}");
            A(d, "Open page: {0}", "Открыть страницу: {0}", "Баракты ачуу: {0}");
            A(d, "not set", "не задано", "берилген эмес");

            // status
            A(d, "Display: {0}", "Дисплей: {0}", "Дисплей: {0}");
            A(d, "connected", "подключён", "туташкан");
            A(d, "Touch: {0}", "Сенсор: {0}", "Сенсор: {0}");
            A(d, "active", "работает", "иштеп жатат");
            A(d, "not started", "не запущен", "иштетилген эмес");
            A(d, "Ran: {0}", "Выполнено: {0}", "Аткарылды: {0}");
            A(d, "Error: {0}", "Ошибка: {0}", "Ката: {0}");
            A(d, "Page: {0}", "Страница: {0}", "Барак: {0}");
            A(d, "Administrator restart was cancelled", "Перезапуск от администратора отменён", "Администратор катары кайра иштетүү жокко чыгарылды");
            A(d, "Brightness control is not available on this display", "Управление яркостью на этом дисплее недоступно", "Бул дисплейде жарыктыкты башкаруу жеткиликсиз");

            // property grid: categories, names, descriptions
            A(d, "1. General", "1. Основное", "1. Негизги");
            A(d, "2. Action", "2. Действие", "2. Аракет");
            A(d, "3. Look", "3. Вид", "3. Көрүнүшү");
            A(d, "Type", "Тип", "Түрү");
            A(d, "Label", "Подпись", "Жазуу");
            A(d, "Width", "Ширина", "Туурасы");
            A(d, "Align", "Выравнивание", "Тегиздөө");
            A(d, "Path", "Путь", "Жол");
            A(d, "Arguments", "Аргументы", "Аргументтер");
            A(d, "Hotkey", "Горячая клавиша", "Ыкчам баскыч");
            A(d, "Url", "Адрес", "Дарек");
            A(d, "TargetPage", "Целевая страница", "Максаттуу барак");
            A(d, "ClockFormat", "Формат часов", "Саат форматы");
            A(d, "Background", "Фон", "Фон");
            A(d, "ForeColor", "Цвет текста", "Тексттин түсү");
            A(d, "AccentColor", "Цвет акцента", "Акцент түсү");
            A(d, "IconPath", "Значок", "Сүрөтчө");
            A(d, "What this item does when tapped.", "Что делает элемент при нажатии.", "Басканда элемент эмне кылат.");
            A(d, "Text shown on the item.", "Текст на элементе.", "Элементтеги текст.");
            A(d, "Width in pixels. The whole bar is 2170 x 60.", "Ширина в пикселях. Вся панель 2170 x 60.", "Туурасы пикселдерде. Бүт панель 2170 x 60.");
            A(d, "Left items start at the left edge, Right items are packed to the right edge.", "Левые элементы идут от левого края, правые прижаты к правому.", "Сол элементтер сол четтен башталат, оңдору оң четке жыйналат.");
            A(d, "Program to start (type App).", "Запускаемая программа (тип App).", "Иштетүүчү программа (App түрү).");
            A(d, "Command-line arguments for the program (type App).", "Аргументы командной строки (тип App).", "Программанын буйрук саптагы аргументтери (App түрү).");
            A(d, "Media key to press (type Media).", "Медиаклавиша (тип Media).", "Басыла турган медиа баскыч (Media түрү).");
            A(d, "Keyboard shortcut (type Hotkey). Examples: ctrl+shift+esc, win+d, alt+f4, ctrl+c", "Сочетание клавиш (тип Hotkey). Примеры: ctrl+shift+esc, win+d, alt+f4, ctrl+c", "Ыкчам баскычтар (Hotkey түрү). Мисалдар: ctrl+shift+esc, win+d, alt+f4, ctrl+c");
            A(d, "Command line run with cmd.exe /c (type Command).", "Команда, выполняемая через cmd.exe /c (тип Command).", "cmd.exe /c аркылуу аткарылуучу команда (Command түрү).");
            A(d, "Address to open (type Url).", "Адрес для открытия (тип Url).", "Ачыла турган дарек (Url түрү).");
            A(d, "Name of the page to switch to (type Page).", "Название страницы для перехода (тип Page).", "Өтүүчү барактын аталышы (Page түрү).");
            A(d, ".NET date format for type Clock, e.g. HH:mm or ddd d MMM HH:mm", "Формат даты .NET для типа Clock, например HH:mm или ddd d MMM HH:mm", "Clock түрү үчүн .NET дата форматы, мисалы HH:mm же ddd d MMM HH:mm");
            A(d, "Image (png, jpg, bmp, ico) or program file used as the icon. Optional; App items use the program's own icon.", "Картинка (png, jpg, bmp, ico) или программа для значка. Необязательно; программы используют собственный значок.", "Сүрөтчө катары колдонулган сүрөт (png, jpg, bmp, ico) же программа. Милдеттүү эмес; App өзүнүн сүрөтчөсүн колдонот.");
            A(d, "Colour of the filled part of sliders and of the timeline.", "Цвет заполненной части ползунков и таймлайна.", "Жылдырмалардын жана таймлайндын толгон бөлүгүнүн түсү.");

            A(d, "Show Edit page when typing, Media page when playing", "Показывать «Правка» при вводе текста и «Медиа» при воспроизведении", "Текст терип жатканда «Түзөтүү», ойноп жатканда «Медиа» барагын көрсөтүү");
            A(d, "Slot", "Ячейка", "Уяча");
            A(d, "Which clipboard history entry the item shows: 0 is the newest (type Clipboard).", "Какую запись истории буфера показывает элемент: 0 — самая новая (тип Clipboard).", "Элемент буфер таржымалынын кайсы жазуусун көрсөтөт: 0 — эң жаңысы (Clipboard түрү).");
            A(d, "Battery", "Батарея", "Батарея");
            A(d, "No battery", "Нет батареи", "Батарея жок");
            A(d, "Sleep", "Сон", "Уйку");
            A(d, "More", "Ещё", "Дагы");
            A(d, "Calculator", "Калькулятор", "Калькулятор");
            A(d, "Clipboard", "Буфер", "Буфер");
            A(d, "Search", "Поиск", "Издөө");
            A(d, "Power", "Питание", "Кубат");
            A(d, "selection", "выделенное", "тандалган");
            A(d, "clipboard", "буфер", "буфер");
            A(d, "Battery level", "Заряд батареи", "Батарея деңгээли");
            A(d, "Clipboard entry", "Запись буфера", "Буфер жазуусу");
            A(d, "Calculator key", "Клавиша калькулятора", "Калькулятор баскычы");
            A(d, "Calculator display (tap to copy)", "Дисплей калькулятора (нажмите — копировать)", "Калькулятор дисплейи (көчүрүү үчүн басыңыз)");
            A(d, "Search selection (Google)", "Поиск выделенного (Google)", "Тандалганды издөө (Google)");
            A(d, "Search clipboard (Bing)", "Поиск из буфера (Bing)", "Буферден издөө (Bing)");
            A(d, "Clear clipboard history", "Очистить историю буфера", "Буфер таржымалын тазалоо");
            A(d, "Clipboard is empty", "Буфер пуст", "Буфер бош");
            A(d, "Started with Windows: enabled", "Автозапуск с Windows: включён", "Windows менен автозапуск: күйгүзүлдү");
            A(d, "Started with Windows: disabled", "Автозапуск с Windows: выключен", "Windows менен автозапуск: өчүрүлдү");
            A(d, "Failed to update auto-start", "Не удалось изменить автозапуск", "Автозапускту өзгөртүү мүмкүн болбоду");
            A(d, "Still running in the notification area. Double-click its icon or launch the shortcut to reopen.",
                "Приложение остаётся в области уведомлений. Дважды щёлкните значок или снова запустите ярлык.",
                "Колдонмо эскертүү аймагында иштеп жатат. Сөлөкөтүн эки жолу басыңыз же кыска жолду кайра ачыңыз.");

            return d;
        }

        static readonly Dictionary<string, string> ZhTable = BuildZh();

        static Dictionary<string, string> BuildZh()
        {
            var d = new Dictionary<string, string>(StringComparer.Ordinal);

            // Simplified Chinese (zh)
            Z(d, "Tap a button in the preview to try it. Drop a program onto the window to add it.", "在预览中点击按钮即可试用。将程序拖到窗口上即可添加。");
            Z(d, "Settings", "设置");
            Z(d, "Send to Touch Bar", "发送到 Touch Bar");
            Z(d, "Clear", "清除");
            Z(d, "Add item", "添加项目");
            Z(d, "App...", "程序...");
            Z(d, "Up", "上移");
            Z(d, "Down", "下移");
            Z(d, "Remove", "移除");
            Z(d, "OK", "确定");
            Z(d, "Cancel", "取消");
            Z(d, "Open editor", "打开编辑器");
            Z(d, "Restart as administrator", "以管理员身份重新启动");
            Z(d, "Exit", "退出");
            Z(d, "Theme", "主题");
            Z(d, "Follow Windows", "跟随 Windows");
            Z(d, "Light", "浅色");
            Z(d, "Dark", "深色");
            Z(d, "Language", "语言");
            Z(d, "Automatic", "自动");
            Z(d, "Start with Windows", "随 Windows 启动");
            Z(d, "Start minimized to tray", "启动时最小化到托盘");
            Z(d, "Switch pages by active program", "根据当前活动程序切换页面");
            Z(d, "Bar background color...", "Touch Bar 背景色...");
            Z(d, "Add preset pages", "添加预设页面");
            Z(d, "Open config folder", "打开配置文件夹");
            Z(d, "About", "关于");
            Z(d, "Driver: DFRDisplayKm by Bingxing Wang (MIT license).", "驱动：DFRDisplayKm，作者 Bingxing Wang（MIT 许可证）。");
            Z(d, "This fork and app: Aibek Malikov.", "本分支及应用：Aibek Malikov。");
            Z(d, "Rename...", "重命名...");
            Z(d, "Delete", "删除");
            Z(d, "Auto-switch for programs...", "程序的自动切换...");
            Z(d, "Program or app", "程序或应用");
            Z(d, "Media key (play, volume...)", "媒体键（播放、音量...）");
            Z(d, "Keyboard shortcut", "键盘快捷键");
            Z(d, "Command", "命令");
            Z(d, "Website", "网站");
            Z(d, "Clock", "时钟");
            Z(d, "Text label", "文本标签");
            Z(d, "Switch to page", "切换到页面");
            Z(d, "Lock screen", "锁定屏幕");
            Z(d, "Brightness slider", "亮度滑块");
            Z(d, "Touch Bar brightness slider", "Touch Bar 亮度滑块");
            Z(d, "Touch Bar brightness", "Touch Bar 亮度");
            Z(d, "Volume slider", "音量滑块");
            Z(d, "Media timeline (scrubber)", "媒体进度条（拖动）");
            Z(d, "Microphone mute", "麦克风静音");
            Z(d, "Quick actions", "快捷操作");
            Z(d, "Copy", "复制");
            Z(d, "Paste", "粘贴");
            Z(d, "Cut", "剪切");
            Z(d, "Undo", "撤销");
            Z(d, "Redo", "重做");
            Z(d, "Select all", "全选");
            Z(d, "Clipboard history", "剪贴板历史");
            Z(d, "Screenshot", "截图");
            Z(d, "Task view", "任务视图");
            Z(d, "Show desktop", "显示桌面");
            Z(d, "Notifications settings", "通知设置");
            Z(d, "App", "应用");
            Z(d, "Play/Pause", "播放/暂停");
            Z(d, "Shortcut", "快捷键");
            Z(d, "Web", "网站");
            Z(d, "Text", "文本");
            Z(d, "Page", "页面");
            Z(d, "Lock", "锁屏");
            Z(d, "Brightness", "亮度");
            Z(d, "Volume", "音量");
            Z(d, "Mic", "麦克风");
            Z(d, "Mic off", "麦克风关闭");
            Z(d, "Main", "主页");
            Z(d, "Media", "媒体");
            Z(d, "Edit", "编辑");
            Z(d, "System", "系统");
            Z(d, "Back", "返回");
            Z(d, "Prev", "上一首");
            Z(d, "Next", "下一首");
            Z(d, "Mute", "静音");
            Z(d, "Vol -", "音量 -");
            Z(d, "Vol +", "音量 +");
            Z(d, "Nothing is playing", "没有正在播放的内容");
            Z(d, "Not supported", "不支持");
            Z(d, "New page", "新建页面");
            Z(d, "Rename page", "重命名页面");
            Z(d, "Page name", "页面名称");
            Z(d, "A page with this name already exists.", "已存在同名页面。");
            Z(d, "At least one page is required.", "至少需要一个页面。");
            Z(d, "Delete page \"{0}\"?", "删除页面“{0}”？");
            Z(d, "Choose programs", "选择程序");
            Z(d, "Programs and shortcuts|*.exe;*.lnk;*.bat;*.cmd|All files|*.*", "程序和快捷方式|*.exe;*.lnk;*.bat;*.cmd|所有文件|*.*");
            Z(d, "Program names separated by commas, for example: chrome, spotify. Leave empty to turn off.", "用逗号分隔的程序名，例如：chrome, spotify。留空表示关闭。");
            Z(d, "Programs for this page", "此页面的程序");
            Z(d, "No page named \"{0}\"", "没有名为“{0}”的页面");
            Z(d, "Program: not set", "程序：未设置");
            Z(d, "Media: {0}", "媒体：{0}");
            Z(d, "Shortcut: {0}", "快捷键：{0}");
            Z(d, "Command: {0}", "命令：{0}");
            Z(d, "Website: not set", "网站：未设置");
            Z(d, "Clock: {0}", "时钟：{0}");
            Z(d, "Open page: {0}", "打开页面：{0}");
            Z(d, "not set", "未设置");
            Z(d, "Display: {0}", "显示：{0}");
            Z(d, "connected", "已连接");
            Z(d, "Touch: {0}", "触摸：{0}");
            Z(d, "active", "已激活");
            Z(d, "not started", "未启动");
            Z(d, "Ran: {0}", "已执行：{0}");
            Z(d, "Error: {0}", "错误：{0}");
            Z(d, "Page: {0}", "页面：{0}");
            Z(d, "Administrator restart was cancelled", "已取消以管理员身份重启");
            Z(d, "Brightness control is not available on this display", "此显示器不支持亮度控制");
            Z(d, "1. General", "1. 常规");
            Z(d, "2. Action", "2. 动作");
            Z(d, "3. Look", "3. 外观");
            Z(d, "Type", "类型");
            Z(d, "Label", "标签");
            Z(d, "Width", "宽度");
            Z(d, "Align", "对齐");
            Z(d, "Path", "路径");
            Z(d, "Arguments", "参数");
            Z(d, "Hotkey", "快捷键");
            Z(d, "Url", "网址");
            Z(d, "TargetPage", "目标页面");
            Z(d, "ClockFormat", "时钟格式");
            Z(d, "Background", "背景");
            Z(d, "ForeColor", "文字颜色");
            Z(d, "AccentColor", "强调色");
            Z(d, "IconPath", "图标路径");
            Z(d, "What this item does when tapped.", "点击该项目时执行的操作。");
            Z(d, "Text shown on the item.", "项目上显示的文字。");
            Z(d, "Width in pixels. The whole bar is 2170 x 60.", "宽度（像素）。整条 Touch Bar 为 2170 × 60。");
            Z(d, "Left items start at the left edge, Right items are packed to the right edge.", "左侧项目从左边缘排列，右侧项目靠右边缘排列。");
            Z(d, "Program to start (type App).", "要启动的程序（类型 App）。");
            Z(d, "Command-line arguments for the program (type App).", "程序的命令行参数（类型 App）。");
            Z(d, "Media key to press (type Media).", "要按下的媒体键（类型 Media）。");
            Z(d, "Keyboard shortcut (type Hotkey). Examples: ctrl+shift+esc, win+d, alt+f4, ctrl+c", "键盘快捷键（类型 Hotkey）。示例：ctrl+shift+esc、win+d、alt+f4、ctrl+c");
            Z(d, "Command line run with cmd.exe /c (type Command).", "通过 cmd.exe /c 运行的命令（类型 Command）。");
            Z(d, "Address to open (type Url).", "要打开的地址（类型 Url）。");
            Z(d, "Name of the page to switch to (type Page).", "要切换到的页面名称（类型 Page）。");
            Z(d, ".NET date format for type Clock, e.g. HH:mm or ddd d MMM HH:mm", "Clock 类型的 .NET 日期格式，例如 HH:mm 或 ddd d MMM HH:mm");
            Z(d, "Image (png, jpg, bmp, ico) or program file used as the icon. Optional; App items use the program's own icon.", "用作图标的图片（png、jpg、bmp、ico）或程序文件。可选；App 项目会使用程序自身的图标。");
            Z(d, "Colour of the filled part of sliders and of the timeline.", "滑块已填充部分和进度条的颜色。");
            Z(d, "Show Edit page when typing, Media page when playing", "输入文字时显示“编辑”页，播放时显示“媒体”页");
            Z(d, "Slot", "槽位");
            Z(d, "Which clipboard history entry the item shows: 0 is the newest (type Clipboard).", "该项目显示哪一条剪贴板历史：0 为最新（类型 Clipboard）。");
            Z(d, "Battery", "电池");
            Z(d, "No battery", "无电池");
            Z(d, "Sleep", "睡眠");
            Z(d, "More", "更多");
            Z(d, "Calculator", "计算器");
            Z(d, "Clipboard", "剪贴板");
            Z(d, "Search", "搜索");
            Z(d, "Power", "电源");
            Z(d, "selection", "选中内容");
            Z(d, "clipboard", "剪贴板");
            Z(d, "Battery level", "电池电量");
            Z(d, "Clipboard entry", "剪贴板条目");
            Z(d, "Calculator key", "计算器按键");
            Z(d, "Calculator display (tap to copy)", "计算器显示屏（点击复制）");
            Z(d, "Search selection (Google)", "搜索选中内容（Google）");
            Z(d, "Search clipboard (Bing)", "搜索剪贴板（Bing）");
            Z(d, "Clear clipboard history", "清空剪贴板历史");
            Z(d, "Clipboard is empty", "剪贴板为空");
            Z(d, "Started with Windows: enabled", "随 Windows 启动：已开启");
            Z(d, "Started with Windows: disabled", "随 Windows 启动：已关闭");
            Z(d, "Failed to update auto-start", "更新开机自启设置失败");
            Z(d, "Still running in the notification area. Double-click its icon or launch the shortcut to reopen.",
                "仍在后台（通知区域）运行。双击托盘图标或再次打开快捷方式可重新显示窗口。");

            return d;
        }

        static void Z(Dictionary<string, string> d, string en, string zh)
        {
            d[en] = zh;
        }
    }

    [AttributeUsage(AttributeTargets.Property)]
    public class LocCategoryAttribute : CategoryAttribute
    {
        public LocCategoryAttribute(string english) : base(english) { }
        protected override string GetLocalizedString(string value) => Loc.T(value);
    }

    [AttributeUsage(AttributeTargets.Property)]
    public class LocDescriptionAttribute : DescriptionAttribute
    {
        readonly string _english;
        public LocDescriptionAttribute(string english) : base(english) { _english = english; }
        public override string Description => Loc.T(_english);
    }

    [AttributeUsage(AttributeTargets.Property)]
    public class LocNameAttribute : DisplayNameAttribute
    {
        readonly string _english;
        public LocNameAttribute(string english) : base(english) { _english = english; }
        public override string DisplayName => Loc.T(_english);
    }
}
