namespace NarradorIA.Monitor.Hybrid;

internal interface IObservationSource
{
    ObservationSource Source { get; }
    ValueTask<IReadOnlyList<Observation>> ReadAsync(CancellationToken cancellationToken);
}

