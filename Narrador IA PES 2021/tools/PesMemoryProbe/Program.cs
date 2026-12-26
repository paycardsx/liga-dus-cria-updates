using System.Diagnostics;
using System.Runtime.InteropServices;
using System.IO.Compression;
using System.Text.Json;

const uint ProcessQueryInformation = 0x0400;
const uint ProcessVmRead = 0x0010;
const uint MemCommit = 0x1000;
const uint MemPrivate = 0x20000;
const uint PageGuard = 0x100;
const uint PageNoAccess = 0x01;
const ulong BallPrimaryRegionOffset = 0x95B4;
const ulong BallMirrorRegionOffset = 0xBF20;

if (args.Length == 0 || args[0] is "-h" or "--help")
{
    Console.WriteLine("PesMemoryProbe map --process PES2021 --output arquivo.json");
    Console.WriteLine("PesMemoryProbe find-ball-layout --process PES2021 --output candidatos.json");
    return;
}

var processName = "PES2021";
var output = Path.GetFullPath("pes-memory-map.json");
string? before = null;
string? after = null;
string? addresses = null;
for (var index = 1; index < args.Length; index++)
{
    if (args[index] == "--process" && index + 1 < args.Length)
        processName = Path.GetFileNameWithoutExtension(args[++index]);
    else if (args[index] == "--output" && index + 1 < args.Length)
        output = Path.GetFullPath(args[++index]);
    else if (args[index] == "--before" && index + 1 < args.Length)
        before = Path.GetFullPath(args[++index]);
    else if (args[index] == "--after" && index + 1 < args.Length)
        after = Path.GetFullPath(args[++index]);
    else if (args[index] == "--addresses" && index + 1 < args.Length)
        addresses = args[++index];
}

if (args[0].Equals("diff", StringComparison.OrdinalIgnoreCase))
{
    if (before is null || after is null)
        throw new ArgumentException("diff requer --before e --after.");
    CompareSnapshots(before, after, output);
    return;
}

var process = Process.GetProcessesByName(processName).FirstOrDefault()
    ?? throw new InvalidOperationException($"Processo {processName} não encontrado.");
var handle = OpenProcess(ProcessQueryInformation | ProcessVmRead, false, process.Id);
if (handle == IntPtr.Zero)
    throw new InvalidOperationException($"OpenProcess falhou: {Marshal.GetLastWin32Error()}");

