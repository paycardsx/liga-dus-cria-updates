using System.Runtime.InteropServices;
using System.Text.Json;
using System.Windows.Forms;

ApplicationConfiguration.Initialize();
Application.Run(new ProbeForm());

internal sealed class ProbeForm : Form
{
    private readonly Label _status = new();
    private readonly Label _instructions = new();
    private readonly TextBox _events = new();
    private readonly System.Windows.Forms.Timer _timer = new() { Interval = 8 };
    private readonly Dictionary<int, XInputState> _previous = [];
    private readonly List<object> _records = [];
    private readonly string _output;
    private int? _activeSlot;

    public ProbeForm()
    {
        Text = "Calibrar controle — Narrador IA PES 2021";
        Width = 900;
        Height = 650;
        StartPosition = FormStartPosition.CenterScreen;
        TopMost = true;
        BackColor = System.Drawing.Color.FromArgb(18, 28, 40);
        ForeColor = System.Drawing.Color.White;

        _status.SetBounds(20, 18, 840, 34);
        _status.Font = new System.Drawing.Font("Segoe UI", 15, System.Drawing.FontStyle.Bold);
        _instructions.SetBounds(20, 60, 840, 90);
        _instructions.Font = new System.Drawing.Font("Segoe UI", 11);
        _instructions.Text = "Pressione, um de cada vez: X, Círculo, Quadrado, Triângulo, L1, R1, L2, R2, L3 e R3.\r\nDepois mova os dois analógicos e o direcional. Pressione F8 para salvar e encerrar.";
        _events.SetBounds(20, 160, 840, 420);
        _events.Multiline = true;
        _events.ReadOnly = true;
        _events.ScrollBars = ScrollBars.Vertical;
        _events.BackColor = System.Drawing.Color.FromArgb(8, 14, 22);
        _events.ForeColor = System.Drawing.Color.Lime;
        _events.Font = new System.Drawing.Font("Consolas", 10);
        Controls.AddRange([_status, _instructions, _events]);

        var project = @"C:\Users\ALIENWARE\Documents\Jogos\Liga Dus Cria\Narrador IA PES 2021";
        _output = Path.Combine(project, "artifacts", "step-06", "controller", "calibration-events.json");
        Directory.CreateDirectory(Path.GetDirectoryName(_output)!);
        KeyPreview = true;
        KeyDown += (_, eventArgs) => { if (eventArgs.KeyCode == Keys.F8) SaveAndClose(); };
        FormClosing += (_, _) => Save();
        _timer.Tick += Poll;
        _timer.Start();
    }

    private void Poll(object? sender, EventArgs eventArgs)
    {
        for (var slot = 0; slot < 4; slot++)
        {
            if (XInputGetState((uint)slot, out var state) != 0) continue;
            _activeSlot ??= slot;
            if (_activeSlot != slot) continue;
            _status.Text = $"Controle detectado — XInput {slot + 1}";
            if (!_previous.TryGetValue(slot, out var old) || Changed(old.Gamepad, state.Gamepad))
            {
                var eventRecord = new
                {
                    timestampUtc = DateTimeOffset.UtcNow,
                    slot,
                    buttons = ButtonNames(state.Gamepad.Buttons),
                    leftTrigger = state.Gamepad.LeftTrigger,
                    rightTrigger = state.Gamepad.RightTrigger,
                    leftStick = new[] { state.Gamepad.ThumbLX, state.Gamepad.ThumbLY },
                    rightStick = new[] { state.Gamepad.ThumbRX, state.Gamepad.ThumbRY }
                };
                _records.Add(eventRecord);
                _events.AppendText(JsonSerializer.Serialize(eventRecord) + Environment.NewLine);
            }
            _previous[slot] = state;
            return;
        }
        _status.Text = "Aguardando um controle compatível com XInput...";
    }

    private static bool Changed(XInputGamepad a, XInputGamepad b) =>
        a.Buttons != b.Buttons || Math.Abs(a.LeftTrigger - b.LeftTrigger) > 3 ||
        Math.Abs(a.RightTrigger - b.RightTrigger) > 3 ||
        Math.Abs(a.ThumbLX - b.ThumbLX) > 1500 || Math.Abs(a.ThumbLY - b.ThumbLY) > 1500 ||
        Math.Abs(a.ThumbRX - b.ThumbRX) > 1500 || Math.Abs(a.ThumbRY - b.ThumbRY) > 1500;

    private static string[] ButtonNames(ushort buttons)
    {
        var map = new (ushort Value, string Name)[] {
            (0x0001,"DPadUp"),(0x0002,"DPadDown"),(0x0004,"DPadLeft"),(0x0008,"DPadRight"),
            (0x0010,"Start"),(0x0020,"Back"),(0x0040,"L3"),(0x0080,"R3"),
            (0x0100,"LB"),(0x0200,"RB"),(0x1000,"A"),(0x2000,"B"),(0x4000,"X"),(0x8000,"Y") };
        return map.Where(item => (buttons & item.Value) != 0).Select(item => item.Name).ToArray();
    }

    private void Save()
    {
        File.WriteAllText(_output, JsonSerializer.Serialize(new { savedUtc = DateTimeOffset.UtcNow, activeSlot = _activeSlot, records = _records }, new JsonSerializerOptions { WriteIndented = true }));
    }

    private void SaveAndClose() { Save(); Close(); }

    [DllImport("xinput1_4.dll", EntryPoint = "XInputGetState")]
    private static extern uint XInputGetState(uint userIndex, out XInputState state);

    [StructLayout(LayoutKind.Sequential)]
    private struct XInputState { public uint PacketNumber; public XInputGamepad Gamepad; }
    [StructLayout(LayoutKind.Sequential)]
    private struct XInputGamepad
    {
        public ushort Buttons; public byte LeftTrigger; public byte RightTrigger;
        public short ThumbLX; public short ThumbLY; public short ThumbRX; public short ThumbRY;
    }
}
