using System;
using System.Linq;
using System.IO;
using Microsoft.Win32;

namespace TouchBarStudio
{
    public partial class MainForm
    {
        // Do not run the production constructor, start services or open any devices.
        MainForm() { Theme.Init(); EnsureFnPage(); }

        static void Check(bool ok, string name)
        {
            if (!ok) throw new Exception(name);
            Console.WriteLine("PASS " + name);
        }

        [STAThread]
        public static void Main()
        {
            CheckHotkeys();
            var file = AppConfig.FilePath;
            if (!Path.GetFullPath(file).StartsWith(AppContext.BaseDirectory)) throw new Exception("unsafe path");
            Directory.CreateDirectory(AppConfig.Dir);
            foreach (var bad in new[] { "{", """{"Pages":[null]}""", """{"Pages":[{"Items":null}]}""",
                """{"Pages":[{"Items":[null]}]}""" })
            {
                File.WriteAllText(file, bad);
                var cfg = AppConfig.Load();
                cfg.Save();
                Check(cfg.RecoveryNotice != null && Directory.GetFiles(AppConfig.Dir, "*.invalid-*")
                    .Any(f => File.ReadAllText(f) == bad), "preserve invalid " + bad);
            }
            var c = AppConfig.Load();
            c.TouchBarBrightness = 73;
            c.Save();
            c.TouchBarBrightness = 100;
            c.Save();
            File.WriteAllText(file, "{");
            Check(AppConfig.Load().TouchBarBrightness == 73, "restore previous version");
            using (File.Open(file, FileMode.Open, FileAccess.ReadWrite, FileShare.None))
                AppConfig.Load().Save();
            Check(AppConfig.Load().TouchBarBrightness == 73, "locked file preserved");
            using var form = new MainForm();
            form.RunChecks();
        }

        static void CheckHotkeys()
        {
            void Expect(string combo, params (int vk, int scan, int flags)[] expected)
            {
                Actions.Events.Clear();
                Actions.Run(new BarItem { Type = ItemType.Hotkey, Hotkey = combo });
                Check(Actions.Events.SequenceEqual(expected), combo + " " + string.Join(", ", Actions.Events));
            }

            foreach (var (name, vk, scan) in new[]
            {
                ("del", 0x2E, 0x53), ("delete", 0x2E, 0x53), ("insert", 0x2D, 0x52),
                ("home", 0x24, 0x47), ("end", 0x23, 0x4F), ("pageup", 0x21, 0x49),
                ("pagedown", 0x22, 0x51), ("left", 0x25, 0x4B), ("up", 0x26, 0x48),
                ("right", 0x27, 0x4D), ("down", 0x28, 0x50), ("printscreen", 0x2C, 0x37),
                ("prtsc", 0x2C, 0x37)
            })
                Expect(name, (vk, scan, 1), (vk, scan, 3));

            Expect("Ctrl+Shift+Del", (17, 29, 0), (16, 42, 0), (46, 83, 1), (46, 83, 3),
                (16, 42, 2), (17, 29, 2));
            Expect("win+left", (91, 91, 1), (37, 75, 1), (37, 75, 3), (91, 91, 3));
            Expect("alt+enter", (18, 56, 0), (13, 28, 0), (13, 28, 2), (18, 56, 2));
            Expect("esc", (27, 1, 0), (27, 1, 2));
            Expect("f1", (112, 59, 0), (112, 59, 2));
            Expect("backspace", (8, 14, 0), (8, 14, 2));
        }

        void RunChecks()
        {
            var system = _cfg.Pages.First(p => p.Name == "System");
            SelectPage(system);
            var tile = _tiles.First(t => t.Item.Type == ItemType.TouchBarBrightness);
            int x = tile.Rect.Left + tile.Rect.Width / 5;
            PressAt(x);
            ApplyFnState(true);
            ReleaseAt(x);
            ApplyFnState(false);
            Check(_drag == -1 && _page == system && AppConfig.Load().TouchBarBrightness == 20, "drag + Fn");
            _fnPage.Name = "Renamed";
            ApplyFnState(true);
            Check(!_fnHeld && _page == system, "renamed Fn");
            var replacement = new BarPage { Name = "Fn" };
            _cfg.Pages.Add(replacement);
            ApplyFnState(true);
            Check(_page == replacement, "new Fn binding");
            OnPowerModeChanged(null, new PowerModeChangedEventArgs(PowerModes.Suspend));
            Check(!_fnHeld && _page == system, "suspend releases Fn");
            _cfg.Pages.Remove(replacement);
            replacement = new BarPage { Name = "fn" };
            _cfg.Pages.Add(replacement);
            ApplyFnState(true);
            Check(_page == replacement, "delete and recreate Fn");
            var cache = typeof(DfrDevice).GetField("_hasLast", System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Instance);
            cache.SetValue(_device, true);
            OnPowerModeChanged(null, new PowerModeChangedEventArgs(PowerModes.Resume));
            Check(!_fnHeld && _page == system && _resumeRedraws == 3 && !(bool)cache.GetValue(_device), "resume resets Fn and frame cache");
            _renderer.Dispose();
        }
    }
}
