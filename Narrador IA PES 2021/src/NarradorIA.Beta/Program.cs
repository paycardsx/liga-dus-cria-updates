using System.Diagnostics;
using System.IO.Compression;
using System.Globalization;
using System.Runtime.InteropServices;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;
using System.Windows.Forms;

ApplicationConfiguration.Initialize();
Application.Run(new BetaForm());

internal sealed class BetaForm : Form
{
    private const nuint BallPrimaryRegionOffset = 0x95B4;
    private const nuint BallMirrorRegionOffset = 0xBF20;
    private const uint MemCommit = 0x1000;
    private const uint MemPrivate = 0x20000;
    private const uint PageGuard = 0x100;
    private const uint PageNoAccess = 0x01;
    private readonly Label _match = MakeLabel(20, 18, 940, 40, 20, true);
    private readonly Label _ball = MakeLabel(20, 65, 940, 32, 13, false);
    private readonly Label _control = MakeLabel(20, 103, 940, 32, 13, false);
    private readonly Label _event = MakeLabel(20, 145, 940, 54, 18, true);
    private readonly TextBox _history = new();
    private readonly CheckBox _voice = new() { Text = "Voz provisória", Checked = true, AutoSize = true };
    private readonly Button _testVoice = new() { Text = "Testar voz" };
    private readonly string _runtimeLogPath;
    private readonly string _ballAuditPath;
    private readonly string _projectRoot;
    // Amostragem mais curta para a fala acompanhar o toque no controle sem
    // esperar um ciclo inteiro de animação do PES.
    private readonly System.Windows.Forms.Timer _timer = new() { Interval = 12 };
    private readonly Queue<(DateTimeOffset Time, string Text)> _speech = new();
    private readonly Random _random = new();
    private readonly Dictionary<string, Queue<string>> _phraseBags = new();
    private readonly HashSet<string> _processedSiderEvents = [];
    private readonly Dictionary<int, string> _teamNames = new() { [45] = "Brasil", [8] = "França" };
    private readonly string[] _logs =
    [
        @"C:\Users\ALIENWARE\Documents\Jogos\eFootball PES 2021\sider-brasil-classico\sider.log",
        @"C:\Users\ALIENWARE\Documents\Jogos\eFootball PES 2021\sider-lendas-selecoes-2026\sider.log",
        @"C:\Users\ALIENWARE\Documents\Jogos\eFootball PES 2021\sider.log"
    ];
    private IntPtr _processHandle;
    private int? _processId;
    private XInputState _previousInput;
    private bool _hasPreviousInput;
    private BallVector? _previousBall;
    private DateTimeOffset _previousBallTime;
    private PendingIntent? _pending;
    private long _lastLogLength;
    private string? _activeLog;
    private MatchState _matchState = new();
    private NeuralVoiceService? _voiceService;
    private HudOcrService? _hudOcr;
    private readonly Dictionary<string, string> _knownPlayerNames = new(StringComparer.Ordinal);
    private readonly Dictionary<int, string> _playerNamesById = new();
    private readonly Dictionary<int, List<int>> _playersByTeam = new();
    private PlayerObservation? _homeHudPlayer;
    private PlayerObservation? _awayHudPlayer;
    private ConfirmedAction? _lastConfirmedAction;
    private ShotWatch? _shotWatch;
    private RestartWatch? _restartWatch;
    private BallVector? _lastTrackedBall;
    private DateTimeOffset _lastRestartNarrationAt = DateTimeOffset.MinValue;
    private readonly Queue<ConfirmedAction> _recentActions = new();
    private DateTimeOffset _nextHudCapture = DateTimeOffset.MinValue;
    private DateTimeOffset _goalCardCaptureUntil = DateTimeOffset.MinValue;
    private DateTimeOffset _lastHudDiagnosticAt = DateTimeOffset.MinValue;
    private string? _goalAwaitingPlayerKey;
    private int _goalScoringTeamId;
    private string? _goalPlayerAnnouncedKey;
    private int _invalidBallReads;
    private int _ballMismatchReads;
    private DateTimeOffset _gameSessionStartedAt = DateTimeOffset.MinValue;
    private DateTimeOffset _ballFirstLocatedAt = DateTimeOffset.MinValue;
    private int _ballLocationsInSession;
    private int _ballInvalidationsInSession;
    private nuint _ballPrimaryAddress;
    private nuint _ballMirrorAddress;
    private nuint _ballRegionBase;
    private DateTimeOffset _lastBallSearch = DateTimeOffset.MinValue;
    private DateTimeOffset _lastFallbackNarration = DateTimeOffset.MinValue;
    private DateTimeOffset _lastActionNarrationAt = DateTimeOffset.MinValue;
    private int _lastHomeScore = -1;
    private int _lastAwayScore = -1;
    private int _lastPeriod;
    private bool _inMatch;
    private bool _pauseKnown;
    private bool _paused = true;
    private bool _pesInForeground;
    private bool _lastPesInForeground;
    private int _lastClockTotal = -1;
    private DateTimeOffset _lastClockMovement = DateTimeOffset.MinValue;
    private DateTimeOffset _lastSiderSnapshotAt = DateTimeOffset.MinValue;
    private DateTimeOffset _visualDecisionBlockedUntil = DateTimeOffset.MinValue;
    private bool _siderConnectedLogged;
    private string _siderCarry = string.Empty;
    private string? _lastGoalKey;
    private DateTimeOffset _lastGoalNarrationAt = DateTimeOffset.MinValue;
    private string _runtimeState = "Aguardando o PES";
    private byte[]? _lastVisualFrame;
    private DateTimeOffset _lastVisualSample = DateTimeOffset.MinValue;
    private DateTimeOffset _staticImageSince = DateTimeOffset.MinValue;
    private int _movingImageSamples;

    public BetaForm()
    {
        _projectRoot = FindProjectRoot();
        var logDirectory = Path.Combine(_projectRoot, "logs");
        Directory.CreateDirectory(logDirectory);
        _runtimeLogPath = Path.Combine(logDirectory, "beta-latest.log");
        _ballAuditPath = Path.Combine(logDirectory, "ball-session-audit.jsonl");
        File.AppendAllText(_runtimeLogPath, $"{Environment.NewLine}===== sessão {DateTime.Now:yyyy-MM-dd HH:mm:ss} ====={Environment.NewLine}");
        Text = "Narrador IA PES 2021 — Beta híbrido";
        Width = 1000;
        Height = 680;
        StartPosition = FormStartPosition.CenterScreen;
        ShowInTaskbar = true;
        TopMost = false;
        WindowState = FormWindowState.Normal;
        BackColor = System.Drawing.Color.FromArgb(12, 22, 34);
        ForeColor = System.Drawing.Color.White;
        _event.ForeColor = System.Drawing.Color.FromArgb(70, 240, 150);
        _history.SetBounds(20, 215, 940, 365);
        _history.Multiline = true;
        _history.ReadOnly = true;
        _history.ScrollBars = ScrollBars.Vertical;
        _history.BackColor = System.Drawing.Color.FromArgb(5, 11, 18);
        _history.ForeColor = System.Drawing.Color.FromArgb(150, 230, 180);
        _history.Font = new System.Drawing.Font("Consolas", 10);
        _voice.SetBounds(20, 595, 280, 28);
        _testVoice.SetBounds(315, 590, 155, 34);
        _testVoice.Text = "Testar voz neural";
        _testVoice.Click += (_, _) => Speak("Brasil avança pelo meio. A torcida aumenta o volume. Vamos para o jogo!");
        Controls.AddRange([_match, _ball, _control, _event, _history, _voice, _testVoice]);
        Resize += (_, _) => LayoutControls();
        LayoutControls();
        _event.Text = "Aguardando dados da partida...";
        _timer.Tick += Tick;
        _timer.Start();
        PreparePhraseBags();
        RunStartupDiagnostics();
        _voiceService = new NeuralVoiceService(ThreadSafeLog);
        _hudOcr = new HudOcrService(_projectRoot, ThreadSafeLog);
        _hudOcr.Result += result =>
        {
            if (IsDisposed) return;
            try { BeginInvoke(new Action(() => HandleHudOcr(result))); } catch { }
        };
        _voice.Text = $"Voz humanizada: {_voiceService.Mode}";
        Shown += (_, _) =>
        {
            Activate();
            BringToFront();
            Speak("Narrador IA beta iniciado. Aguardando o PES.");
        };
        Log("Beta iniciado. A bola será localizada automaticamente em cada abertura do PES.");
        Log("Modelo visual pes-ball-v2 disponível para validação híbrida (108 quadros de treino).");
    }

    private void RunStartupDiagnostics()
    {
        try
        {
            if (NormalizeSearch("Vinícius Júnior") != "VINICIUS JUNIOR")
                throw new InvalidOperationException("normalização de nomes");
            const string wrapped = "NARRADOR_IA {\"event\":\"match_snapshot\",\"home_s\ncore\":1}";
            var match = Regex.Match(wrapped, @"NARRADOR_(?:IA|EVENT)\s+(?<json>\{[^{}]*\})", RegexOptions.Singleline);
            if (!match.Success) throw new InvalidOperationException("reconstrução do JSON do Sider");
            using var json = JsonDocument.Parse(match.Groups["json"].Value.Replace("\n", string.Empty));
            if (json.RootElement.GetProperty("home_score").GetInt32() != 1)
                throw new InvalidOperationException("placar do Sider");
            if (!File.Exists(Path.Combine(_projectRoot, "tools", "hud_ocr_worker.ps1")))
                throw new FileNotFoundException("leitor visual do HUD");
            Log("Autodiagnóstico aprovado: Sider, nomes, placar e leitor visual disponíveis.");
        }
        catch (Exception error)
        {
            Log($"FALHA NO AUTODIAGNÓSTICO: {error.Message}.");
        }
    }

    private static Label MakeLabel(int x, int y, int width, int height, float size, bool bold)
    {
        return new Label { Left=x, Top=y, Width=width, Height=height,
            Font=new System.Drawing.Font("Segoe UI", size, bold ? System.Drawing.FontStyle.Bold : System.Drawing.FontStyle.Regular) };
    }

    private void LayoutControls()
    {
        var availableWidth = Math.Max(500, ClientSize.Width - 40);
        _match.Width = availableWidth;
        _ball.Width = availableWidth;
        _control.Width = availableWidth;
        _event.Width = availableWidth;
        var controlsTop = Math.Max(400, ClientSize.Height - 48);
        _history.SetBounds(20, 215, availableWidth, Math.Max(170, controlsTop - 225));
        _voice.SetBounds(20, controlsTop + 5, 280, 28);
        _testVoice.SetBounds(315, controlsTop, 155, 34);
    }

    private void Tick(object? sender, EventArgs eventArgs)
    {
        ConnectGame();
        if (_processHandle != IntPtr.Zero) ReadSider();
        UpdateForegroundState();
        var now = DateTimeOffset.UtcNow;
        DetectPauseFromGameImage(now);
        CaptureHud(now);
        var ball = ReadBall(now);
        var speed = 0d;
        if (ball is not null && _previousBall is not null)
        {
            var seconds = Math.Max(.001, (now - _previousBallTime).TotalSeconds);
            speed = Distance(ball.Value, _previousBall.Value) / seconds;
        }
        if (ball is not null)
        {
            _invalidBallReads = 0;
            _ball.Text = $"Bola: X {ball.Value.X,6:F2} | altura {ball.Value.Y,5:F2} m | Z {ball.Value.Z,6:F2} | velocidade {speed,5:F1}";
            _previousBall = ball;
            _previousBallTime = now;
        }
        else if (_processHandle != IntPtr.Zero)
        {
            _invalidBallReads++;
            _ball.Text = "Bola: procurando automaticamente a estrutura desta sessão...";
            if (_invalidBallReads == 50)
            {
                _event.Text = "Procurando a bola na memória do PES, sem alterar o jogo.";
                Log("Endereços anteriores descartados; busca automática da bola continua ativa.");
            }
        }
        ReadController(now, speed);
        ConfirmPending(now, speed, ball);
        TrackShotOutcome(now, ball);
        TrackRestarts(now, ball, speed);
        UpdateMatchLabel();
    }