try
{
    if (args[0].Equals("find-ball-layout", StringComparison.OrdinalIgnoreCase))
    {
        var candidates = new List<object>();
        ulong current = 0;
        while (current < 0x00007FFFFFFFFFFF)
        {
            var query = VirtualQueryEx(handle, (IntPtr)current, out var memory,
                (nuint)Marshal.SizeOf<MEMORY_BASIC_INFORMATION64>());
            if (query == 0 || memory.RegionSize == 0) break;
            var readable = memory.State == MemCommit && memory.Type == MemPrivate &&
                           (memory.Protect & (PageGuard | PageNoAccess)) == 0;
            if (readable && memory.RegionSize >= BallMirrorRegionOffset + 12)
            {
                var primaryAddress = memory.BaseAddress + BallPrimaryRegionOffset;
                var mirrorAddress = memory.BaseAddress + BallMirrorRegionOffset;
                var primary = ReadVectorAt(handle, primaryAddress);
                var mirror = ReadVectorAt(handle, mirrorAddress);
                if (primary is not null && mirror is not null &&
                    PlausibleBall(primary.Value) && PlausibleBall(mirror.Value))
                {
                    var distance = VectorDistance(primary.Value, mirror.Value);
                    if (distance <= 0.002)
                    {
                        candidates.Add(new
                        {
                            region_base = $"0x{memory.BaseAddress:X}",
                            region_size = memory.RegionSize,
                            primary_address = $"0x{primaryAddress:X}",
                            mirror_address = $"0x{mirrorAddress:X}",
                            vector = new[] { primary.Value.X, primary.Value.Y, primary.Value.Z },
                            mirror_difference = distance
                        });
                    }
                }
            }
            var next = memory.BaseAddress + memory.RegionSize;
            if (next <= current) break;
            current = next;
        }
        var json = JsonSerializer.Serialize(new
        {
            timestamp_utc = DateTimeOffset.UtcNow,
            process_id = process.Id,
            candidate_count = candidates.Count,
            candidates
        }, new JsonSerializerOptions { WriteIndented = true });
        Directory.CreateDirectory(Path.GetDirectoryName(output)!);
        File.WriteAllText(output, json);
        Console.WriteLine(json);
        return;
    }

    if (args[0].Equals("read", StringComparison.OrdinalIgnoreCase))
    {
        if (string.IsNullOrWhiteSpace(addresses)) throw new ArgumentException("read requer --addresses.");
        var readings = new List<object>();
        foreach (var token in addresses.Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries))
        {
            var cleaned = token.StartsWith("0x", StringComparison.OrdinalIgnoreCase) ? token[2..] : token;
            var targetAddress = Convert.ToUInt64(cleaned, 16);
            var buffer = new byte[32];
            if (!ReadProcessMemory(handle, (IntPtr)targetAddress, buffer, (nuint)buffer.Length, out var bytesRead) || bytesRead < 16)
                continue;
            readings.Add(new
            {
                address = $"0x{targetAddress:X}",
                floats = Enumerable.Range(0, 8).Select(index => BitConverter.ToSingle(buffer, index * 4)).ToArray(),
                timestamp_utc = DateTimeOffset.UtcNow
            });
        }
        var json = JsonSerializer.Serialize(readings, new JsonSerializerOptions { WriteIndented = true });
        if (output.EndsWith(".json", StringComparison.OrdinalIgnoreCase))
        {
            Directory.CreateDirectory(Path.GetDirectoryName(output)!);
            File.WriteAllText(output, json);
        }
        Console.WriteLine(json);
        return;
    }

    if (args[0].Equals("snapshot", StringComparison.OrdinalIgnoreCase))
    {
        Directory.CreateDirectory(Path.GetDirectoryName(output)!);
        using var file = File.Create(output);
        using var gzip = new GZipStream(file, CompressionLevel.Fastest);
        using var writer = new BinaryWriter(gzip);
        writer.Write(0x5045534D); // PESM
        writer.Write(1);
        writer.Write(process.Id);
        writer.Write(DateTimeOffset.UtcNow.ToUnixTimeMilliseconds());
        ulong current = 0;
        var savedRegions = 0;
        ulong savedBytes = 0;
        while (current < 0x00007FFFFFFFFFFF)
        {
            var query = VirtualQueryEx(handle, (IntPtr)current, out var memory,
                (nuint)Marshal.SizeOf<MEMORY_BASIC_INFORMATION64>());
            if (query == 0 || memory.RegionSize == 0) break;
            var readable = memory.State == MemCommit && memory.Type == MemPrivate &&
                           (memory.Protect & (PageGuard | PageNoAccess)) == 0;
            if (readable && memory.RegionSize <= int.MaxValue)
            {
                var buffer = new byte[(int)memory.RegionSize];
                if (ReadProcessMemory(handle, (IntPtr)memory.BaseAddress, buffer,
                        (nuint)buffer.Length, out var bytesRead) && bytesRead > 0)
                {
                    writer.Write(memory.BaseAddress);
                    writer.Write((int)bytesRead);
                    writer.Write(buffer, 0, (int)bytesRead);
                    savedRegions++;
                    savedBytes += (ulong)bytesRead;
                }
            }
            var next = memory.BaseAddress + memory.RegionSize;
            if (next <= current) break;
            current = next;
        }
        writer.Write(ulong.MaxValue);
        writer.Write(0);
        Console.WriteLine($"SNAPSHOT_OK pid={process.Id} regions={savedRegions} bytes={savedBytes} output={output}");
        return;
    }

    var regions = new List<object>();
    ulong address = 0;
    ulong readablePrivateBytes = 0;
    while (address < 0x00007FFFFFFFFFFF)
    {
        var result = VirtualQueryEx(handle, (IntPtr)address, out var info,
            (nuint)Marshal.SizeOf<MEMORY_BASIC_INFORMATION64>());
        if (result == 0 || info.RegionSize == 0)
            break;

        var readable = info.State == MemCommit &&
                       info.Type == MemPrivate &&
                       (info.Protect & (PageGuard | PageNoAccess)) == 0;
        if (readable)
        {
            readablePrivateBytes += info.RegionSize;
            regions.Add(new
            {
                base_address = $"0x{info.BaseAddress:X}",
                size = info.RegionSize,
                protect = $"0x{info.Protect:X}",
                type = $"0x{info.Type:X}"
            });
        }
        var next = info.BaseAddress + info.RegionSize;
        if (next <= address) break;
        address = next;
    }

    Directory.CreateDirectory(Path.GetDirectoryName(output)!);
    File.WriteAllText(output, JsonSerializer.Serialize(new
    {
        timestamp_utc = DateTimeOffset.UtcNow,
        process_id = process.Id,
        process_name = process.ProcessName,
        readable_private_bytes = readablePrivateBytes,
        region_count = regions.Count,
        regions
    }, new JsonSerializerOptions { WriteIndented = true }));
    Console.WriteLine($"MAP_OK pid={process.Id} regions={regions.Count} bytes={readablePrivateBytes} output={output}");
}
finally
{
    CloseHandle(handle);
}

