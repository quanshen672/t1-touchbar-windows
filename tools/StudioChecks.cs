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