    private void ConnectGame()
    {
        var process = Process.GetProcessesByName("PES2021").FirstOrDefault();
        if (process is null)
        {
            if (_processId is not null)
            {
                Log("PES fechado. Narrador permaneceu aberto em espera.");
                Speak("O PES foi fechado. Narrador em espera.");
            }
            ResetGameSession();
            _runtimeState = "PES fechado — narrador em espera";
            _match.Text = _runtimeState;
            return;
        }
        if (_processId == process.Id && _processHandle != IntPtr.Zero) return;
        ResetGameSession();
        _processId = process.Id;
        _processHandle = OpenProcess(0x0410, false, process.Id);
        _gameSessionStartedAt = DateTimeOffset.UtcNow;
        _ballFirstLocatedAt = DateTimeOffset.MinValue;
        _ballLocationsInSession = 0;
        _ballInvalidationsInSession = 0;
        Log($"PES conectado: PID {process.Id}");
        Speak("PES aberto. Narrador conectado e aguardando a partida.");
        _runtimeState = "PES aberto — procurando partida";
    }

    private void ResetGameSession()
    {
        FinalizeBallSessionAudit("PES fechado ou sessão substituída");
        CloseProcess();
        _activeLog = null;
        _lastLogLength = 0;
        _processedSiderEvents.Clear();
        _matchState = new MatchState();
        _inMatch = false;
        _pauseKnown = false;
        _paused = true;
        _pesInForeground = false;
        _lastPesInForeground = false;
        _lastClockTotal = -1;
        _lastClockMovement = DateTimeOffset.MinValue;
        _lastVisualFrame = null;
        _lastVisualSample = DateTimeOffset.MinValue;
        _staticImageSince = DateTimeOffset.MinValue;
        _movingImageSamples = 0;
        _pending = null;
        _shotWatch = null;
        _restartWatch = null;
        _lastTrackedBall = null;
        _lastRestartNarrationAt = DateTimeOffset.MinValue;
        _lastActionNarrationAt = DateTimeOffset.MinValue;
        _hasPreviousInput = false;
        _previousBall = null;
        _invalidBallReads = 0;
        _ballMismatchReads = 0;
        _ballPrimaryAddress = 0;
        _ballMirrorAddress = 0;
        _ballRegionBase = 0;
        _lastBallSearch = DateTimeOffset.MinValue;
        _lastHomeScore = -1;
        _lastAwayScore = -1;
        _lastPeriod = 0;
        _lastSiderSnapshotAt = DateTimeOffset.MinValue;
        _visualDecisionBlockedUntil = DateTimeOffset.MinValue;
        _siderConnectedLogged = false;
        _siderCarry = string.Empty;
        _lastGoalKey = null;
        _lastGoalNarrationAt = DateTimeOffset.MinValue;
        _homeHudPlayer = null;
        _awayHudPlayer = null;
        _lastConfirmedAction = null;
        _recentActions.Clear();
        _nextHudCapture = DateTimeOffset.MinValue;
        _goalCardCaptureUntil = DateTimeOffset.MinValue;
        _goalAwaitingPlayerKey = null;
        _goalScoringTeamId = 0;
        _goalPlayerAnnouncedKey = null;
        _gameSessionStartedAt = DateTimeOffset.MinValue;
        _ballFirstLocatedAt = DateTimeOffset.MinValue;
        _ballLocationsInSession = 0;
        _ballInvalidationsInSession = 0;
    }

    private void FinalizeBallSessionAudit(string reason)
    {
        if (_processId is null || _gameSessionStartedAt == DateTimeOffset.MinValue) return;
        var finished = DateTimeOffset.UtcNow;
        var record = JsonSerializer.Serialize(new
        {
            session_started_utc = _gameSessionStartedAt,
            session_finished_utc = finished,
            process_id = _processId,
            ball_found = _ballFirstLocatedAt != DateTimeOffset.MinValue,
            first_location_ms = _ballFirstLocatedAt == DateTimeOffset.MinValue
                ? (double?)null
                : Math.Round((_ballFirstLocatedAt - _gameSessionStartedAt).TotalMilliseconds),
            locations = _ballLocationsInSession,
            invalidations = _ballInvalidationsInSession,
            duration_seconds = Math.Round((finished - _gameSessionStartedAt).TotalSeconds, 1),
            reason
        });
        try { File.AppendAllText(_ballAuditPath, record + Environment.NewLine, new UTF8Encoding(false)); } catch { }
        Log($"Auditoria da sessão: bola {(_ballFirstLocatedAt == DateTimeOffset.MinValue ? "não localizada" : "localizada")}, " +
            $"{_ballLocationsInSession} localização(ões), {_ballInvalidationsInSession} invalidação(ões).");
    }

    private void UpdateForegroundState()
    {
        _pesInForeground = false;
        if (_processId is not null)
        {
            var foreground = GetForegroundWindow();
            if (foreground != IntPtr.Zero)
            {
                GetWindowThreadProcessId(foreground, out var foregroundPid);
                _pesInForeground = foregroundPid == (uint)_processId.Value;
            }
        }

        if (_pesInForeground != _lastPesInForeground)
        {
            Log(_pesInForeground
                ? "Janela do PES em primeiro plano."
                : "PES saiu do primeiro plano; narração de comandos suspensa.");
            _pending = null;
            _lastVisualFrame = null;
            _staticImageSince = DateTimeOffset.MinValue;
            _movingImageSamples = 0;
            _lastPesInForeground = _pesInForeground;
        }
    }

    private void DetectPauseFromGameImage(DateTimeOffset now)
    {
        if (!_pesInForeground || !_inMatch || now - _lastVisualSample < TimeSpan.FromMilliseconds(250)) return;
        if (now < _visualDecisionBlockedUntil) return;
        // Relógio do Sider em movimento é evidência mais forte do que uma câmera
        // momentaneamente parada. A imagem só decide quando o relógio não ajuda.
        if (_lastSiderSnapshotAt != DateTimeOffset.MinValue &&
            now - _lastSiderSnapshotAt < TimeSpan.FromSeconds(3) &&
            _lastClockMovement != DateTimeOffset.MinValue &&
            now - _lastClockMovement < TimeSpan.FromSeconds(2))
        {
            _lastVisualFrame = null;
            _staticImageSince = DateTimeOffset.MinValue;
            return;
        }
        _lastVisualSample = now;
        var frame = CaptureWindowLuma(GetForegroundWindow());
        if (frame is null) return;

        if (_lastVisualFrame is null)
        {
            _lastVisualFrame = frame;
            _staticImageSince = now;
            return;
        }

        var difference = 0d;
        for (var i = 0; i < frame.Length; i++) difference += Math.Abs(frame[i] - _lastVisualFrame[i]);
        difference /= frame.Length;
        _lastVisualFrame = frame;

        if (difference < .45)
        {
            _movingImageSamples = 0;
            if (_staticImageSince == DateTimeOffset.MinValue) _staticImageSince = now;
            if (now - _staticImageSince >= TimeSpan.FromSeconds(2.2) && (!_pauseKnown || !_paused))
            {
                _pauseKnown = true;
                _paused = true;
                _pending = null;
                _event.Text = "Partida pausada — detectada pela imagem do PES.";
                Log($"Pausa confirmada pela imagem estática (diferença {difference:F2}).");
            }
        }
        else if (difference > 1.5)
        {
            _staticImageSince = DateTimeOffset.MinValue;
            _movingImageSamples++;
            if (_movingImageSamples >= 2 && (!_pauseKnown || _paused))
            {
                _pauseKnown = true;
                _paused = false;
                _event.Text = "Partida em movimento — narração ativa.";
                Log($"Retomada confirmada pelo movimento da imagem (diferença {difference:F2}).");
            }
        }
    }

    private static byte[]? CaptureWindowLuma(IntPtr window)
    {
        if (window == IntPtr.Zero || !GetWindowRect(window, out var rect)) return null;
        var width = rect.Right - rect.Left;
        var height = rect.Bottom - rect.Top;
        if (width < 100 || height < 100) return null;

        const int sampleWidth = 80;
        const int sampleHeight = 45;
        using var fullFrame = new System.Drawing.Bitmap(width, height);
        try
        {
            using var screen = System.Drawing.Graphics.FromImage(fullFrame);
            screen.CopyFromScreen(rect.Left, rect.Top, 0, 0, new System.Drawing.Size(width, height));
        }
        catch { return null; }

        using var bitmap = new System.Drawing.Bitmap(fullFrame, sampleWidth, sampleHeight);
        var luma = new byte[sampleWidth * sampleHeight];
        var index = 0;
        for (var y = 0; y < sampleHeight; y++)
        for (var x = 0; x < sampleWidth; x++)
        {
            var pixel = bitmap.GetPixel(x, y);
            luma[index++] = (byte)((pixel.R * 30 + pixel.G * 59 + pixel.B * 11) / 100);
        }
        return luma;
    }

    private void CaptureHud(DateTimeOffset now)
    {
        if (_hudOcr is null || !_pesInForeground || !_inMatch || now < _nextHudCapture)
            return;
        var window = GetForegroundWindow();
        if (window == IntPtr.Zero) return;

        if (now < _goalCardCaptureUntil)
        {
            // Durante a comemoração o cartão oficial pode aparecer em qualquer
            // uma destas duas regiões, dependendo do placar instalado no patch.
            _hudOcr.TryCapture(window, "goal_top", new System.Drawing.RectangleF(0f, 0f, .52f, .34f));
            _hudOcr.TryCapture(window, "goal_bottom", new System.Drawing.RectangleF(.12f, .52f, .76f, .42f));
            _nextHudCapture = now + TimeSpan.FromMilliseconds(360);
            return;
        }

        if (!_pauseKnown || _paused) return;

        // Mesmas áreas validadas na calibração: o nome controlado fica no canto
        // inferior esquerdo e o adversário selecionado no inferior direito.
        _hudOcr.TryCapture(window, "home", new System.Drawing.RectangleF(0f, .70f, .46f, .30f));
        _hudOcr.TryCapture(window, "away", new System.Drawing.RectangleF(.54f, .70f, .46f, .30f));
        _nextHudCapture = now + TimeSpan.FromMilliseconds(480);
    }

    private void HandleHudOcr(HudOcrResult result)
    {
        var now = DateTimeOffset.UtcNow;
        if (now - _lastHudDiagnosticAt >= TimeSpan.FromSeconds(2.5))
        {
            _lastHudDiagnosticAt = now;
            var display = string.IsNullOrWhiteSpace(result.Text) ? "(sem texto)" : result.Text.Replace('\n', ' ');
            Log($"Diagnóstico HUD {result.Zone}: {display}");
        }
        if (result.Zone is "goal_top" or "goal_bottom")
        {
            if (_goalAwaitingPlayerKey is null || _goalPlayerAnnouncedKey == _goalAwaitingPlayerKey) return;
            var scorer = ExtractPlayerName(result.Text, true);
            if (scorer is null) return;

            _goalPlayerAnnouncedKey = _goalAwaitingPlayerKey;
            _goalCardCaptureUntil = DateTimeOffset.MinValue;
            var team = TeamName(_goalScoringTeamId, "equipe que marcou");
            var assist = FindProbableAssist(scorer, now);
            var article = GoalArticle(team);
            var detail = assist is null
                ? $"{scorer} marcou! É gol {article} {team}!"
                : $"{scorer} marcou! Gol {article} {team}, com assistência provável de {assist}.";
            var assistEvidence = assist is null ? string.Empty : " + sequência passe/chute confirmada pelo sensor híbrido";
            Emit(detail, $"nome confirmado no cartão oficial do gol + placar do Sider{assistEvidence}", true);
            Log($"Autor do gol confirmado visualmente no HUD: {scorer}.");
            return;
        }

        var player = ExtractPlayerName(result.Text);
        if (player is null) return;
        var observation = new PlayerObservation(player, now);
        ref var current = ref (result.Zone == "home" ? ref _homeHudPlayer : ref _awayHudPlayer);
        if (current?.Name != player)
            Log($"Jogador reconhecido no HUD ({(result.Zone == "home" ? "casa" : "visitante")}): {player}.");
        current = observation;
    }

