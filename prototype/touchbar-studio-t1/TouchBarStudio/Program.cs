using System;
using System.Threading;
using System.Windows.Forms;

namespace TouchBarStudio
{
    static class Program
    {
        const string SingleInstanceMutex = "TouchBarStudio.SingleInstance";
        const string ShowEditorEvent = "TouchBarStudio.ShowEditor";

        [STAThread]
        static void Main(string[] args)
        {
            // Single instance. A freshly restarted (elevated) copy waits a few seconds for the old one to exit.
            // A second normal launch signals the running instance to show its editor window instead of
            // silently exiting (the window may be hidden in the notification area).
            using (var mutex = new Mutex(false, SingleInstanceMutex))
            {
                bool takeover = Array.IndexOf(args, "--takeover") >= 0;
                bool owned;
                try
                {
                    owned = mutex.WaitOne(takeover ? TimeSpan.FromSeconds(5) : TimeSpan.FromMilliseconds(300), false);
                }
                catch (AbandonedMutexException)
                {
                    owned = true;
                }

                if (!owned)
                {
                    try
                    {
                        using (var showEvent = EventWaitHandle.OpenExisting(ShowEditorEvent))
                        {
                            showEvent.Set();
                        }
                    }
                    catch
                    {
                    }
                    return;
                }

                Application.SetHighDpiMode(HighDpiMode.SystemAware);
                Application.EnableVisualStyles();
                Application.SetCompatibleTextRenderingDefault(false);

                Loc.Set("auto");
                bool hidden = Array.IndexOf(args, "--hidden") >= 0;
                using (var showEvent = new EventWaitHandle(false, EventResetMode.AutoReset, ShowEditorEvent))
                {
                    var form = new MainForm(hidden);
                    var listener = new Thread(() =>
                    {
                        while (true)
                        {
                            try
                            {
                                showEvent.WaitOne();
                            }
                            catch
                            {
                                break;
                            }
                            if (form.IsDisposed)
                            {
                                break;
                            }
                            try
                            {
                                form.BeginInvoke(new Action(form.ShowEditor));
                            }
                            catch
                            {
                            }
                        }
                    })
                    { IsBackground = true, Name = "TouchBarStudio.ShowEditorListener" };
                    listener.Start();
                    Application.Run(form);
                }

                mutex.ReleaseMutex();
            }
        }
    }
}