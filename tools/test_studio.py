"""Windows offline application regression tests. Only the disposable copy is instrumented."""
from pathlib import Path
import tempfile
import shutil
import subprocess

src = Path(__file__).resolve().parents[1] / "prototype" / "touchbar-studio-t1"
with tempfile.TemporaryDirectory() as tmp:
    dst = Path(tmp) / "src"
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("bin", "obj", ".vs"))
    app = dst / "TouchBarStudio"

    def replace(name, before, after):
        path = app / name
        data = path.read_text(encoding="utf-8-sig")
        if data.count(before) != 1:
            raise RuntimeError("Test isolation failed: " + before)
        path.write_text(data.replace(before, after), encoding="utf-8")

    replace("Config.cs", "Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData)", "AppContext.BaseDirectory")
    replace("TouchBarStudio.csproj", "<OutputType>WinExe", "<StartupObject>TouchBarStudio.MainForm</StartupObject><OutputType>Exe")
    replace("MainForm.cs", "public class MainForm : Form", "public partial class MainForm : Form")
    replace("MainForm.cs", "void TryConnect()", "void TryConnect() {} void UnusedConnect()")
    replace("MainForm.cs", "void OnUi(Action action)", "void OnUi(Action action) => action(); void UnusedUi(Action action)")
    # Capture the final native arguments without sending keys to the active window.
    replace("Actions.cs", '''[DllImport("user32.dll")]
        static extern void keybd_event(byte vk, byte scan, uint flags, UIntPtr extra);''',
            '''internal static readonly List<(int, int, int)> Events = new();
        static void keybd_event(byte vk, byte scan, uint flags, UIntPtr extra)
            => Events.Add((vk, scan, (int)flags));''')
    shutil.copyfile(Path(__file__).with_name("StudioChecks.cs"), app / "StudioChecks.cs")
    def run(args):
        result = subprocess.run(args, cwd=app, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        print(result.stdout.decode("utf-8", "replace"))
        result.check_returncode()

    run(["dotnet", "build", "-c", "Release", "-p:NuGetAudit=false"])
    run(["dotnet", str(next((app / "bin" / "Release").glob("*/TouchBarStudio.dll")))])