    private string? ExtractPlayerName(string raw, bool knownOnly = false)
    {
        if (string.IsNullOrWhiteSpace(raw)) return null;
        var search = NormalizeSearch(raw);
        if (search.Length < 3 || search.Contains("REPLAY", StringComparison.Ordinal) ||
            search.Contains("SUBST", StringComparison.Ordinal) || search.Contains("PLACAR", StringComparison.Ordinal) ||
            search.Contains("NARRADOR", StringComparison.Ordinal) || search.Contains("PERIODO", StringComparison.Ordinal) ||
            search.Contains("RELOGIO", StringComparison.Ordinal) || search.Contains("MENU DE PAUSA", StringComparison.Ordinal))
            return null;

        string? bestName = null;
        var bestLength = 0;
        var paddedSearch = $" {search} ";
        foreach (var known in _knownPlayerNames)
        {
            if (known.Key.Length < 4 || known.Key.Length <= bestLength ||
                !paddedSearch.Contains($" {known.Key} ", StringComparison.Ordinal))
                continue;
            bestLength = known.Key.Length;
            bestName = known.Value;
        }
        if (bestName is not null) return NormalizeDisplayName(bestName);
        if (knownOnly) return null;

        // Fallback para elencos vindos do EDIT que não existam no Player.bin.
        // Exige o formato número+nome ou nome+número, observado nos dois HUDs.
        var match = Regex.Match(raw, @"(?:^|\s)\d{1,2}\s+(?<name>[\p{L}][\p{L}\s.'-]{2,35})", RegexOptions.IgnoreCase);
        if (!match.Success)
            match = Regex.Match(raw, @"(?<name>[\p{L}][\p{L}\s.'-]{2,35}?)\s+\d{1,2}(?:\s|$)", RegexOptions.IgnoreCase);
        if (!match.Success) return null;
        var tokens = match.Groups["name"].Value
            .Split(' ', StringSplitOptions.RemoveEmptyEntries)
            .Where(token => token.Length > 1 || token.EndsWith(".", StringComparison.Ordinal))
            .Take(4)
            .ToArray();
        if (tokens.Length == 0) return null;
        var candidate = string.Join(' ', tokens).Trim(' ', '.', '-', '\'');
        var normalized = NormalizeSearch(candidate);
        if (normalized.Length < 3 || normalized.Split(' ', StringSplitOptions.RemoveEmptyEntries).Length > 4) return null;
        return NormalizeDisplayName(candidate);
    }

    private static string NormalizeSearch(string value)
    {
        var decomposed = value.Normalize(NormalizationForm.FormD);
        var builder = new StringBuilder(decomposed.Length);
        foreach (var character in decomposed)
        {
            if (CharUnicodeInfo.GetUnicodeCategory(character) == UnicodeCategory.NonSpacingMark) continue;
            builder.Append(char.IsLetterOrDigit(character) ? char.ToUpperInvariant(character) : ' ');
        }
        return Regex.Replace(builder.ToString(), @"\s+", " ").Trim();
    }

    private string? FindProbableAssist(string scorer, DateTimeOffset goalTime)
    {
        if (_goalScoringTeamId != _matchState.HomeId) return null;
        var actions = _recentActions
            .Where(action => goalTime - action.Time <= TimeSpan.FromSeconds(14))
            .OrderBy(action => action.Time)
            .ToArray();
        var shotIndex = Array.FindLastIndex(actions, action => action.Kind is "shot" or "high_shot" or "long_range_shot");
        if (shotIndex <= 0) return null;
        var normalizedScorer = NormalizeSearch(scorer);
        for (var index = shotIndex - 1; index >= 0; index--)
        {
            var action = actions[index];
            if (actions[shotIndex].Time - action.Time > TimeSpan.FromSeconds(8)) break;
            if (action.Kind is not ("low_pass" or "long_pass" or "through_ball" or "lofted_through" or "cross" or "lofted_pass"))
                continue;
            if (string.IsNullOrWhiteSpace(action.PlayerName) || NormalizeSearch(action.PlayerName) == normalizedScorer)
                continue;
            return action.PlayerName;
        }
        return null;
    }

    private BallVector? ReadBall(DateTimeOffset now)
    {
        if (_processHandle == IntPtr.Zero) return null;
        if (_ballPrimaryAddress == 0 || _ballMirrorAddress == 0)
        {
            if (now - _lastBallSearch >= TimeSpan.FromSeconds(3))
            {
                _lastBallSearch = now;
                LocateBallMemory();
            }
            if (_ballPrimaryAddress == 0 || _ballMirrorAddress == 0) return null;
        }

        var primaryBytes = ReadBytes(_ballPrimaryAddress, 12);
        var mirrorBytes = ReadBytes(_ballMirrorAddress, 12);
        if (primaryBytes is null || mirrorBytes is null)
        {
            if (++_ballMismatchReads >= 12)
                InvalidateBallMemory("a leitura da bola ficou indisponível por vários quadros");
            return null;
        }

        var primary = ToVector(primaryBytes);
        var mirror = ToVector(mirrorBytes);
        if (!primaryBytes.SequenceEqual(mirrorBytes))
        {
            // As duas cópias são atualizadas pelo PES uma depois da outra. Em uma
            // bola rápida podemos pegar uma no quadro atual e outra no anterior.
            // Se ambas continuam no campo e próximas, a leitura ainda é válida.
            if (IsPlausibleBall(primary) && IsPlausibleBall(mirror) && Distance(primary, mirror) <= 8)
            {
                _ballMismatchReads = 0;
                return primary;
            }
            if (++_ballMismatchReads >= 12)
                InvalidateBallMemory("as cópias da bola divergiram por vários quadros");
            return null;
        }
        if (!IsPlausibleBall(primary))
        {
            if (++_ballMismatchReads >= 12)
                InvalidateBallMemory("a coordenada permaneceu fora dos limites do campo");
            return null;
        }
        _ballMismatchReads = 0;
        return primary;
    }

    private BallVector? ReadVector(nuint address)
    {
        var bytes = ReadBytes(address, 12);
        return bytes is null ? null : ToVector(bytes);
    }

    private byte[]? ReadBytes(nuint address, int length)
    {
        var bytes = new byte[length];
        return ReadProcessMemory(_processHandle, address, bytes, (nuint)length, out var read) && read == (nuint)length
            ? bytes
            : null;
    }

    private void LocateBallMemory()
    {
        var candidates = new List<(nuint Region, nuint Primary, nuint Mirror, BallVector Vector)>();
        nuint current = 0;
        while (current < 0x00007FFFFFFFFFFF)
        {
            var query = VirtualQueryEx(_processHandle, current, out var memory,
                (nuint)Marshal.SizeOf<MemoryBasicInformation64>());
            if (query == 0 || memory.RegionSize == 0) break;
            var readable = memory.State == MemCommit && memory.Type == MemPrivate &&
                           (memory.Protect & (PageGuard | PageNoAccess)) == 0;
            if (readable && memory.RegionSize == 0x10000)
            {
                var primaryAddress = (nuint)(memory.BaseAddress + BallPrimaryRegionOffset);
                var mirrorAddress = (nuint)(memory.BaseAddress + BallMirrorRegionOffset);
                var primaryBytes = ReadBytes(primaryAddress, 12);
                var mirrorBytes = ReadBytes(mirrorAddress, 12);
                if (primaryBytes is not null && mirrorBytes is not null && primaryBytes.SequenceEqual(mirrorBytes))
                {
                    var vector = ToVector(primaryBytes);
                    if (IsPlausibleBall(vector))
                        candidates.Add(((nuint)memory.BaseAddress, primaryAddress, mirrorAddress, vector));
                }
            }
            var next = memory.BaseAddress + memory.RegionSize;
            if (next <= (ulong)current) break;
            current = (nuint)next;
        }

        if (candidates.Count == 0) return;
        // A estrutura real usa duas cópias idênticas dentro de uma região privada
        // de 64 KiB. Se houver mais de uma, valores constantes típicos de matrizes
        // (0/1) recebem penalidade e a altura física da bola ajuda no desempate.
        var selected = candidates
            .OrderBy(candidate => ConstantVectorPenalty(candidate.Vector))
            .ThenBy(candidate => Math.Abs(candidate.Vector.Y - .11f))
            .ThenBy(candidate => candidate.Region)
            .First();
        _ballRegionBase = selected.Region;
        _ballPrimaryAddress = selected.Primary;
        _ballMirrorAddress = selected.Mirror;
        _ballMismatchReads = 0;
        _ballLocationsInSession++;
        if (_ballFirstLocatedAt == DateTimeOffset.MinValue) _ballFirstLocatedAt = DateTimeOffset.UtcNow;
        _previousBall = null;
        Log($"Bola localizada automaticamente: região 0x{_ballRegionBase:X}, " +
            $"X {selected.Vector.X:F2}, altura {selected.Vector.Y:F2}, Z {selected.Vector.Z:F2}.");
        _event.Text = "Bola conectada automaticamente. Sensores híbridos ativos.";
    }

    private void InvalidateBallMemory(string reason)
    {
        if (_ballPrimaryAddress != 0)
        {
            _ballInvalidationsInSession++;
            Log($"Localização da bola invalidada: {reason}. Nova busca será feita.");
        }
        _ballPrimaryAddress = 0;
        _ballMirrorAddress = 0;
        _ballRegionBase = 0;
        _ballMismatchReads = 0;
        _previousBall = null;
    }

    private static BallVector ToVector(byte[] bytes) =>
        new(BitConverter.ToSingle(bytes, 0), BitConverter.ToSingle(bytes, 4), BitConverter.ToSingle(bytes, 8));

    private static bool IsPlausibleBall(BallVector value) =>
        float.IsFinite(value.X) && float.IsFinite(value.Y) && float.IsFinite(value.Z) &&
        Math.Abs(value.X) <= 70 && value.Y is >= .04f and <= 30 && Math.Abs(value.Z) <= 110 &&
        (Math.Abs(value.X) + Math.Abs(value.Y) + Math.Abs(value.Z)) > .05f;

    private static int ConstantVectorPenalty(BallVector value)
    {
        static bool Near(float value, float target) => Math.Abs(value - target) < .0001f;
        return (Near(value.X, 0) || Near(value.X, 1) ? 1 : 0) +
               (Near(value.Y, 0) || Near(value.Y, 1) ? 1 : 0) +
               (Near(value.Z, 0) || Near(value.Z, 1) ? 1 : 0);
    }

    private void ReadController(DateTimeOffset now, double speed)
    {
        if (XInputGetState(0, out var state) != 0) { _control.Text = "Controle: não detectado"; return; }
        var pressed = _hasPreviousInput ? (ushort)(state.Gamepad.Buttons & ~_previousInput.Gamepad.Buttons) : (ushort)0;
        var actionState = !_pesInForeground ? "suspenso: outra janela" : !_inMatch ? "aguardando partida" : !_pauseKnown || _paused ? "partida pausada" : "narrando";
        var hudPlayer = ControlledPlayer(now);
        _control.Text = $"Jogador: {hudPlayer ?? "aguardando HUD"} | Controle: {Names(state.Gamepad.Buttons)} | " +
                        $"L2 {state.Gamepad.LeftTrigger} | R2 {state.Gamepad.RightTrigger} | {actionState}";

        if ((pressed & 0x0010) != 0 && _pesInForeground && _inMatch)
        {
            // Start abre e fecha o mesmo menu. O botão sozinho não informa a
            // direção, portanto imagem e relógio confirmam o novo estado.
            _pauseKnown = false;
            _paused = true;
            _pending = null;
            _visualDecisionBlockedUntil = now + TimeSpan.FromMilliseconds(120);
            _lastVisualFrame = null;
            _staticImageSince = DateTimeOffset.MinValue;
            _movingImageSamples = 0;
            _event.Text = "Start pressionado — verificando pausa ou retomada.";
            Log("Start detectado; estado será confirmado pela imagem e pelo relógio.");
        }

        var canNarrateActions = _processHandle != IntPtr.Zero && _pesInForeground && _inMatch && _pauseKnown && !_paused;
        if (pressed != 0 && canNarrateActions)
        {
            if ((pressed & 0x1000) != 0) StartIntent("low_pass", "passe", now);
            if ((pressed & 0x8000) != 0) StartIntent("through_ball", "bola enfiada", now);
            if ((pressed & 0x2000) != 0) StartIntent("cross", "cruzamento ou lançamento", now);
            if ((pressed & 0x4000) != 0) StartIntent("shot", "chute", now);
        }
        _previousInput = state; _hasPreviousInput = true;
    }

