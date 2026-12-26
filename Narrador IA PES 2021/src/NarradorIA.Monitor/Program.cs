using System.Diagnostics;
using System.Text.Json;
using System.Text.Json.Serialization;

namespace NarradorIA.Monitor;

internal sealed record MonitorEvent(
    [property: JsonPropertyName("event")] string Event,
    [property: JsonPropertyName("timestamp_utc")] DateTimeOffset TimestampUtc,
    [property: JsonPropertyName("process_name")] string ProcessName,
    [property: JsonPropertyName("process_id")] int? ProcessId,
    [property: JsonPropertyName("executable_path")] string? ExecutablePath,
    [property: JsonPropertyName("message")] string Message);

internal sealed record Options(
    string ProcessName,
    int PollMilliseconds,
    string? EventLog,
    bool ExitAfterClose)
{
    public static Options Parse(string[] args)
    {
        var processName = "PES2021";
        var pollMilliseconds = 250;
        string? eventLog = null;
        var exitAfterClose = false;

        for (var index = 0; index < args.Length; index++)
        {
            switch (args[index])
            {
                case "--process-name" when index + 1 < args.Length:
                    processName = Path.GetFileNameWithoutExtension(args[++index]);
                    break;
                case "--poll-ms" when index + 1 < args.Length:
                    if (!int.TryParse(args[++index], out pollMilliseconds) || pollMilliseconds is < 50 or > 5000)
                    {
                        throw new ArgumentException("--poll-ms deve estar entre 50 e 5000.");
                    }
                    break;
                case "--event-log" when index + 1 < args.Length:
                    eventLog = Path.GetFullPath(args[++index]);
                    break;
                case "--exit-after-close":
                    exitAfterClose = true;
                    break;
                case "--help":
                case "-h":
                    PrintHelp();
                    Environment.Exit(0);
                    break;
                default:
                    throw new ArgumentException($"Argumento desconhecido: {args[index]}");
            }
        }

        if (string.IsNullOrWhiteSpace(processName))
        {
            throw new ArgumentException("O nome do processo não pode ficar vazio.");
        }

        return new Options(processName, pollMilliseconds, eventLog, exitAfterClose);
    }

    private static void PrintHelp()
    {
        Console.WriteLine("Narrador IA Monitor");
        Console.WriteLine("  --process-name NOME   Processo observado (padrão: PES2021)");
        Console.WriteLine("  --poll-ms N           Intervalo de leitura entre 50 e 5000 ms");
        Console.WriteLine("  --event-log CAMINHO   Também grava cada evento JSON em arquivo");
        Console.WriteLine("  --exit-after-close    Encerra após observar o jogo fechar");
    }
}

internal static class Program
{
    private static readonly JsonSerializerOptions JsonOptions = new()
    {
        WriteIndented = false,
        DefaultIgnoreCondition = JsonIgnoreCondition.Never
    };

    public static async Task<int> Main(string[] args)
    {
        Options options;
        try
        {
            options = Options.Parse(args);
        }
        catch (ArgumentException error)
        {
            Console.Error.WriteLine(error.Message);
            return 2;
        }

        using var cancellation = new CancellationTokenSource();
        Console.CancelKeyPress += (_, eventArgs) =>
        {
            eventArgs.Cancel = true;
            cancellation.Cancel();
        };

        await EmitAsync(new MonitorEvent(
            "monitor_started",
            DateTimeOffset.UtcNow,
            options.ProcessName,
            null,
            null,
            $"Aguardando {options.ProcessName}.exe"), options.EventLog);

        Process? observed = null;
        var observedAtLeastOnce = false;

        try
        {
            while (!cancellation.IsCancellationRequested)
            {
                if (observed is null)
                {
                    observed = FindProcess(options.ProcessName);
                    if (observed is not null)
                    {
                        observedAtLeastOnce = true;
                        await EmitAsync(new MonitorEvent(
                            "game_opened",
                            DateTimeOffset.UtcNow,
                            options.ProcessName,
                            observed.Id,
                            TryGetExecutablePath(observed),
                            "PES 2021 detectado"), options.EventLog);
                    }
                }
                else if (HasExited(observed))
                {
                    var processId = observed.Id;
                    observed.Dispose();
                    observed = null;
                    await EmitAsync(new MonitorEvent(
                        "game_closed",
                        DateTimeOffset.UtcNow,
                        options.ProcessName,
                        processId,
                        null,
                        "PES 2021 encerrado"), options.EventLog);

                    if (options.ExitAfterClose && observedAtLeastOnce)
                    {
                        return 0;
                    }
                }

                await Task.Delay(options.PollMilliseconds, cancellation.Token);
            }
        }
        catch (OperationCanceledException) when (cancellation.IsCancellationRequested)
        {
            // Encerramento solicitado pelo usuário ou pelo launcher.
        }
        finally
        {
            observed?.Dispose();
        }

        await EmitAsync(new MonitorEvent(
            "monitor_stopped",
            DateTimeOffset.UtcNow,
            options.ProcessName,
            null,
            null,
            "Monitor encerrado"), options.EventLog);
        return 0;
    }

    private static Process? FindProcess(string processName)
    {
        try
        {
            return Process.GetProcessesByName(processName)
                .OrderBy(process => process.StartTime)
                .FirstOrDefault();
        }
        catch (Exception error) when (error is InvalidOperationException or System.ComponentModel.Win32Exception)
        {
            return null;
        }
    }

    private static bool HasExited(Process process)
    {
        try
        {
            return process.HasExited;
        }
        catch (Exception error) when (error is InvalidOperationException or System.ComponentModel.Win32Exception)
        {
            return true;
        }
    }

    private static string? TryGetExecutablePath(Process process)
    {
        try
        {
            return process.MainModule?.FileName;
        }
        catch (Exception error) when (error is InvalidOperationException or System.ComponentModel.Win32Exception or NotSupportedException)
        {
            return null;
        }
    }

    private static async Task EmitAsync(MonitorEvent monitorEvent, string? eventLog)
    {
        var json = JsonSerializer.Serialize(monitorEvent, JsonOptions);
        Console.WriteLine(json);
        if (eventLog is null)
        {
            return;
        }

        var parent = Path.GetDirectoryName(eventLog);
        if (!string.IsNullOrEmpty(parent))
        {
            Directory.CreateDirectory(parent);
        }
        await File.AppendAllTextAsync(eventLog, json + Environment.NewLine);
    }
}
