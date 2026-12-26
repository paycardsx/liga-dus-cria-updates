using System.Collections.Concurrent;
using System.Diagnostics;
using System.Net.Http.Headers;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using NAudio.Wave;

internal sealed class NeuralVoiceService : IDisposable
{
    private const string EdgeVoice = "pt-BR-AntonioNeural";
    private const string OpenAiVoice = "cedar";
    private readonly BlockingCollection<SpeechRequest> _queue = new(4);
    private readonly CancellationTokenSource _shutdown = new();
    private readonly HttpClient _http = new() { Timeout = TimeSpan.FromSeconds(20) };
    private readonly Action<string> _log;
    private readonly string _cacheDirectory;
    private readonly string? _python;
    private readonly string? _openAiKey;
    private readonly Task _worker;
    private readonly object _playbackLock = new();
    private WaveOutEvent? _activeOutput;
    private CancellationTokenSource? _activeGeneration;
    private bool _firstPlaybackLogged;
    private DateTimeOffset _neuralUnavailableUntil = DateTimeOffset.MinValue;

    public NeuralVoiceService(Action<string> log)
    {
        _log = log;
        var root = FindProjectRoot();
        _cacheDirectory = Path.Combine(root, "voice-cache");
        Directory.CreateDirectory(_cacheDirectory);
        var python = Path.Combine(root, ".voice-runtime", "Scripts", "python.exe");
        _python = File.Exists(python) ? python : null;
        _openAiKey = Environment.GetEnvironmentVariable("OPENAI_API_KEY");
        Mode = !string.IsNullOrWhiteSpace(_openAiKey)
            ? "OpenAI neural — Cedar"
            : _python is not null
                ? "Neural brasileira — Antônio"
                : "Microsoft Maria — emergência";
        _worker = Task.Run(ProcessQueueAsync);
        _log($"Voz selecionada: {Mode}.");
    }

    public string Mode { get; }

    public void Speak(string text, bool urgent = false)
    {
        if (string.IsNullOrWhiteSpace(text) || _queue.IsAddingCompleted) return;
        if (urgent)
        {
            while (_queue.TryTake(out _)) { }
            lock (_playbackLock)
            {
                _activeGeneration?.Cancel();
                _activeOutput?.Stop();
            }
        }
        var request = new SpeechRequest(text, urgent);
        if (!_queue.TryAdd(request))
        {
            _queue.TryTake(out _);
            _queue.TryAdd(request);
        }
    }

    // Reação curtíssima e local: começa sem depender da geração neural ou da
    // internet. A continuação detalhada continua sendo gerada na fila normal.
    public void SpeakImmediate(string text)
    {
        if (string.IsNullOrWhiteSpace(text) || _shutdown.IsCancellationRequested) return;
        _ = Task.Run(() =>
        {
            try { SpeakWithWindows(text); }
            catch { }
        });
    }

    private async Task ProcessQueueAsync()
    {
        try
        {
            foreach (var request in _queue.GetConsumingEnumerable(_shutdown.Token))
            {
                using var generation = CancellationTokenSource.CreateLinkedTokenSource(_shutdown.Token);
                lock (_playbackLock) _activeGeneration = generation;
                try
                {
                    if (DateTimeOffset.UtcNow < _neuralUnavailableUntil)
                    {
                        SpeakWithWindows(request.Text);
                        continue;
                    }
                    var audio = await GetAudioAsync(request.Text, generation.Token);
                    if (audio is not null)
                    {
                        PlayMp3(audio);
                        if (!_firstPlaybackLogged)
                        {
                            _firstPlaybackLogged = true;
                            _log("Reprodução da voz neural confirmada no dispositivo de áudio padrão do Windows.");
                        }
                    }
                    else SpeakWithWindows(request.Text);
                }
                catch (OperationCanceledException) when (_shutdown.IsCancellationRequested) { }
                catch (OperationCanceledException)
                {
                    _log("Frase anterior cancelada para priorizar um lance importante.");
                }
                catch (Exception error)
                {
                    _neuralUnavailableUntil = DateTimeOffset.UtcNow + TimeSpan.FromSeconds(45);
                    var summary = error.Message.Replace('\r', ' ').Replace('\n', ' ');
                    if (summary.Length > 180) summary = summary[..180] + "...";
                    _log($"Voz neural temporariamente indisponível ({summary}). Voz local ativada por 45 segundos.");
                    SpeakWithWindows(request.Text);
                }
                finally
                {
                    lock (_playbackLock)
                        if (ReferenceEquals(_activeGeneration, generation)) _activeGeneration = null;
                }
            }
        }
        catch (OperationCanceledException) { }
    }