    private void StartIntent(string id, string label, DateTimeOffset now)
    {
        if (IsCornerSpot(_previousBall))
        {
            if (id == "cross") { id = "corner_cross"; label = "cobrança de escanteio"; }
            else if (id == "low_pass") { id = "corner_short"; label = "escanteio curto"; }
        }
        _pending = new PendingIntent(id, label, now, _previousBall, ControlledPlayer(now));
        _event.Text = $"Intenção detectada: {label}...";
    }

    private string? ControlledPlayer(DateTimeOffset now)
    {
        // No layout validado, o cartão esquerdo é o jogador do controle 1. Se
        // ele estiver temporariamente oculto, usamos o cartão mais recente.
        if (_homeHudPlayer is not null && now - _homeHudPlayer.SeenAt < TimeSpan.FromSeconds(2.2))
            return _homeHudPlayer.Name;
        if (_awayHudPlayer is not null && now - _awayHudPlayer.SeenAt < TimeSpan.FromSeconds(1.2))
            return _awayHudPlayer.Name;
        return null;
    }

    private void ConfirmPending(DateTimeOffset now, double speed, BallVector? ball)
    {
        if (_pending is null) return;
        var age = (now - _pending.Time).TotalMilliseconds;
        if (ball is null)
        {
            // The ball addresses change whenever PES restarts. Until automatic
            // relocation is available, narrate controller intent conservatively.
            if (age >= 120 && now - _lastFallbackNarration >= TimeSpan.FromMilliseconds(450))
            {
                var fallbackPhrase = AttachPlayer(_pending.PlayerName, NextPhrase($"intent_{_pending.Id}"));
                Emit(fallbackPhrase,
                    $"comando do controle ({_pending.Label}); modo provisório sem confirmação da bola");
                _lastFallbackNarration = now;
                _pending = null;
            }
            else if (age > 1200)
            {
                _pending = null;
            }
            return;
        }
        // 45 ms dá tempo de a física receber o comando, mas evita a sensação
        // de narração atrasada. Os limites foram reduzidos junto com o ciclo de
        // leitura para preservar a confirmação pelo movimento real da bola.
        if (age < 45) return;
        var moved = _pending.Ball is not null && Distance(ball.Value, _pending.Ball.Value) > .10;
        if (moved || speed > 2.0)
        {
            var distance = _pending.Ball is null ? 0 : Distance(ball.Value, _pending.Ball.Value);
            var phraseKey = _pending.Id switch
            {
                "corner_cross" => "corner_taken",
                "corner_short" => "corner_short",
                "low_pass" when distance > 12 => "long_pass",
                "low_pass" => "low_pass",
                "through_ball" when ball.Value.Y > .55f => "lofted_through",
                "through_ball" => "through_ball",
                "cross" when ball.Value.Y > .55f && Math.Abs(ball.Value.X) > 18 => "cross",
                "cross" when ball.Value.Y > .55f => "lofted_pass",
                "cross" => "long_pass",
                "shot" when IsOutsidePenaltyArea(_pending.Ball ?? ball.Value) => "long_range_shot",
                "shot" when ball.Value.Y > 1.2f => "high_shot",
                "shot" => "shot",
                _ => "generic_play"
            };
            var urgent = phraseKey is "shot" or "high_shot" or "long_range_shot";
            var phrase = AttachPlayer(_pending.PlayerName, NextPhrase(phraseKey));
            if (urgent)
            {
                _shotWatch = new ShotWatch(now, _matchState.HomeScore, _matchState.AwayScore,
                    ball.Value.X, ball.Value.X, 0, false);
                _voiceService?.SpeakImmediate("Bateu!");
            }
            var confirmedAction = new ConfirmedAction(phraseKey, _pending.PlayerName, DateTimeOffset.UtcNow,
                _pending.PlayerName is not null ? "home" : null);
            _lastConfirmedAction = confirmedAction;
            _recentActions.Enqueue(confirmedAction);
            while (_recentActions.Count > 0 && now - _recentActions.Peek().Time > TimeSpan.FromSeconds(20))
                _recentActions.Dequeue();
            if (urgent || now - _lastActionNarrationAt >= TimeSpan.FromMilliseconds(360))
            {
                Emit(phrase, $"controle + bola em movimento ({_pending.Label}); distância {distance:F1}; altura {ball.Value.Y:F2}", urgent);
                _lastActionNarrationAt = now;
            }
            else
                Log($"Jogada confirmada sem nova fala para preservar o ritmo: {_pending.Label}.");
            _pending = null;
        }
        else if (age > 850)
        {
            if (_pending.Id is "corner_cross" or "corner_short")
            {
                var key = _pending.Id == "corner_short" ? "corner_short" : "corner_taken";
                Emit(AttachPlayer(_pending.PlayerName, NextPhrase(key)),
                    $"comando do controle confirmado no ponto de escanteio; movimento da bola oculto pela troca de câmera");
            }
            else
                Log($"Ação cancelada/não confirmada: {_pending.Label}");
            _pending = null;
        }
    }

    private static string AttachPlayer(string? player, string phrase)
    {
        if (string.IsNullOrWhiteSpace(player)) return phrase;
        if (string.IsNullOrWhiteSpace(phrase)) return player;
        return $"{player}: {char.ToLowerInvariant(phrase[0])}{phrase[1..]}";
    }

    private void TrackShotOutcome(DateTimeOffset now, BallVector? ball)
    {
        if (_shotWatch is null) return;
        var watch = _shotWatch;
        if (_matchState.HomeScore != watch.HomeScore || _matchState.AwayScore != watch.AwayScore)
        {
            _shotWatch = null;
            return;
        }
        if (now - watch.StartedAt > TimeSpan.FromSeconds(8))
        {
            Log("Desfecho do chute não confirmado em oito segundos; nenhuma conclusão foi inventada.");
            _shotWatch = null;
            return;
        }
        if (ball is null) return;

        var deltaX = ball.Value.X - watch.LastX;
        var direction = Math.Sign(deltaX);
        var reachedGoalLine = watch.ReachedGoalLine || (Math.Abs(ball.Value.X) >= 51.5f && ball.Value.Y is >= .18f and <= 3.2f);
        var lateral = Math.Abs(ball.Value.Z);
        var height = ball.Value.Y;

        // Em PES, X acompanha o comprimento do campo, Y é a altura e Z é a largura.
        // Só classificamos "fora" depois que a bola alcança a linha de fundo e está
        // fisicamente fora da boca do gol. Assim um chute que vai entrar não recebe
        // um "quase" antes da confirmação do placar.
        if (Math.Abs(ball.Value.X) >= 51.5f && (lateral > 4.10f || height > 2.70f))
        {
            var close = (lateral is > 4.10f and <= 5.60f) || (height is > 2.70f and <= 3.70f);
            var key = close ? "near_miss" : "wide_shot";
            var immediate = close ? "Passou perto!" : "Foi para fora!";
            _voiceService?.SpeakImmediate(immediate);
            Emit(NextPhrase(key),
                $"chute confirmado + linha de fundo; lateral {lateral:F2}; altura {height:F2}", true);
            ArmRestartWatch(now, "linha de fundo", true, ball.Value);
            _shotWatch = null;
            return;
        }
        // Após chegar à faixa da trave, procuramos uma inversão física do eixo
        // longitudinal. Uma defesa ou passe perto da área não satisfaz as duas
        // condições ao mesmo tempo e fica sem anúncio, por segurança.
        var hitPostZone = lateral is >= 3.05f and <= 4.15f && height <= 2.85f;
        var hitBarZone = lateral <= 4.05f && height is >= 2.15f and <= 2.95f;
        if (reachedGoalLine && (hitPostZone || hitBarZone) &&
            watch.ApproachDirection != 0 && direction != 0 && direction != watch.ApproachDirection &&
            now - watch.StartedAt < TimeSpan.FromSeconds(2.8))
        {
            var phrase = NextPhrase("post");
            _voiceService?.SpeakImmediate("Na trave!");
            Emit(phrase, "chute confirmado + toque na faixa da trave + inversão da trajetória", true);
            _shotWatch = null;
            return;
        }
        if (Math.Abs(watch.LastX) >= 44.0f && lateral <= 8.0f && height <= 4.2f &&
            watch.ApproachDirection != 0 && direction != 0 && direction != watch.ApproachDirection &&
            now - watch.StartedAt < TimeSpan.FromSeconds(4.5))
        {
            var closeToGoal = Math.Abs(watch.LastX) >= 47.0f && lateral <= 4.6f;
            var key = closeToGoal ? "save" : "blocked_shot";
            _voiceService?.SpeakImmediate(closeToGoal ? "Defendeu!" : "Travado!");
            Emit(NextPhrase(key), closeToGoal
                ? "chute confirmado + inversão da bola na zona do goleiro"
                : "chute confirmado + inversão da bola diante da defesa", true);
            _shotWatch = null;
            return;
        }
        var approach = watch.ApproachDirection != 0 ? watch.ApproachDirection : direction;
        _shotWatch = watch with { LastX = ball.Value.X, ApproachDirection = approach, ReachedGoalLine = reachedGoalLine };
    }

    private void TrackRestarts(DateTimeOffset now, BallVector? ball, double speed)
    {
        if (ball is null) return;
        var current = ball.Value;
        if (_lastTrackedBall is not null)
        {
            var previous = _lastTrackedBall.Value;
            var crossedEndLine = Math.Abs(previous.X) < 51.2f && Math.Abs(current.X) >= 51.2f && Math.Abs(current.Z) > 3.9f;
            var crossedSideLine = Math.Abs(previous.Z) < 33.5f && Math.Abs(current.Z) >= 33.5f && Math.Abs(current.X) < 51.8f;
            if (crossedEndLine) ArmRestartWatch(now, "linha de fundo", _shotWatch is not null, current);
            else if (crossedSideLine) ArmRestartWatch(now, "linha lateral", false, current);
        }
        _lastTrackedBall = current;

        var spot = IsCornerSpot(current) ? "corner"
            : IsGoalKickSpot(current) ? "goal_kick"
            : IsThrowInSpot(current) ? "throw_in"
            : null;

        if (_restartWatch is null)
        {
            // A troca de câmera às vezes substitui o endereço da bola antes da
            // amostra da saída. O ponto de reposição parado recupera esse caso.
            var recentDeadBallAction = _lastConfirmedAction is not null &&
                now - _lastConfirmedAction.Time < TimeSpan.FromSeconds(12) &&
                _lastConfirmedAction.Kind is "shot" or "high_shot" or "long_range_shot" or "cross" or "corner_taken";
            if (spot is not null && speed < .45 && _paused && recentDeadBallAction)
                _restartWatch = new RestartWatch(now, "reposição reconhecida", false, spot, now, current);
            else
                return;
        }

        var watch = _restartWatch;
        if (now - watch.StartedAt > TimeSpan.FromSeconds(14))
        {
            _restartWatch = null;
            return;
        }
        if (spot is null || speed > .75)
        {
            _restartWatch = watch with { SpotKind = null, StableSince = DateTimeOffset.MinValue, LastBall = current };
            return;
        }
        if (watch.SpotKind != spot)
        {
            _restartWatch = watch with { SpotKind = spot, StableSince = now, LastBall = current };
            return;
        }
        if (watch.StableSince == DateTimeOffset.MinValue || now - watch.StableSince < TimeSpan.FromMilliseconds(220) ||
            now - _lastRestartNarrationAt < TimeSpan.FromSeconds(4)) return;

        var key = spot switch { "corner" => "corner_awarded", "goal_kick" => "goal_kick", _ => "throw_in" };
        var immediate = spot switch { "corner" => "Escanteio!", "goal_kick" => "Tiro de meta!", _ => "Lateral!" };
        _voiceService?.SpeakImmediate(immediate);
        Emit(NextPhrase(key), $"bola parada no ponto de {spot}; saída anterior pela {watch.ExitKind}", true);
        _lastRestartNarrationAt = now;
        _restartWatch = null;
    }

