namespace NarradorIA.Monitor.Hybrid;

internal sealed class HybridFusionEngine
{
    private readonly TimeSpan _maximumAge;
    private readonly double _confirmationThreshold;

    public HybridFusionEngine(TimeSpan? maximumAge = null, double confirmationThreshold = 0.72)
    {
        _maximumAge = maximumAge ?? TimeSpan.FromSeconds(2);
        _confirmationThreshold = confirmationThreshold;
    }

    public MatchSnapshot Fuse(IEnumerable<Observation> observations, DateTimeOffset? now = null)
    {
        var timestamp = now ?? DateTimeOffset.UtcNow;
        var valid = observations
            .Where(item => item.Confidence is >= 0 and <= 1)
            .Where(item => timestamp - item.TimestampUtc <= _maximumAge)
            .ToArray();

        var facts = valid
            .GroupBy(item => item.Kind, StringComparer.OrdinalIgnoreCase)
            .SelectMany(kindGroup => kindGroup
                .GroupBy(item => item.Value, StringComparer.OrdinalIgnoreCase)
                .Select(valueGroup => BuildCandidate(kindGroup.Key, valueGroup, timestamp)))
            .GroupBy(item => item.Kind, StringComparer.OrdinalIgnoreCase)
            .Select(group => group.OrderByDescending(item => item.Confidence).First())
            .ToDictionary(item => item.Kind, StringComparer.OrdinalIgnoreCase);

        return new MatchSnapshot(timestamp, facts);
    }

    private FusedFact BuildCandidate(
        string kind,
        IEnumerable<Observation> observations,
        DateTimeOffset timestamp)
    {
        var items = observations.ToArray();
        var independent = items
            .GroupBy(item => item.Source)
            .Select(group => group.Max(item => item.Confidence))
            .ToArray();

        // Probability that at least one independent source is correct.
        var combined = 1d - independent.Aggregate(1d, (remaining, confidence) => remaining * (1d - confidence));
        var sources = items.Select(item => item.Source).Distinct().Order().ToArray();
        var confirmed = combined >= _confirmationThreshold &&
                        (sources.Length >= 2 || combined >= 0.95);

        return new FusedFact(kind, items[0].Value, combined, confirmed, sources, timestamp);
    }
}

