using System;
using System.Runtime.InteropServices;
using System.Threading;

namespace TouchBarStudio
{
    /// <summary>
    /// Listens for physical Fn key down/up events forwarded by AppleSPIKeyboard.sys
    /// to the DFR display driver. The driver exposes IOCTL_DFR_QUERY_FN_KEY on
    /// \\.\AppleDFR; each pending query completes with one byte (1 = Fn down, 0 = up).
    /// </summary>
    public sealed class FnKeyMonitor : IDisposable
    {
        const uint IOCTL_DFR_QUERY_FN_KEY = 0x80866010;
        const uint GENERIC_READ = 0x80000000;
        const uint FILE_SHARE_READ = 0x1;
        const uint FILE_SHARE_WRITE = 0x2;
        const uint OPEN_EXISTING = 3;
        static readonly IntPtr INVALID_HANDLE_VALUE = new IntPtr(-1);

        [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
        static extern IntPtr CreateFileW(string name, uint access, uint share, IntPtr security, uint disposition, uint flags, IntPtr template);

        [DllImport("kernel32.dll", SetLastError = true)]
        static extern bool DeviceIoControl(IntPtr handle, uint ioctl, IntPtr inBuffer, uint inSize, [Out] byte[] outBuffer, uint outSize, out uint returned, IntPtr overlapped);

        [DllImport("kernel32.dll", SetLastError = true)]
        static extern bool CloseHandle(IntPtr handle);

        public event Action<bool> FnChanged;

        Thread _thread;
        volatile bool _stop;
        bool _lastDown;

        public void Start()
        {
            if (_thread != null) return;
            _stop = false;
            _thread = new Thread(Loop) { IsBackground = true, Name = "TouchBarStudio.FnKeyMonitor" };
            _thread.Start();
        }

        void Loop()
        {
            while (!_stop)
            {
                IntPtr handle = CreateFileW(@"\\.\AppleDFR", GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE,
                    IntPtr.Zero, OPEN_EXISTING, 0, IntPtr.Zero);
                if (handle == INVALID_HANDLE_VALUE)
                {
                    Thread.Sleep(1500);
                    continue;
                }

                try
                {
                    while (!_stop)
                    {
                        byte[] buffer = new byte[1];
                        if (!DeviceIoControl(handle, IOCTL_DFR_QUERY_FN_KEY, IntPtr.Zero, 0,
                                buffer, 1, out uint returned, IntPtr.Zero))
                        {
                            break;
                        }
                        if (returned < 1) continue;

                        bool down = buffer[0] != 0;
                        if (down == _lastDown) continue;
                        _lastDown = down;
                        try { FnChanged?.Invoke(down); } catch { }
                    }
                }
                finally
                {
                    CloseHandle(handle);
                    // A cancelled query may be the only indication of a lost key-up.
                    if (_lastDown && !_stop)
                    {
                        _lastDown = false;
                        try { FnChanged?.Invoke(false); } catch { }
                    }
                }

                if (!_stop) Thread.Sleep(500);
            }
        }

        public void Dispose()
        {
            _stop = true;
        }
    }
}