    private void ArmRestartWatch(DateTimeOffset now, string exitKind, bool shotRelated, BallVector ball)
    {
        if (_restartWatch is not null && now - _restartWatch.StartedAt < TimeSpan.FromSeconds(2)) return;
        _restartWatch = new RestartWatch(now, exitKind, shotRelated, null, DateTimeOffset.MinValue, ball);
    }

    private static bool IsCornerSpot(BallVector? ball) => ball is not null && IsCornerSpot(ball.Value);
    private static bool IsCornerSpot(BallVector ball) =>
        Math.Abs(ball.X) is >= 50.5f and <= 61.0f && Math.Abs(ball.Z) is >= 30.0f and <= 36.8f && ball.Y <= .85f;
    private static bool IsGoalKickSpot(BallVector ball) =>
        Math.Abs(ball.X) is >= 44.0f and <= 50.5f && Math.Abs(ball.Z) <= 8.5f && ball.Y <= .65f;
    private static bool IsThrowInSpot(BallVector ball) =>
        Math.Abs(ball.Z) is >= 32.8f and <= 36.8f && Math.Abs(ball.X) < 50.5f && ball.Y <= 1.5f;
    private static bool IsOutsidePenaltyArea(BallVector ball) => Math.Abs(ball.X) < 36.0f || Math.Abs(ball.Z) > 20.2f;

    private void ReadSider()
    {
        if (_activeLog is null)
        {
            _activeLog = _logs.Where(File.Exists).OrderByDescending(File.GetLastWriteTimeUtc).FirstOrDefault();
            if (_activeLog is not null) LoadTeamNames(_activeLog);
        }
        if (_activeLog is null) return;
        var info = new FileInfo(_activeLog);
        if (info.Length == _lastLogLength) return;
        if (info.Length < _lastLogLength)
        {
            _lastLogLength = 0;
            _processedSiderEvents.Clear();
            _siderCarry = string.Empty;
        }
        var initialRead = _lastLogLength == 0;
        var start = initialRead ? Math.Max(0, info.Length - 240_000) : _lastLogLength;
        using var stream = new FileStream(_activeLog, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete);
        stream.Position = start;
        using var reader = new StreamReader(stream);
        var text = _siderCarry + reader.ReadToEnd();
        _lastLogLength = info.Length;

        // O console do Sider pode quebrar um JSON longo no meio de uma palavra
        // (por exemplo, "away_s" + nova linha + "core"). Reconstruímos o objeto
        // completo antes de entregá-lo ao parser.
        var matches = Regex.Matches(text, @"NARRADOR_(?:IA|EVENT)\s+(?<json>\{[^{}]*\})", RegexOptions.Singleline);
        var selected = initialRead ? matches.Cast<Match>().TakeLast(60) : matches.Cast<Match>();
        foreach (var match in selected)
        {
            var json = match.Groups["json"].Value.Replace("\r", string.Empty).Replace("\n", string.Empty);
            ParseSiderJson(json, initialRead);
        }

        var lastMatch = matches.Count == 0 ? null : matches[matches.Count - 1];
        var lastCompleteEnd = lastMatch is null ? 0 : lastMatch.Index + lastMatch.Length;
        var trailingMarker = Math.Max(
            text.LastIndexOf("NARRADOR_IA {", StringComparison.Ordinal),
            text.LastIndexOf("NARRADOR_EVENT {", StringComparison.Ordinal));
        _siderCarry = trailingMarker >= lastCompleteEnd
            ? text[trailingMarker..][..Math.Min(text.Length - trailingMarker, 32_000)]
            : string.Empty;
    }

    private void ParseSiderJson(string text, bool suppressNarration)
    {
        try
        {
            using var json = JsonDocument.Parse(text); var root = json.RootElement;
            var eventName = root.GetProperty("event").GetString();
            if (eventName == "match_started")
            {
                _matchState.HomeId = ReadOptionalInt(root, "home_team_id");
                _matchState.AwayId = ReadOptionalInt(root, "away_team_id");
                _lastPeriod = ReadOptionalInt(root, "period");
                _inMatch = true;
                _pauseKnown = false;
                _paused = true;
                _runtimeState = "Partida detectada — verificando pausa";
                _event.Text = "Partida encontrada. Aguardando o relógio andar ou o botão Start.";
                Log("Início de partida detectado automaticamente pelo Sider.");
            }
            else if (eventName == "match_snapshot")
            {
                var now = DateTimeOffset.UtcNow;
                _inMatch = true;
                _matchState.HomeId = root.GetProperty("home_team_id").GetInt32();
                _matchState.AwayId = root.GetProperty("away_team_id").GetInt32();
                _matchState.HomeScore = root.GetProperty("home_score").GetInt32();
                _matchState.AwayScore = root.GetProperty("away_score").GetInt32();
                _matchState.Minute = root.GetProperty("clock_minutes").GetInt32();
                _matchState.Second = root.GetProperty("clock_seconds").GetInt32();
                var clockTotal = _matchState.Minute * 60 + _matchState.Second;
                var period = root.GetProperty("period").GetInt32();
                var newMatch = _lastPeriod > 0 && period < _lastPeriod ||
                               _lastClockTotal >= 0 && clockTotal + 60 < _lastClockTotal &&
                               _matchState.HomeScore == 0 && _matchState.AwayScore == 0;
                if (newMatch)
                {
                    _lastHomeScore = -1;
                    _lastAwayScore = -1;
                    _lastGoalKey = null;
                    if (!suppressNarration) Log("Nova partida reconhecida pelo reinício do período e do placar.");
                }

                _lastSiderSnapshotAt = now;
                if (!_siderConnectedLogged)
                {
                    _siderConnectedLogged = true;
                    Log($"Sider conectado: equipes {_matchState.HomeId} x {_matchState.AwayId}, placar {_matchState.HomeScore}-{_matchState.AwayScore}.");
                }
                if (_lastClockTotal >= 0 && clockTotal != _lastClockTotal)
                {
                    _paused = false;
                    _pauseKnown = true;
                    _lastClockMovement = now;
                }
                else if (_lastClockTotal == clockTotal && _lastClockMovement != DateTimeOffset.MinValue &&
                         now - _lastClockMovement > TimeSpan.FromSeconds(2.2) &&
                         now >= _visualDecisionBlockedUntil)
                {
                    _paused = true;
                    _pauseKnown = true;
                }
                _lastClockTotal = clockTotal;
                if (!suppressNarration && !newMatch && _lastPeriod > 0 && period != _lastPeriod)
                    Emit(NextPhrase(period == 2 ? "second_half" : "period_change"), "período confirmado pelo Sider");
                _lastPeriod = period;
                if (!suppressNarration && _lastHomeScore >= 0 && (_matchState.HomeScore > _lastHomeScore || _matchState.AwayScore > _lastAwayScore))
                    NarrateGoal(_matchState.HomeScore, _matchState.AwayScore, "mudança de placar confirmada pelo Sider");
                _lastHomeScore = _matchState.HomeScore;
                _lastAwayScore = _matchState.AwayScore;
            }
            else if (eventName == "goal" && !suppressNarration)
            {
                var home = ReadOptionalInt(root, "home_score");
                var away = ReadOptionalInt(root, "away_score");
                NarrateGoal(home, away, "gol confirmado diretamente pelo Sider");
            }
            else if (eventName == "match_ended")
            {
                _inMatch = false;
                _pauseKnown = false;
                _paused = true;
                _pending = null;
                _event.Text = "Partida encerrada — aguardando a próxima.";
            }
        }
        catch (Exception error)
        {
            Log($"Evento do Sider ignorado por JSON inválido: {error.Message}");
        }
    }

    private void NarrateGoal(int homeScore, int awayScore, string evidence)
    {
        var key = $"{homeScore}-{awayScore}";
        var now = DateTimeOffset.UtcNow;
        if (_lastGoalKey == key && now - _lastGoalNarrationAt < TimeSpan.FromSeconds(8)) return;
        _lastGoalKey = key;
        _lastGoalNarrationAt = now;
        _shotWatch = null;
        _restartWatch = null;
        var homeScored = homeScore > _lastHomeScore;
        var awayScored = awayScore > _lastAwayScore;
        _goalScoringTeamId = homeScored ? _matchState.HomeId : awayScored ? _matchState.AwayId : 0;
        var scoringTeam = homeScored
            ? TeamName(_matchState.HomeId, "equipe da casa")
            : awayScored ? TeamName(_matchState.AwayId, "equipe visitante") : "equipe que atacava";
        var phrase = NextPhrase("goal")
            .Replace("{artigo}", GoalArticle(scoringTeam), StringComparison.Ordinal)
            .Replace("{equipe}", scoringTeam, StringComparison.Ordinal)
            .Replace("{placar}", $"{homeScore} a {awayScore}", StringComparison.Ordinal);
        _voiceService?.SpeakImmediate("É gol!");
        Emit(phrase, evidence, true);
        _goalAwaitingPlayerKey = key;
        _goalCardCaptureUntil = now + TimeSpan.FromSeconds(9);
        _nextHudCapture = DateTimeOffset.MinValue;
        Log("Placar confirmou o gol; leitura do cartão oficial iniciada para identificar o autor sem adivinhação.");
    }

    private static int ReadOptionalInt(JsonElement root, string name) =>
        root.TryGetProperty(name, out var value) && value.ValueKind == JsonValueKind.Number ? value.GetInt32() : 0;

    private void LoadTeamNames(string activeLog)
    {
        try
        {
            var siderDirectory = Path.GetDirectoryName(activeLog);
            if (siderDirectory is null) return;
            var iniPath = Path.Combine(siderDirectory, "sider.ini");
            if (!File.Exists(iniPath)) return;
            var roots = File.ReadLines(iniPath)
                .Select(line => Regex.Match(line, "^\\s*cpk\\.root\\s*=\\s*\"(?<root>[^\"]+)\"", RegexOptions.IgnoreCase))
                .Where(match => match.Success)
                .Select(match => match.Groups["root"].Value)
                .ToArray();
            foreach (var root in roots)
            {
                var expanded = Path.GetFullPath(Path.Combine(siderDirectory, root));
                var teamFile = Path.Combine(expanded, "common", "etc", "pesdb", "Team.bin");
                if (!File.Exists(teamFile)) continue;
                var bytes = ReadPesDatabase(teamFile);
                const int recordSize = 1532;
                if (bytes.Length == 0 || bytes.Length % recordSize != 0) continue;
                for (var offset = 0; offset + recordSize <= bytes.Length; offset += recordSize)
                {
                    var id = BitConverter.ToInt32(bytes, offset + 8);
                    var nameBytes = bytes.AsSpan(offset + 88, 70);
                    var zero = nameBytes.IndexOf((byte)0);
                    if (zero >= 0) nameBytes = nameBytes[..zero];
                    var name = Encoding.UTF8.GetString(nameBytes).Trim();
                    if (id > 0 && !string.IsNullOrWhiteSpace(name)) _teamNames.TryAdd(id, name);
                }
                LoadPlayerNames(expanded);
                Log($"Banco de equipes carregado do patch ativo: {_teamNames.Count} nomes.");
                return;
            }
            Log("Banco de equipes do patch não encontrado; IDs continuarão visíveis para diagnóstico.");
        }
        catch (Exception error)
        {
            Log($"Não foi possível carregar os nomes das equipes: {error.Message}");
        }
    }