    private async Task<string?> GetAudioAsync(string text, CancellationToken cancellationToken)
    {
        var provider = !string.IsNullOrWhiteSpace(_openAiKey) ? "openai-cedar" : _python is not null ? "edge-antonio" : "sapi-maria";
        if (provider == "sapi-maria") return null;
        var hash = Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes($"{provider}|v2|{text}"))).ToLowerInvariant();
        var finalPath = Path.Combine(_cacheDirectory, $"{hash}.mp3");
        if (File.Exists(finalPath) && new FileInfo(finalPath).Length > 512) return finalPath;

        var temporaryPath = finalPath + ".part";
        if (provider.StartsWith("openai", StringComparison.Ordinal))
            await GenerateWithOpenAiAsync(text, temporaryPath, cancellationToken);
        else
            await GenerateWithEdgeAsync(text, temporaryPath, cancellationToken);

        if (!File.Exists(temporaryPath) || new FileInfo(temporaryPath).Length < 512)
            throw new InvalidOperationException("o áudio retornou vazio");
        File.Move(temporaryPath, finalPath, true);
        return finalPath;
    }

    private async Task GenerateWithOpenAiAsync(string text, string outputPath, CancellationToken cancellationToken)
    {
        using var request = new HttpRequestMessage(HttpMethod.Post, "https://api.openai.com/v1/audio/speech");
        request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", _openAiKey);
        request.Content = new StringContent(JsonSerializer.Serialize(new
        {
            model = "gpt-4o-mini-tts",
            voice = OpenAiVoice,
            input = text,
            instructions = "Fale em português brasileiro como um narrador esportivo humano e original. Voz masculina madura, quente e natural. Ritmo ágil, dicção clara, emoção proporcional ao lance e sem imitar nenhuma pessoa real.",
            response_format = "mp3",
            speed = 1.08
        }), Encoding.UTF8, "application/json");
        using var response = await _http.SendAsync(request, HttpCompletionOption.ResponseHeadersRead, cancellationToken);
        if (!response.IsSuccessStatusCode)
            throw new InvalidOperationException($"OpenAI respondeu {(int)response.StatusCode}");
        await using var source = await response.Content.ReadAsStreamAsync(cancellationToken);
        await using var destination = File.Create(outputPath);
        await source.CopyToAsync(destination, cancellationToken);
    }

    private async Task GenerateWithEdgeAsync(string text, string outputPath, CancellationToken cancellationToken)
    {
        var start = new ProcessStartInfo
        {
            FileName = _python!,
            UseShellExecute = false,
            CreateNoWindow = true,
            RedirectStandardError = true,
            RedirectStandardOutput = true,
            WorkingDirectory = Path.GetDirectoryName(_python!)!
        };
        foreach (var argument in new[]
        {
            "-m", "edge_tts", "--voice", EdgeVoice, "--rate=+8%", "--pitch=-2Hz",
            "--text", text, "--write-media", outputPath
        }) start.ArgumentList.Add(argument);
        using var process = Process.Start(start) ?? throw new InvalidOperationException("não foi possível iniciar a voz neural");
        var errorTask = process.StandardError.ReadToEndAsync(cancellationToken);
        await process.WaitForExitAsync(cancellationToken);
        var error = await errorTask;
        if (process.ExitCode != 0) throw new InvalidOperationException(string.IsNullOrWhiteSpace(error) ? "falha no sintetizador neural" : error.Trim());
    }

    private void PlayMp3(string path)
    {
        using var reader = new Mp3FileReader(path);
        using var output = new WaveOutEvent { DesiredLatency = 100, NumberOfBuffers = 3, Volume = 1f };
        using var completed = new ManualResetEventSlim(false);
        Exception? playbackError = null;
        output.PlaybackStopped += (_, args) =>
        {
            playbackError = args.Exception;
            completed.Set();
        };
        output.Init(reader);
        lock (_playbackLock) _activeOutput = output;
        output.Play();
        try
        {
            if (!completed.Wait(TimeSpan.FromSeconds(20)))
                throw new TimeoutException("o dispositivo de áudio não concluiu a reprodução");
            if (playbackError is not null)
                throw new InvalidOperationException("o dispositivo de áudio recusou a reprodução", playbackError);
        }
        finally
        {
            lock (_playbackLock)
                if (ReferenceEquals(_activeOutput, output)) _activeOutput = null;
        }
    }

    private static void SpeakWithWindows(string text)
    {
        var type = Type.GetTypeFromProgID("SAPI.SpVoice");
        if (type is null) return;
        dynamic voice = Activator.CreateInstance(type)!;
        try
        {
            foreach (var token in voice.GetVoices())
            {
                var description = (string)token.GetDescription();
                if (description.Contains("Maria", StringComparison.OrdinalIgnoreCase))
                {
                    voice.Voice = token;
                    break;
                }
            }
            voice.Rate = 1;
            voice.Volume = 100;
            voice.Speak(text, 0);
        }
        finally { Marshal.FinalReleaseComObject(voice); }
    }

    private static string FindProjectRoot()
    {
        var directory = new DirectoryInfo(AppContext.BaseDirectory);
        while (directory is not null)
        {
            if (Directory.Exists(Path.Combine(directory.FullName, ".voice-runtime"))) return directory.FullName;
            directory = directory.Parent;
        }
        return AppContext.BaseDirectory;
    }

    public void Dispose()
    {
        _queue.CompleteAdding();
        _shutdown.Cancel();
        lock (_playbackLock)
        {
            _activeGeneration?.Cancel();
            _activeOutput?.Stop();
        }
        try { _worker.Wait(TimeSpan.FromSeconds(1)); } catch { }
        _shutdown.Dispose();
        _queue.Dispose();
        _http.Dispose();
    }

    private sealed record SpeechRequest(string Text, bool Urgent);
}
