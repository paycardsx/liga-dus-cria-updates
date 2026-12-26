using System.Diagnostics;
using System.Drawing;
using System.Drawing.Imaging;
using System.Runtime.InteropServices;
using System.Text;

internal readonly record struct HudOcrResult(string Zone, string Text);

internal sealed class HudOcrService : IDisposable
{
    private readonly string _workerPath;
    private readonly string _temporaryDirectory;
    private readonly Action<string> _log;
    private readonly object _sync = new();
    private Process? _worker;
    private int _sequence;
    private int _pending;
    private bool _disposed;
    private bool _availabilityLogged;

    public event Action<HudOcrResult>? Result;

    public HudOcrService(string projectRoot, Action<string> log)
    {
        _workerPath = Path.Combine(projectRoot, "tools", "hud_ocr_worker.ps1");
        _temporaryDirectory = Path.Combine(projectRoot, "tmp", "hud-ocr");
        _log = log;
        Directory.CreateDirectory(_temporaryDirectory);
    }

    public bool TryCapture(IntPtr window, string zone, RectangleF relativeRegion)
    {
        if (_disposed || window == IntPtr.Zero || Volatile.Read(ref _pending) >= 4) return false;
        if (!EnsureWorker() || !GetWindowRect(window, out var rect)) return false;

        var windowWidth = rect.Right - rect.Left;
        var windowHeight = rect.Bottom - rect.Top;
        if (windowWidth < 100 || windowHeight < 100) return false;

        var x = Math.Clamp((int)(windowWidth * relativeRegion.X), 0, windowWidth - 1);
        var y = Math.Clamp((int)(windowHeight * relativeRegion.Y), 0, windowHeight - 1);
        var width = Math.Clamp((int)(windowWidth * relativeRegion.Width), 1, windowWidth - x);
        var height = Math.Clamp((int)(windowHeight * relativeRegion.Height), 1, windowHeight - y);
        var request = Interlocked.Increment(ref _sequence).ToString();
        var path = Path.Combine(_temporaryDirectory, $"hud-{Environment.ProcessId}-{request}-{zone}.jpg");

        // PES em tela cheia é desenhado pela GPU e pode devolver uma superfície
        // vazia para GetWindowDC. A área já exibida no monitor é a fonte certa
        // para o HUD, como nos testes de calibração dos nomes dos jogadores.
        if (!CaptureRegion(rect.Left + x, rect.Top + y, width, height, path)) return false;
        try
        {
            lock (_sync)
            {
                if (_worker is null || _worker.HasExited)
                {
                    File.Delete(path);
                    return false;
                }
                _worker.StandardInput.WriteLine($"{request}\t{zone}\t{path}");
                _worker.StandardInput.Flush();
                Interlocked.Increment(ref _pending);
            }
            return true;
        }
        catch (Exception error)
        {
            try { File.Delete(path); } catch { }
            _log($"Leitor do HUD precisou reiniciar: {error.Message}");
            StopWorker();
            return false;
        }
    }

    private bool EnsureWorker()
    {
        lock (_sync)
        {
            if (_worker is { HasExited: false }) return true;
            if (!File.Exists(_workerPath))
            {
                if (!_availabilityLogged)
                {
                    _availabilityLogged = true;
                    _log("Leitor visual de nomes não encontrado; a narração continuará sem identificar jogadores.");
                }
                return false;
            }

            try
            {
                var start = new ProcessStartInfo("powershell.exe")
                {
                    UseShellExecute = false,
                    CreateNoWindow = true,
                    WindowStyle = ProcessWindowStyle.Hidden,
                    RedirectStandardInput = true,
                    RedirectStandardOutput = true,
                    RedirectStandardError = true,
                    StandardInputEncoding = new UTF8Encoding(false),
                    StandardOutputEncoding = new UTF8Encoding(false),
                    StandardErrorEncoding = new UTF8Encoding(false)
                };
                start.ArgumentList.Add("-NoProfile");
                start.ArgumentList.Add("-ExecutionPolicy");
                start.ArgumentList.Add("Bypass");
                start.ArgumentList.Add("-File");
                start.ArgumentList.Add(_workerPath);

                _worker = new Process { StartInfo = start, EnableRaisingEvents = true };
                _worker.OutputDataReceived += OnOutput;
                _worker.ErrorDataReceived += (_, args) =>
                {
                    if (!string.IsNullOrWhiteSpace(args.Data)) _log($"OCR do HUD: {args.Data}");
                };
                _worker.Exited += (_, _) => Interlocked.Exchange(ref _pending, 0);
                _worker.Start();
                _worker.BeginOutputReadLine();
                _worker.BeginErrorReadLine();
                if (!_availabilityLogged)
                {
                    _availabilityLogged = true;
                    _log("Leitor visual do HUD iniciado: nomes dos jogadores serão associados às jogadas confirmadas.");
                }
                return true;
            }
            catch (Exception error)
            {
                if (!_availabilityLogged)
                {
                    _availabilityLogged = true;
                    _log($"OCR do Windows indisponível: {error.Message}");
                }
                StopWorker();
                return false;
            }
        }
    }

    private void OnOutput(object sender, DataReceivedEventArgs args)
    {
        if (string.IsNullOrWhiteSpace(args.Data)) return;
        Interlocked.Decrement(ref _pending);
        var parts = args.Data.Split('\t', 4);
        if (parts.Length != 4) return;
        string decoded;
        try { decoded = Encoding.UTF8.GetString(Convert.FromBase64String(parts[3])); }
        catch { return; }
        if (parts[0] == "OCR") Result?.Invoke(new HudOcrResult(parts[2], decoded));
        else if (parts[0] == "ERR") _log($"Uma leitura do HUD foi ignorada: {decoded}");
    }

    private static bool CaptureRegion(int screenX, int screenY, int width, int height, string path)
    {
        using var bitmap = new Bitmap(width, height, PixelFormat.Format24bppRgb);
        using var graphics = Graphics.FromImage(bitmap);
        try
        {
            graphics.CopyFromScreen(screenX, screenY, 0, 0, new Size(width, height), CopyPixelOperation.SourceCopy);
        }
        catch (ExternalException)
        {
            return false;
        }
        bitmap.Save(path, ImageFormat.Jpeg);
        return true;
    }

    private void StopWorker()
    {
        lock (_sync)
        {
            if (_worker is null) return;
            try { _worker.StandardInput.Close(); } catch { }
            try { if (!_worker.HasExited) _worker.Kill(true); } catch { }
            try { _worker.Dispose(); } catch { }
            _worker = null;
            Interlocked.Exchange(ref _pending, 0);
        }
    }

    public void Dispose()
    {
        if (_disposed) return;
        _disposed = true;
        StopWorker();
        try
        {
            foreach (var path in Directory.EnumerateFiles(_temporaryDirectory, $"hud-{Environment.ProcessId}-*.jpg"))
                File.Delete(path);
        }
        catch { }
    }

    [DllImport("user32.dll")]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool GetWindowRect(IntPtr window, out WindowRect rect);
    [StructLayout(LayoutKind.Sequential)]
    private struct WindowRect { public int Left; public int Top; public int Right; public int Bottom; }
}