    private void LoadPlayerNames(string databaseRoot)
    {
        try
        {
            var playerFile = Path.Combine(databaseRoot, "common", "etc", "pesdb", "Player.bin");
            if (!File.Exists(playerFile)) return;
            var bytes = ReadPesDatabase(playerFile);
            const int recordSize = 312;
            if (bytes.Length == 0 || bytes.Length % recordSize != 0) return;
            for (var offset = 0; offset + recordSize <= bytes.Length; offset += recordSize)
            {
                var nameBytes = bytes.AsSpan(offset + 129, 50);
                var zero = nameBytes.IndexOf((byte)0);
                if (zero >= 0) nameBytes = nameBytes[..zero];
                var name = Encoding.UTF8.GetString(nameBytes).Trim();
                var normalized = NormalizeSearch(name);
                if (normalized.Length >= 3)
                {
                    var playerId = BitConverter.ToInt32(bytes, offset + 8);
                    _knownPlayerNames.TryAdd(normalized, name);
                    if (playerId > 0) _playerNamesById.TryAdd(playerId, name);
                }
            }
            LoadPlayerAssignments(databaseRoot);
            Log($"Base completa do patch carregada: {_teamNames.Count} equipes, {_playerNamesById.Count} jogadores e " +
                $"{_playersByTeam.Sum(entry => entry.Value.Count)} vínculos jogador-equipe.");
        }
        catch (Exception error)
        {
            Log($"Os nomes dos jogadores serão lidos somente pela tela: {error.Message}");
        }
    }

    private void LoadPlayerAssignments(string databaseRoot)
    {
        var assignmentFile = Path.Combine(databaseRoot, "common", "etc", "pesdb", "PlayerAssignment.bin");
        if (!File.Exists(assignmentFile)) return;
        var bytes = ReadPesDatabase(assignmentFile);
        const int recordSize = 16;
        if (bytes.Length == 0 || bytes.Length % recordSize != 0) return;
        for (var offset = 0; offset + recordSize <= bytes.Length; offset += recordSize)
        {
            var playerId = BitConverter.ToInt32(bytes, offset + 4);
            var teamId = BitConverter.ToInt32(bytes, offset + 8);
            if (playerId <= 0 || teamId <= 0 || !_playerNamesById.ContainsKey(playerId)) continue;
            if (!_playersByTeam.TryGetValue(teamId, out var players))
            {
                players = [];
                _playersByTeam.Add(teamId, players);
            }
            players.Add(playerId);
        }
    }

    private static byte[] ReadPesDatabase(string path)
    {
        var bytes = File.ReadAllBytes(path);
        if (bytes.Length < 16 || !bytes.AsSpan(3, 5).SequenceEqual("WESYS"u8)) return bytes;
        var packedLength = BitConverter.ToInt32(bytes, 8);
        if (packedLength <= 0 || 16 + packedLength > bytes.Length) return [];
        using var packed = new MemoryStream(bytes, 16, packedLength, false);
        using var zlib = new ZLibStream(packed, CompressionMode.Decompress);
        using var raw = new MemoryStream();
        zlib.CopyTo(raw);
        return raw.ToArray();
    }

    private void UpdateMatchLabel()
    {
        if (_processId is null)
        {
            _match.Text = "PES fechado — narrador aguardando automaticamente";
            return;
        }
        var home = TeamName(_matchState.HomeId, "Casa"); var away = TeamName(_matchState.AwayId, "Visitante");
        var state = !_inMatch ? "menus/carregamento" : !_pesInForeground ? "outra janela — suspenso" : !_pauseKnown ? "pausa sendo verificada" : _paused ? "PAUSADO" : "AO VIVO";
        _match.Text = _inMatch
            ? $"{home} {_matchState.HomeScore} × {_matchState.AwayScore} {away}   {_matchState.Minute:00}:{_matchState.Second:00}   [{state}]"
            : $"PES aberto — {state}";
    }

    private string TeamName(int id, string fallback) =>
        _teamNames.TryGetValue(id, out var name) ? NormalizeDisplayName(name) : id > 0 ? $"{fallback} (ID {id})" : fallback;

    private static string NormalizeDisplayName(string value) =>
        string.Join(' ', value.ToLowerInvariant().Split(' ', StringSplitOptions.RemoveEmptyEntries)
            .Select(word => word.Length == 0 ? word : char.ToUpperInvariant(word[0]) + word[1..]));

    private static string GoalArticle(string team)
    {
        var normalized = NormalizeSearch(team);
        if (normalized.EndsWith("A", StringComparison.Ordinal) ||
            normalized is "FRANCA" or "ARGENTINA" or "INGLATERRA" or "ITALIA" or "ESPANHA" or "ALEMANHA")
            return "da";
        return "do";
    }

    private void Emit(string phrase, string evidence, bool urgent = false)
    {
        _event.Text = phrase; Log($"NARRAÇÃO: {phrase} | evidência: {evidence}"); Speak(phrase, urgent);
    }

    private void PreparePhraseBags()
    {
        AddPhrases("low_pass",
            "Toca a bola e mantém a posse.", "Passe curto, com segurança.", "Faz a bola correr de pé em pé.",
            "Trabalha a posse pelo chão.", "A equipe troca passes.", "Passe firme para o companheiro.",
            "Entrega a bola e se movimenta.", "Circula a bola com tranquilidade.", "Apoio próximo e passe rápido.",
            "Toca de primeira para dar velocidade.", "Prefere o passe simples.", "A bola segue rasteira.",
            "Mais um passe na construção da jogada.", "Gira a posse de um lado para o outro.",
            "Busca uma opção curta.", "A equipe mantém a bola trabalhando por baixo.",
            "Passe seguro para continuar o ataque.", "Recebeu e já soltou a bola.");
        AddPhrases("long_pass",
            "Inverte o jogo com um passe mais longo.", "Estica a jogada para o outro setor.",
            "Procura o companheiro mais adiantado.", "Passe longo para acelerar o ataque.",
            "Muda o lado da jogada.", "Lança a bola à frente.", "Abre o jogo com um passe comprido.",
            "Busca espaço do outro lado do campo.", "Tenta ganhar terreno com o lançamento.",
            "A bola atravessa uma boa faixa do gramado.", "Passe longo procurando a subida do ataque.",
            "Inversão para fugir da marcação.", "Levanta a cabeça e procura longe.",
            "Acelera a transição com um passe esticado.");
        AddPhrases("through_ball",
            "Tentou a bola enfiada!", "Passe em profundidade procurando o ataque.",
            "Colocou a bola no espaço vazio.", "Procura romper a defesa pelo chão.",
            "Bola enfiada entre os marcadores!", "Acelera a jogada com o passe vertical.",
            "Procura o corredor entre os zagueiros.", "Passe vertical para atacar a última linha.",
            "Tenta deixar o companheiro na corrida.", "Enfiada perigosa por dentro.",
            "Viu o espaço e colocou a bola ali.", "Busca surpreender a defesa com profundidade.",
            "Passe agudo na direção do ataque.", "A bola entra nas costas da marcação.",
            "Tentativa de quebrar as linhas pelo meio.", "Solta a bola para quem vem de frente.");
        AddPhrases("lofted_through",
            "Bola enfiada por cobertura!", "Levanta por cima da defesa.",
            "Passe de cavadinha procurando o atacante.", "Tenta surpreender a última linha pelo alto.",
            "Coloca por cima dos marcadores.", "Passe alto nas costas da defesa.",
            "Busca o atacante com uma bola levantada.", "A defesa precisa correr de volta.",
            "Lançamento por cobertura para o espaço.", "A bola passa sobre a última linha.");
        AddPhrases("lofted_pass",
            "Faz o lançamento pelo alto.", "Levanta a bola procurando o companheiro.",
            "A bola viaja pelo alto.", "Lançamento buscando o setor ofensivo.",
            "Alça a bola para a frente.", "Procura uma referência com o passe aéreo.",
            "Tira a bola da pressão pelo alto.", "Lançamento aberto em direção ao ataque.",
            "A defesa acompanha a bola levantada.", "Busca ganhar campo com o passe pelo alto.",
            "Bola longa para disputar no setor ofensivo.", "Manda para a frente e reorganiza o time.");
        AddPhrases("cross",
            "Levantamento para a área!", "Cruzou buscando quem vem por dentro.",
            "Manda a bola para o meio da área.", "Cruzamento perigoso na área!",
            "A bola vem pelo alto para a defesa afastar.", "Caprichou no cruzamento!",
            "Bola levantada na direção da marca do pênalti.", "Cruzamento fechado e a defesa fica atenta.",
            "Coloca na área procurando o cabeceio.", "Levantamento vindo do lado do campo.",
            "A bola atravessa a área pelo alto.", "Cruzamento buscando o segundo poste.",
            "Manda para a zona de perigo.", "Tem gente chegando, vem bola na área!",
            "Cruzou com força para o meio.", "A defesa se prepara para cortar o levantamento.");
        AddPhrases("shot",
            "Bateu para o gol!", "Finalizou!", "Arriscou a batida!", "Preparou e chutou!",
            "Soltou o pé em direção ao gol!", "Tentativa de finalização!", "Vai para a batida!",
            "Chutou buscando o canto!", "Abriu espaço e bateu!", "A bola parte em direção à meta!",
            "Finalização rápida!", "Arriscou de onde estava!", "Girou e mandou para o gol!",
            "Chute firme na direção da baliza!", "Bateu sem pensar duas vezes!",
            "Tentou surpreender o goleiro!", "A jogada termina em finalização!", "É chute para o gol!");
        AddPhrases("high_shot",
            "Bateu forte pelo alto!", "A finalização ganha altura!", "Chute levantado em direção ao gol!",
            "Mandou a bola pelo alto!", "A batida sobe na direção da meta!", "Finalização alta e perigosa!",
            "A bola viaja pelo alto depois do chute!", "Pegou embaixo da bola na finalização!",
            "Chute forte com trajetória elevada!", "Arrisca uma batida por cima!");
        AddPhrases("goal",
            "É gol! A bola está no fundo da rede!", "Gol! O placar agora é {placar}!",
            "É gol {artigo} {equipe}! Gol confirmado!", "Balançou a rede! É gol {artigo} {equipe}!",
            "A bola entrou! Pode comemorar!", "Gol confirmado pelo placar!",
            "É gol! {equipe} manda para o fundo da rede!", "Pode festejar! {equipe} marcou!",
            "Explode a torcida! Gol {artigo} {equipe}!", "Tá lá dentro! O marcador aponta {placar}!",
            "Gol confirmado! {equipe} muda a história da partida!", "A rede balançou! {placar} no marcador!",
            "É gol {artigo} {equipe}! A bola morreu dentro do gol!", "Saiu o gol! O placar passa a {placar}!",
            "Pode soltar o grito! Gol {artigo} {equipe}!", "A jogada termina no fundo da rede! É gol!",
            "É gol {artigo} {equipe}! A bola entrou pedindo desculpa e tudo!", "Gol {artigo} {equipe}! O goleiro procurou o controle e a bola já estava lá dentro!",
            "Rede balançando! Hoje a bola veio com GPS e endereço certo!", "Gol! A defesa piscou, e a bola aproveitou a promoção!");
        AddPhrases("post",
            "Na trave! A bola bateu, fez suspense e disse: hoje não!", "Na trave! O gol ficou devendo um pouquinho de sorte.",
            "Na trave! A bola beijou o poste e voltou dando risada.", "Carimbou a trave! Quase pediu música, mas faltou entrar.",
            "Na trave! O poste entrou na jogada como se fosse zagueiro.", "Explodiu na trave! Foi por um detalhe que o placar não mudou.");
        AddPhrases("long_range_shot",
            "Arriscou de fora da área!", "Olha o chute de longe!", "Bateu de fora da área, sem pedir licença!",
            "Viu o gol lá de longe e soltou a pancada!", "Tentou surpreender de fora da área!",
            "Chutou a desgraçada da bola lá de longe!", "É de fora da área, segura essa!",
            "Mandou de longe! Se entra, pode fechar a live e entregar o prêmio.");
        AddPhrases("save",
            "Defendeu o goleiro! Espalmou o perigo para longe.", "O goleiro buscou! Que defesa importante.",
            "Parou no goleiro! A finalização tinha endereço.", "O goleiro disse não e salvou a equipe!",
            "Defesaça! A bola já estava namorando a rede.", "Pegou! O goleiro apareceu na hora certa.");
        AddPhrases("blocked_shot",
            "Travado pela defesa! O chute não passou.", "A zaga se jogou na bola e salvou o lance.",
            "Bateu, mas encontrou uma parede na frente.", "A defesa bloqueia! Hoje tem zagueiro trabalhando.",
            "O chute morreu no meio do caminho.", "Travou na hora certa! A defesa não deixou chegar.");
        AddPhrases("corner_awarded",
            "É escanteio! A defesa mandou para o canto.", "Escanteio confirmado! Vem bola na área.",
            "Saiu pela linha de fundo e o árbitro aponta o cantinho.", "É córner! Junta todo mundo na área que vem confusão.",
            "Escanteio! O goleiro já começa a organizar a bagunça.", "Vai ter bola parada no canto do campo.");
        AddPhrases("corner_taken",
            "Cobrou o escanteio! A bola viaja para a área.", "Vem cobrança de escanteio, segura essa muvuca!",
            "Levantou do cantinho! Agora é disputa pelo alto.", "Escanteio cobrado, e a área virou território sem lei.",
            "Mandou para a área no escanteio! Quem subir melhor leva.");
        AddPhrases("corner_short",
            "Escanteio curto! Preferiu começar a jogada por baixo.", "Tocou curto no escanteio, querendo pegar a defesa distraída.",
            "Nada de chuveirinho: escanteio cobrado por baixo.", "Sai a cobrança curta no canto do campo.");
        AddPhrases("goal_kick",
            "Tiro de meta! A bola saiu e o goleiro vai repor.", "É tiro de meta, sem susto para o goleiro.",
            "Passou pela linha de fundo. Bola do goleiro.", "Tiro de meta! A finalização não encontrou o alvo.");
        AddPhrases("throw_in",
            "É lateral! A bola saiu pelo lado.", "Arremesso lateral, hora de reorganizar a jogada.",
            "Saiu pela linha lateral. A posse será retomada com as mãos.", "Lateral marcado! A bola volta ao jogo daqui a pouco.");
        AddPhrases("near_miss",
            "Passou perto! A bola tirou tinta da trave.", "Quase! Faltou um suspiro para acertar o gol.",
            "Foi por pouco! A torcida já estava levantando da cadeira.", "Passou rente à trave! A bola fez o goleiro congelar.",
            "Quase um golaço! A bola escolheu passear do lado de fora.", "Chegou muito perto! O gol escapou por centímetros.");
        AddPhrases("wide_shot",
            "Foi para fora! A bola tinha outro compromisso hoje.", "Passou longe! A arquibancada recebeu essa de presente.",
            "Chute para fora! Dessa vez a mira pediu férias.", "Mandou por cima e o placar segue igual.",
            "Foi longe da meta! O goleiro só acompanhou com os olhos.", "Para fora! A bola foi visitar outra parte do estádio.");
        AddPhrases("second_half", "Começa a segunda etapa da partida.", "Bola rolando para o segundo tempo.");
        AddPhrases("period_change", "A partida muda de período.", "Recomeça o jogo.");
        AddPhrases("generic_play", "A jogada continua.", "A equipe tenta avançar.");
        AddPhrases("intent_low_pass", "Tenta o passe.", "Procura um companheiro para tocar.", "Prepara o passe pelo chão.", "Tenta manter a posse.", "Busca uma opção curta.", "Aciona o passe rasteiro.", "Quer fazer a bola circular.", "Tenta sair da pressão com um passe.");
        AddPhrases("intent_through_ball", "Procura a bola enfiada.", "Tenta o passe em profundidade.", "Busca o atacante no espaço.", "Arrisca a bola entre os marcadores.", "Quer quebrar a linha defensiva.", "Procura alguém nas costas da defesa.", "Tenta acelerar pelo corredor central.", "Aciona o passe vertical.");
        AddPhrases("intent_cross", "Tenta levantar a bola.", "Prepara o cruzamento.", "Procura alguém pelo alto.", "Arrisca o lançamento para a frente.", "Quer colocar a bola na área.", "Prepara o passe aéreo.", "Tenta explorar o jogo pelo alto.", "Busca um companheiro dentro da área.");
        AddPhrases("intent_shot", "Vai para a finalização!", "Prepara o chute!", "Tenta bater para o gol!", "Arrisca a finalização!", "Aciona o comando de chute!", "Quer concluir a jogada!", "Tenta mandar na direção da meta!", "Se prepara para bater!");
        AddExtendedPhraseLibrary();
        AddLiveComedyPhrases();
        AddNaturalCommentaryPhrases();
        ShufflePhraseBags();
    }

