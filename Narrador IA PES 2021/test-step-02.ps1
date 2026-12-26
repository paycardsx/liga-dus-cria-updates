$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$monitorProject = Join-Path $root 'src\NarradorIA.Monitor\NarradorIA.Monitor.csproj'
$fakeProject = Join-Path $root 'tests\FakePes2021\FakePes2021.csproj'
$artifacts = Join-Path $root 'artifacts\step-02-test'
$events = Join-Path $artifacts 'events.jsonl'

New-Item -ItemType Directory -Force -Path $artifacts | Out-Null
Remove-Item -LiteralPath $events -Force -ErrorAction SilentlyContinue

dotnet build $monitorProject --configuration Release --nologo
if ($LASTEXITCODE -ne 0) { throw 'Falha ao compilar o monitor.' }
dotnet build $fakeProject --configuration Release --nologo
if ($LASTEXITCODE -ne 0) { throw 'Falha ao compilar o processo de teste.' }

$monitorExe = Join-Path $root 'src\NarradorIA.Monitor\bin\Release\net9.0\NarradorIA.Monitor.exe'
$fakeExe = Join-Path $root 'tests\FakePes2021\bin\Release\net9.0\PES2021.exe'
$monitorArguments = "--poll-ms 50 --event-log `"$events`" --exit-after-close"
$monitor = Start-Process $monitorExe -ArgumentList $monitorArguments -WindowStyle Hidden -PassThru

Start-Sleep -Milliseconds 300
$fake = Start-Process $fakeExe -ArgumentList '800' -WindowStyle Hidden -PassThru
$fake.WaitForExit()
if (-not $monitor.WaitForExit(10000)) {
    $monitor.Kill()
    throw 'O monitor não detectou o encerramento no tempo esperado.'
}

$records = Get-Content -LiteralPath $events | ForEach-Object { $_ | ConvertFrom-Json }
$eventNames = @($records | ForEach-Object { $_.event })
foreach ($required in @('monitor_started', 'game_opened', 'game_closed')) {
    if ($required -notin $eventNames) {
        throw "Evento obrigatório ausente: $required"
    }
}

Write-Output 'PASSO 2 APROVADO'
$records | Select-Object event, process_name, process_id, message | Format-Table -AutoSize
