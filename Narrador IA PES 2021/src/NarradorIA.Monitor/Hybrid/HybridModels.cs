using System.Text.Json.Serialization;

namespace NarradorIA.Monitor.Hybrid;

internal enum ObservationSource
{
    Sider,
    Memory,
    Vision,
    Hud,
    Audio,
    Controller
}

internal sealed record Observation(
    [property: JsonPropertyName("source")] ObservationSource Source,
    [property: JsonPropertyName("kind")] string Kind,
    [property: JsonPropertyName("value")] string Value,
    [property: JsonPropertyName("confidence")] double Confidence,
    [property: JsonPropertyName("timestamp_utc")] DateTimeOffset TimestampUtc,
    [property: JsonPropertyName("metadata")] IReadOnlyDictionary<string, string>? Metadata = null);

internal sealed record FusedFact(
    [property: JsonPropertyName("kind")] string Kind,
    [property: JsonPropertyName("value")] string Value,
    [property: JsonPropertyName("confidence")] double Confidence,
    [property: JsonPropertyName("confirmed")] bool Confirmed,
    [property: JsonPropertyName("sources")] IReadOnlyList<ObservationSource> Sources,
    [property: JsonPropertyName("timestamp_utc")] DateTimeOffset TimestampUtc);

internal sealed record MatchSnapshot(
    DateTimeOffset TimestampUtc,
    IReadOnlyDictionary<string, FusedFact> Facts);