    private void AddPhrases(string key, params string[] phrases) => _phraseBags[key] = new Queue<string>(phrases.OrderBy(_ => _random.Next()));

    // Biblioteca combinatória: gera frases completas e diferentes no arranque,
    // evitando carregar um arquivo gigante e mantendo a variedade por partida.
    private void AddExtendedPhraseLibrary()
    {
        var total = 0;
        total += AddCombinations("low_pass",
            ["Trabalha", "Constrói", "Circula", "Administra", "Valoriza", "Movimenta"],
            ["a posse", "a bola", "o jogo", "o ataque", "a construção", "a saída"],
            ["com calma.", "pelo chão.", "com inteligência.", "sem rifar a bola.", "de pé em pé.", "procurando espaço."]);
        total += AddCombinations("long_pass",
            ["Estica", "Inverte", "Lança", "Muda", "Projeta", "Acelera"],
            ["a jogada", "o ataque", "a posse", "a transição", "o jogo", "o corredor"],
            ["com uma bola longa.", "para ganhar terreno.", "na direção do ataque.", "fugindo da marcação.", "buscando o lado oposto.", "com visão de jogo."]);
        total += AddCombinations("through_ball",
            ["Enxerga", "Acha", "Procura", "Tenta", "Desenha", "Coloca"],
            ["o espaço", "o corredor", "a brecha", "as costas da defesa", "a linha de passe", "a profundidade"],
            ["com uma bola enfiada.", "para deixar o ataque correr.", "entre os defensores.", "com passe vertical.", "quebrando as linhas.", "no tempo da jogada."]);
        total += AddCombinations("cross",
            ["Levanta", "Capricha", "Manda", "Despeja", "Coloca", "Busca"],
            ["a bola na área", "o cruzamento", "uma bola perigosa", "a chance pelo alto", "o levantamento", "o segundo poste"],
            ["para quem vem chegando.", "com veneno.", "no coração da área.", "procurando o cabeceio.", "para decidir a jogada.", "e a defesa se vira."]);
        total += AddCombinations("shot",
            ["Bate", "Finaliza", "Arrisca", "Solta", "Dispara", "Chuta"],
            ["com força", "de primeira", "de fora", "buscando o canto", "sem medo", "na direção da meta"],
            ["e testa o goleiro.", "para decidir a jogada.", "com perigo.", "fazendo a torcida prender a respiração.", "para colocar fogo no jogo.", "e a bola vai para o gol."]);
        total += AddCombinations("high_shot",
            ["A finalização sobe", "A bola ganha altura", "A batida vem alta", "O chute viaja pelo alto", "A bola se levanta", "A tentativa encobre a área"],
            ["com muita força", "em direção ao gol", "buscando o ângulo", "na direção da baliza", "sobre a defesa", "com trajetória perigosa"],
            ["e o lance segue aberto.", "para preocupar o goleiro.", "com muito perigo.", "e a torcida acompanha.", "na tentativa de surpreender.", "até a área adversária."]);
        total += AddCombinations("goal",
            ["É gol {artigo} {equipe}!", "Gol {artigo} {equipe}!", "A rede balançou para {equipe}!", "Explode a torcida de {equipe}!", "A bola entrou para {equipe}!", "Que festa de {equipe}!"],
            ["A bola encontrou", "A jogada terminou no", "O ataque escreveu", "O placar registrou", "A torcida soltou", "O estádio sentiu"],
            ["o fundo da rede!", "mais um capítulo do jogo!", "um gol para comemorar!", "uma explosão de alegria!", "o grito que estava preso!", "a emoção do futebol!"]);
        total += AddCombinations("post",
            ["Na trave!", "Carimbou a trave!", "Explodiu no poste!", "Beijou a trave!", "A trave salvou!", "Que susto na trave!"],
            ["A bola", "O chute", "A finalização", "A jogada", "A tentativa", "O ataque"],
            ["quase virou gol.", "fez a torcida congelar.", "tirou tinta do poste.", "voltou por detalhe.", "ficou a um palmo da rede.", "merecia mais sorte."]);
        total += AddCombinations("near_miss",
            ["Passou perto!", "Quase!", "Foi por pouco!", "Rente à trave!", "Que chegada!", "O gol quase saiu!"],
            ["A bola", "O chute", "A finalização", "A tentativa", "A jogada", "O ataque"],
            ["escapou por centímetros.", "fez o goleiro só olhar.", "quase achou o canto.", "assustou todo mundo.", "passou tirando tinta.", "não entrou por detalhe."]);
        total += AddCombinations("wide_shot",
            ["Foi para fora!", "Passou longe!", "A mira não ajudou!", "Sem direção!", "Não encontrou o alvo!", "Chute para fora!"],
            ["A bola", "A finalização", "A tentativa", "O chute", "A batida", "A jogada"],
            ["foi parar longe da meta.", "não levou perigo ao goleiro.", "saiu sem endereço.", "visitou a arquibancada.", "passou distante do gol.", "não mudou o placar."]);
        Log($"Biblioteca expandida: {total} novas frases combinadas; total disponível: {_phraseBags.Values.Sum(bag => bag.Count)}.");
    }

    private int AddCombinations(string key, string[] starts, string[] middles, string[] endings)
    {
        if (!_phraseBags.TryGetValue(key, out var bag)) return 0;
        var added = 0;
        foreach (var start in starts)
        foreach (var middle in middles)
        foreach (var ending in endings)
        {
            bag.Enqueue($"{start} {middle} {ending}");
            added++;
        }
        return added;
    }

    private void AddLiveComedyPhrases()
    {
        AddExtraPhrases("wide_shot",
            "E ele chuta pra fora! Essa bola foi parar em outro CEP.",
            "Meu amigo, essa finalização pediu GPS e mesmo assim se perdeu.",
            "Esse chute passou tão longe que o goleiro nem precisou trabalhar.",
            "Assim fica difícil! A mira tirou folga nessa jogada.",
            "Vai passar vergonha na live desse jeito? A bola foi embora sem avisar.",
            "Melhora esse passe e esse chute aí, porque a torcida já está reclamando.",
            "A bola saiu com tanta força que parece que queria ir embora mais cedo.",
            "Esse lance vai render meme no fim da partida, pode anotar.",
            "Tentou resolver sozinho e mandou a chance passear na arquibancada.",
            "Alguém avisa que o gol é ali! Hoje a pontaria está de brincadeira.");
        AddExtraPhrases("near_miss",
            "Passou pertinho! Dessa vez a bola quase perdoou a mira.",
            "Quase saiu o gol! A live já estava pronta para explodir.",
            "Por centímetros! Até o narrador levantou da cadeira.",
            "Foi por pouco — dessa vez a zoeira fica para depois.",
            "A bola tirou tinta da trave! Quase uma jogada de cinema.");
        AddExtraPhrases("post",
            "Na trave! A trave entrou na defesa e ganhou o prêmio de melhor zagueira.",
            "Carimbou o poste! O gol estava quase aceitando o convite.",
            "Na trave! A bola fez tudo certo, menos entrar.",
            "Que maldade da trave! A torcida já tinha começado a comemorar.");
        AddExtraPhrases("low_pass",
            "Passe simples, do jeito que a live gosta: sem inventar moda.",
            "Boa, agora sim! Toca e aparece para o jogo.",
            "Mantém a calma, porque futebol também é conversa com a bola.",
            "Passe certo para evitar o tribunal da live.");
        AddExtraPhrases("long_pass",
            "Bola longa! Se encaixar, a live vai à loucura; se não, vira corte engraçado.",
            "Tentou esticar. Agora é correr para não deixar a jogada morrer.");
        AddExtraPhrases("through_ball",
            "Olhou, calculou e tentou enfiar. A live aprovou a coragem.",
            "Bola enfiada! É dessas que deixam a defesa procurando o replay.",
            "Olha a bola enfiada... lá ele! Mas a intenção foi bonita.",
            "Metida de bola no espaço... lá ele! A defesa que se vire agora.",
            "Que bola enfiada! Lá ele, mas o atacante entendeu o recado.");
        AddExtraPhrases("shot",
            "Chutou! Agora não vale mandar para a arquibancada, hein.",
            "Vai na batida! A live inteira prendeu a respiração.",
            "Chutou a desgraçada da bola! Agora vamos ver se ela respeita o gol.",
            "Ele soltou a desgraçada da bola! O goleiro que resolva essa conversa.",
            "Chutou com raiva! A desgraçada da bola saiu voando.");
    }

