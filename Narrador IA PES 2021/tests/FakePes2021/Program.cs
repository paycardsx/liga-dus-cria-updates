var duration = args.Length > 0 && int.TryParse(args[0], out var value) ? value : 1200;
await Task.Delay(duration);