[DllImport("kernel32.dll", SetLastError = true)]
static extern IntPtr OpenProcess(uint access, bool inheritHandle, int processId);

[DllImport("kernel32.dll", SetLastError = true)]
static extern nuint VirtualQueryEx(IntPtr process, IntPtr address,
    out MEMORY_BASIC_INFORMATION64 buffer, nuint length);

[DllImport("kernel32.dll", SetLastError = true)]
[return: MarshalAs(UnmanagedType.Bool)]
static extern bool ReadProcessMemory(IntPtr process, IntPtr address, byte[] buffer,
    nuint size, out nuint bytesRead);

[DllImport("kernel32.dll")]
[return: MarshalAs(UnmanagedType.Bool)]
static extern bool CloseHandle(IntPtr handle);

static void CompareSnapshots(string before, string after, string output)
{
    using var first = OpenSnapshot(before);
    using var second = OpenSnapshot(after);
    var a = ReadRegion(first);
    var b = ReadRegion(second);
    var regions = new List<object>();
    long comparedBytes = 0;
    long changedFloats = 0;
    long changedVectors = 0;
    var candidateAddresses = new List<ulong>();
    while (a is not null && b is not null)
    {
        if (a.Value.Address < b.Value.Address) { a = ReadRegion(first); continue; }
        if (b.Value.Address < a.Value.Address) { b = ReadRegion(second); continue; }
        var length = Math.Min(a.Value.Data.Length, b.Value.Data.Length);
        long regionFloats = 0;
        long regionVectors = 0;
        var samples = new List<object>();
        for (var offset = 0; offset + 12 <= length; offset += 4)
        {
            var ax = BitConverter.ToSingle(a.Value.Data, offset);
            var ay = BitConverter.ToSingle(a.Value.Data, offset + 4);
            var az = BitConverter.ToSingle(a.Value.Data, offset + 8);
            var bx = BitConverter.ToSingle(b.Value.Data, offset);
            var by = BitConverter.ToSingle(b.Value.Data, offset + 4);
            var bz = BitConverter.ToSingle(b.Value.Data, offset + 8);
            if (!FinitePlausible(ax, ay, az) || !FinitePlausible(bx, by, bz)) continue;
            var dx = bx - ax; var dy = by - ay; var dz = bz - az;
            var distance = Math.Sqrt(dx * dx + dy * dy + dz * dz);
            if (distance is < 0.005 or > 500) continue;
            regionVectors++;
            candidateAddresses.Add(a.Value.Address + (ulong)offset);
            if (samples.Count < 12)
                samples.Add(new { address = $"0x{a.Value.Address + (ulong)offset:X}", before = new[] { ax, ay, az }, after = new[] { bx, by, bz }, delta = distance });
        }
        for (var offset = 0; offset + 4 <= length; offset += 4)
        {
            var av = BitConverter.ToSingle(a.Value.Data, offset);
            var bv = BitConverter.ToSingle(b.Value.Data, offset);
            if (float.IsFinite(av) && float.IsFinite(bv) && Math.Abs(bv - av) >= 0.005f) regionFloats++;
        }
        if (regionVectors > 0)
            regions.Add(new { base_address = $"0x{a.Value.Address:X}", size = length, changed_floats = regionFloats, coordinate_candidates = regionVectors, samples });
        comparedBytes += length;
        changedFloats += regionFloats;
        changedVectors += regionVectors;
        a = ReadRegion(first); b = ReadRegion(second);
    }
    var ordered = regions.OrderByDescending(item => (long)item.GetType().GetProperty("coordinate_candidates")!.GetValue(item)!).ToArray();
    Directory.CreateDirectory(Path.GetDirectoryName(output)!);
    File.WriteAllText(output, JsonSerializer.Serialize(new { before, after, compared_bytes = comparedBytes, changed_floats = changedFloats, coordinate_candidates = changedVectors, top_regions = ordered }, new JsonSerializerOptions { WriteIndented = true }));
    using (var candidateFile = new GZipStream(File.Create(output + ".candidates.gz"), CompressionLevel.Fastest))
    using (var candidateWriter = new BinaryWriter(candidateFile))
    {
        candidateWriter.Write(candidateAddresses.Count);
        foreach (var address in candidateAddresses) candidateWriter.Write(address);
    }
    Console.WriteLine($"DIFF_OK bytes={comparedBytes} floats={changedFloats} vectors={changedVectors} regions={regions.Count} output={output}");
}