    private void AddExtraPhrases(string key, params string[] phrases)
    {
        if (!_phraseBags.TryGetValue(key, out var bag)) return;
        foreach (var phrase in phrases) bag.Enqueue(phrase);
    }

    private void AddNaturalCommentaryPhrases()
    {
        AddExtraPhrases("low_pass",
            "Calma, calma... achou o companheiro e respirou no lance.",
            "É isso. Sem pressa, aproxima e joga junto.",
            "Boa leitura. Não tinha espaço para inventar, então tocou certo.",
            "Ele dá uma segurada no jogo. Às vezes o bonito é não complicar.",
            "Olha o time se oferecendo. Quando todo mundo se mexe, a bola agradece.",
            "Toca, passa, recebe... agora a jogada começa a ter cara.",
            "A bola está obedecendo. Daqui a pouco aparece uma brecha.",
            "Nada de herói agora: passe curto e jogo vivo.");
        AddExtraPhrases("long_pass",
            "Virou o jogo! Se achar o parceiro ali, abre um campo inteiro para correr.",
            "Ele levantou a cabeça e viu o que a defesa não viu.",
            "Bola longa na medida? Vamos ver se o domínio acompanha a ideia.",
            "Tem endereço esse passe. Agora o destinatário precisa assinar o recebimento.",
            "A bola viaja e a defesa corre para apagar o incêndio.",
            "Mudou o lado do campo. É futebol de tabuleiro quando encaixa assim.");
        AddExtraPhrases("through_ball",
            "Olha a enfiada! Se o atacante entender a ideia, sai cara a cara.",
            "Passou no corredor que ninguém tinha visto. Agora acelera!",
            "A defesa deu meio metro; ele tentou transformar meio metro em chance.",
            "Que visão! A bola vai onde o marcador não consegue chegar a tempo.",
            "Ele achou a passagem secreta da defesa.",
            "Essa bola enfiada é convite para correria. Quem chegar primeiro manda no lance.");
        AddExtraPhrases("cross",
            "Vem bola na área! Agora é aquela hora em que todo mundo vira centroavante.",
            "Caprichou no levantamento. Só não vale cabecear para o estacionamento.",
            "A bola está no ar e a área virou reunião de condomínio: ninguém quer sair da frente.",
            "Cruzamento com endereço. Quem aparecer bem pode mudar tudo.",
            "Olha a bola viajando! O goleiro pensa em sair, os zagueiros pensam em rezar.",
            "É bola na área. Segura a emoção porque esse tipo de lance não avisa.");
        AddExtraPhrases("shot",
            "Agora! Bateu... é daqueles lances que fazem a live ficar em silêncio por meio segundo.",
            "Ele puxou para a batida. Coragem não faltou, vamos ver a pontaria.",
            "Chutou com vontade! Se entrar, vira clipe; se não entrar, vira debate.",
            "A defesa deu espaço e ele falou: então eu vou tentar.",
            "Olha a batida! O goleiro que se explique com essa bola.",
            "Ele não pensou duas vezes. Às vezes é exatamente isso que o jogo pede.",
            "Finalizou! Agora a bola decide se quer ser estrela ou meme.");
        AddExtraPhrases("high_shot",
            "A bola subiu! Tem gente pedindo ângulo, tem goleiro pedindo socorro.",
            "Chute alto. Se baixar na hora certa, vira pintura.",
            "Ela ganhou altura e a torcida acompanha com o pescoço lá em cima.",
            "Olha a curva da bola! Isso aí não é chute, é carta com destino ao gol.");
        AddExtraPhrases("goal",
            "É gol {artigo} {equipe}! Pode gritar, pode comemorar, pode até acordar o vizinho!",
            "Gol {artigo} {equipe}! A bola entrou e a live virou carnaval!",
            "É gol {artigo} {equipe}! A defesa ficou olhando e a rede trabalhou.",
            "Gol {artigo} {equipe}! Essa daí não tinha VAR, tinha endereço certo.",
            "É gol {artigo} {equipe}! A jogada veio bonita e terminou melhor ainda.",
            "Gol {artigo} {equipe}! Quem piscou perdeu; quem viu vai lembrar.");
        AddExtraPhrases("post",
            "Na trave! A bola foi tão perto que o poste quase pediu autógrafo.",
            "Trave! O gol olhou para a bola e falou: hoje eu não assino isso.",
            "Na trave! Essa foi aquela que faz o jogador olhar para o céu e negociar com o universo.",
            "Bateu no poste! Até a rede achou que ia receber visita.");
        AddExtraPhrases("near_miss",
            "Passou perto! A bola quase fez a live perder o juízo.",
            "Por um fio! O goleiro já estava virando espectador.",
            "Quase, quase! Se essa entra, era abraço coletivo na transmissão.",
            "Raspou a trave! Essa bola está fazendo suspense demais.");
        AddExtraPhrases("wide_shot",
            "E ele manda para fora... calma, a bola não precisava fugir da transmissão inteira.",
            "Foi longe! A finalização saiu com mais confiança do que direção.",
            "Para fora! A ideia era boa; a execução pediu para não ser identificada.",
            "Meu amigo, o gol está ali. A bola recebeu o mapa, mas ignorou.",
            "Chutou para fora! É o tipo de lance que faz a live olhar um para o outro e ficar em silêncio.",
            "Não foi dessa vez. A bola foi tão longe que já deve estar procurando carona para voltar.");
    }

    private void ShufflePhraseBags()
    {
        foreach (var key in _phraseBags.Keys.ToArray())
            _phraseBags[key] = new Queue<string>(_phraseBags[key].OrderBy(_ => _random.Next()));
    }

    private string NextPhrase(string key)
    {
        if (!_phraseBags.TryGetValue(key, out var bag) || bag.Count == 0) return key;
        var phrase = bag.Dequeue();
        bag.Enqueue(phrase);
        if (bag.Count > 1 && bag.Peek() == phrase)
        {
            var next = bag.Dequeue(); bag.Enqueue(next);
        }
        return phrase;
    }

    private void Speak(string text, bool urgent = false)
    {
        if (_voice.Checked) _voiceService?.Speak(text, urgent);
    }

    private void ThreadSafeLog(string text)
    {
        if (IsDisposed) return;
        if (InvokeRequired)
        {
            try { BeginInvoke(new Action(() => Log(text))); } catch { }
        }
        else Log(text);
    }

    private void Log(string text)
    {
        var line = $"[{DateTime.Now:HH:mm:ss.fff}] {text}{Environment.NewLine}";
        _history.AppendText(line);
        try { File.AppendAllText(_runtimeLogPath, line); } catch { }
    }

    private static string FindProjectRoot()
    {
        var directory = new DirectoryInfo(AppContext.BaseDirectory);
        while (directory is not null)
        {
            if (Directory.Exists(Path.Combine(directory.FullName, "config")) &&
                Directory.Exists(Path.Combine(directory.FullName, "models"))) return directory.FullName;
            directory = directory.Parent;
        }
        return AppContext.BaseDirectory;
    }
    private static string Names(ushort value)
    {
        (ushort,string)[] map=[(0x1,"↑"),(0x2,"↓"),(0x4,"←"),(0x8,"→"),(0x10,"Start"),(0x20,"Back"),(0x40,"L3"),(0x80,"R3"),(0x100,"L1"),(0x200,"R1"),(0x1000,"X/A"),(0x2000,"Círculo/B"),(0x4000,"Quadrado/X"),(0x8000,"Triângulo/Y")];
        var names=map.Where(item=>(value&item.Item1)!=0).Select(item=>item.Item2).ToArray(); return names.Length==0?"—":string.Join(" + ",names);
    }
    private static double Distance(BallVector a, BallVector b) => Math.Sqrt(Math.Pow(a.X-b.X,2)+Math.Pow(a.Y-b.Y,2)+Math.Pow(a.Z-b.Z,2));
    private void CloseProcess() { if(_processHandle!=IntPtr.Zero) CloseHandle(_processHandle); _processHandle=IntPtr.Zero; _processId=null; }
    protected override void OnFormClosed(FormClosedEventArgs e) { _timer.Stop(); FinalizeBallSessionAudit("narrador encerrado"); CloseProcess(); _hudOcr?.Dispose(); _voiceService?.Dispose(); base.OnFormClosed(e); }

    private sealed class MatchState { public int HomeId; public int AwayId; public int HomeScore; public int AwayScore; public int Minute; public int Second; }
    private readonly record struct BallVector(float X,float Y,float Z);
    private sealed record PlayerObservation(string Name, DateTimeOffset SeenAt);
    private sealed record ConfirmedAction(string Kind, string? PlayerName, DateTimeOffset Time, string? Side);
    private sealed record PendingIntent(string Id,string Label,DateTimeOffset Time,BallVector? Ball,string? PlayerName);
    private sealed record ShotWatch(DateTimeOffset StartedAt,int HomeScore,int AwayScore,float LastX,float InitialX,int ApproachDirection,bool ReachedGoalLine);
    private sealed record RestartWatch(DateTimeOffset StartedAt,string ExitKind,bool ShotRelated,string? SpotKind,DateTimeOffset StableSince,BallVector LastBall);
    [DllImport("kernel32.dll",SetLastError=true)] private static extern IntPtr OpenProcess(uint access,bool inherit,int pid);
    [DllImport("kernel32.dll",SetLastError=true)] [return:MarshalAs(UnmanagedType.Bool)] private static extern bool ReadProcessMemory(IntPtr process,nuint address,byte[] buffer,nuint size,out nuint read);
    [DllImport("kernel32.dll",SetLastError=true)] private static extern nuint VirtualQueryEx(IntPtr process,nuint address,out MemoryBasicInformation64 buffer,nuint length);
    [DllImport("kernel32.dll")] [return:MarshalAs(UnmanagedType.Bool)] private static extern bool CloseHandle(IntPtr handle);
    [DllImport("user32.dll")] private static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")] private static extern uint GetWindowThreadProcessId(IntPtr window, out uint processId);
    [DllImport("user32.dll")] [return: MarshalAs(UnmanagedType.Bool)] private static extern bool GetWindowRect(IntPtr window, out WindowRect rect);
    [DllImport("user32.dll")] private static extern IntPtr GetWindowDC(IntPtr window);
    [DllImport("user32.dll")] private static extern int ReleaseDC(IntPtr window, IntPtr deviceContext);
    [DllImport("gdi32.dll")] [return: MarshalAs(UnmanagedType.Bool)] private static extern bool StretchBlt(IntPtr destination, int xDestination, int yDestination, int widthDestination, int heightDestination, IntPtr source, int xSource, int ySource, int widthSource, int heightSource, uint rasterOperation);
    [DllImport("xinput1_4.dll",EntryPoint="XInputGetState")] private static extern uint XInputGetState(uint index,out XInputState state);
    [StructLayout(LayoutKind.Sequential)] private struct WindowRect { public int Left; public int Top; public int Right; public int Bottom; }
    [StructLayout(LayoutKind.Sequential)] private struct MemoryBasicInformation64 { public ulong BaseAddress; public ulong AllocationBase; public uint AllocationProtect; public uint PartitionId; public ulong RegionSize; public uint State; public uint Protect; public uint Type; }
    [StructLayout(LayoutKind.Sequential)] private struct XInputState { public uint PacketNumber; public XInputGamepad Gamepad; }
    [StructLayout(LayoutKind.Sequential)] private struct XInputGamepad { public ushort Buttons;public byte LeftTrigger;public byte RightTrigger;public short ThumbLX;public short ThumbLY;public short ThumbRX;public short ThumbRY; }
}
