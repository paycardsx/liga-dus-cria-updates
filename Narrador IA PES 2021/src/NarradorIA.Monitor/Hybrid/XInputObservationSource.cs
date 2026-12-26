using System.Runtime.InteropServices;

namespace NarradorIA.Monitor.Hybrid;

internal sealed class XInputObservationSource : IObservationSource
{
    private readonly uint _slot;
    private uint? _lastPacket;

    public XInputObservationSource(uint slot = 0) => _slot = slot;

    public ObservationSource Source => ObservationSource.Controller;

    public ValueTask<IReadOnlyList<Observation>> ReadAsync(CancellationToken cancellationToken)
    {
        cancellationToken.ThrowIfCancellationRequested();
        if (XInputGetState(_slot, out var state) != 0 || _lastPacket == state.PacketNumber)
            return ValueTask.FromResult<IReadOnlyList<Observation>>([]);
        _lastPacket = state.PacketNumber;
        var gamepad = state.Gamepad;
        var buttons = Names(gamepad.Buttons);
        IReadOnlyDictionary<string, string> metadata = new Dictionary<string, string>
        {
            ["buttons"] = string.Join(',', buttons),
            ["leftTrigger"] = gamepad.LeftTrigger.ToString(),
            ["rightTrigger"] = gamepad.RightTrigger.ToString(),
            ["leftStickX"] = gamepad.ThumbLX.ToString(),
            ["leftStickY"] = gamepad.ThumbLY.ToString(),
            ["rightStickX"] = gamepad.ThumbRX.ToString(),
            ["rightStickY"] = gamepad.ThumbRY.ToString()
        };
        var value = buttons.Length == 0 ? "analog" : string.Join('+', buttons);
        IReadOnlyList<Observation> result =
        [new Observation(Source, "controller_input", value, 1.0, DateTimeOffset.UtcNow, metadata)];
        return ValueTask.FromResult(result);
    }

    private static string[] Names(ushort value)
    {
        (ushort Mask, string Name)[] map =
        [
            (0x0001,"DPadUp"),(0x0002,"DPadDown"),(0x0004,"DPadLeft"),(0x0008,"DPadRight"),
            (0x0010,"Start"),(0x0020,"Back"),(0x0040,"L3"),(0x0080,"R3"),
            (0x0100,"LB"),(0x0200,"RB"),(0x1000,"A"),(0x2000,"B"),(0x4000,"X"),(0x8000,"Y")
        ];
        return map.Where(item => (value & item.Mask) != 0).Select(item => item.Name).ToArray();
    }

    [DllImport("xinput1_4.dll", EntryPoint = "XInputGetState")]
    private static extern uint XInputGetState(uint userIndex, out XInputState state);

    [StructLayout(LayoutKind.Sequential)]
    private struct XInputState { public uint PacketNumber; public XInputGamepad Gamepad; }

    [StructLayout(LayoutKind.Sequential)]
    private struct XInputGamepad
    {
        public ushort Buttons;
        public byte LeftTrigger;
        public byte RightTrigger;
        public short ThumbLX;
        public short ThumbLY;
        public short ThumbRX;
        public short ThumbRY;
    }
}