static bool FinitePlausible(float x, float y, float z) =>
    float.IsFinite(x) && float.IsFinite(y) && float.IsFinite(z) &&
    Math.Abs(x) <= 10000 && Math.Abs(y) <= 10000 && Math.Abs(z) <= 10000 &&
    (Math.Abs(x) + Math.Abs(y) + Math.Abs(z)) > 0.001;

static (float X, float Y, float Z)? ReadVectorAt(IntPtr handle, ulong address)
{
    var bytes = new byte[12];
    if (!ReadProcessMemory(handle, (IntPtr)address, bytes, (nuint)bytes.Length, out var read) || read != 12)
        return null;
    return (BitConverter.ToSingle(bytes, 0), BitConverter.ToSingle(bytes, 4), BitConverter.ToSingle(bytes, 8));
}

static bool PlausibleBall((float X, float Y, float Z) value) =>
    float.IsFinite(value.X) && float.IsFinite(value.Y) && float.IsFinite(value.Z) &&
    Math.Abs(value.X) <= 70 && value.Y is >= -0.5f and <= 30 && Math.Abs(value.Z) <= 110 &&
    (Math.Abs(value.X) + Math.Abs(value.Y) + Math.Abs(value.Z)) > 0.001;

static double VectorDistance((float X, float Y, float Z) a, (float X, float Y, float Z) b) =>
    Math.Sqrt(Math.Pow(a.X - b.X, 2) + Math.Pow(a.Y - b.Y, 2) + Math.Pow(a.Z - b.Z, 2));

static BinaryReader OpenSnapshot(string path)
{
    var reader = new BinaryReader(new GZipStream(File.OpenRead(path), CompressionMode.Decompress));
    if (reader.ReadInt32() != 0x5045534D) throw new InvalidDataException("Snapshot inválido.");
    _ = reader.ReadInt32(); _ = reader.ReadInt32(); _ = reader.ReadInt64();
    return reader;
}

static (ulong Address, byte[] Data)? ReadRegion(BinaryReader reader)
{
    var address = reader.ReadUInt64();
    var length = reader.ReadInt32();
    if (address == ulong.MaxValue) return null;
    return (address, reader.ReadBytes(length));
}

[StructLayout(LayoutKind.Sequential)]
struct MEMORY_BASIC_INFORMATION64
{
    public ulong BaseAddress;
    public ulong AllocationBase;
    public uint AllocationProtect;
    public uint PartitionId;
    public ulong RegionSize;
    public uint State;
    public uint Protect;
    public uint Type;
}
