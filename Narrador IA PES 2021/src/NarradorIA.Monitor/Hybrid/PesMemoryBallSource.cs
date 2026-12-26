using System.Diagnostics;
using System.Globalization;
using System.Runtime.InteropServices;

namespace NarradorIA.Monitor.Hybrid;

internal sealed class PesMemoryBallSource : IObservationSource, IDisposable
{
    private const uint ProcessVmRead = 0x0010;
    private const uint ProcessQueryInformation = 0x0400;
    private readonly string _processName;
    private readonly nuint _primaryAddress;
    private readonly nuint _mirrorAddress;
    private Process? _process;
    private IntPtr _handle;

    public PesMemoryBallSource(string processName, nuint primaryAddress, nuint mirrorAddress)
    {
        _processName = processName;
        _primaryAddress = primaryAddress;
        _mirrorAddress = mirrorAddress;
    }

    public ObservationSource Source => ObservationSource.Memory;

    public ValueTask<IReadOnlyList<Observation>> ReadAsync(CancellationToken cancellationToken)
    {
        cancellationToken.ThrowIfCancellationRequested();
        if (!EnsureConnected())
            return ValueTask.FromResult<IReadOnlyList<Observation>>([]);

        var primary = ReadVector(_primaryAddress);
        var mirror = ReadVector(_mirrorAddress);
        if (primary is null || mirror is null)
            return ValueTask.FromResult<IReadOnlyList<Observation>>([]);

        var difference = Math.Sqrt(
            Math.Pow(primary.Value.X - mirror.Value.X, 2) +
            Math.Pow(primary.Value.Y - mirror.Value.Y, 2) +
            Math.Pow(primary.Value.Z - mirror.Value.Z, 2));
        if (difference > 0.001 || !IsPlausible(primary.Value))
            return ValueTask.FromResult<IReadOnlyList<Observation>>([]);

        var value = FormattableString.Invariant($"{primary.Value.X:F4},{primary.Value.Y:F4},{primary.Value.Z:F4}");
        IReadOnlyDictionary<string, string> metadata = new Dictionary<string, string>
        {
            ["x"] = primary.Value.X.ToString("F4", CultureInfo.InvariantCulture),
            ["y"] = primary.Value.Y.ToString("F4", CultureInfo.InvariantCulture),
            ["z"] = primary.Value.Z.ToString("F4", CultureInfo.InvariantCulture),
            ["mirrorDifference"] = difference.ToString("F6", CultureInfo.InvariantCulture)
        };
        IReadOnlyList<Observation> observations =
        [
            new Observation(Source, "ball_position", value, 0.99, DateTimeOffset.UtcNow, metadata)
        ];
        return ValueTask.FromResult(observations);
    }

    private bool EnsureConnected()
    {
        if (_process is not null && !_process.HasExited && _handle != IntPtr.Zero)
            return true;
        Dispose();
        _process = Process.GetProcessesByName(_processName).FirstOrDefault();
        if (_process is null) return false;
        _handle = OpenProcess(ProcessVmRead | ProcessQueryInformation, false, _process.Id);
        return _handle != IntPtr.Zero;
    }

    private (float X, float Y, float Z)? ReadVector(nuint address)
    {
        var bytes = new byte[12];
        if (!ReadProcessMemory(_handle, address, bytes, (nuint)bytes.Length, out var read) || read != 12)
            return null;
        return (BitConverter.ToSingle(bytes, 0), BitConverter.ToSingle(bytes, 4), BitConverter.ToSingle(bytes, 8));
    }

    private static bool IsPlausible((float X, float Y, float Z) value) =>
        float.IsFinite(value.X) && float.IsFinite(value.Y) && float.IsFinite(value.Z) &&
        Math.Abs(value.X) <= 70 && value.Y is >= -0.5f and <= 30 && Math.Abs(value.Z) <= 110;

    public void Dispose()
    {
        if (_handle != IntPtr.Zero) CloseHandle(_handle);
        _handle = IntPtr.Zero;
        _process?.Dispose();
        _process = null;
    }

    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern IntPtr OpenProcess(uint access, bool inheritHandle, int processId);

    [DllImport("kernel32.dll", SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool ReadProcessMemory(IntPtr process, nuint address, byte[] buffer, nuint size, out nuint read);

    [DllImport("kernel32.dll")]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool CloseHandle(IntPtr handle);
}
