param(
    [Parameter(Mandatory = $true)]
    [string]$CaptureFolder
)

$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime

[Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime] | Out-Null
[Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics.Imaging, ContentType = WindowsRuntime] | Out-Null
[Windows.Graphics.Imaging.SoftwareBitmap, Windows.Graphics.Imaging, ContentType = WindowsRuntime] | Out-Null
[Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType = WindowsRuntime] | Out-Null

function Await-WinRt($Operation, [Type]$ResultType) {
    $method = [System.WindowsRuntimeSystemExtensions].GetMethods() |
        Where-Object {
            $_.Name -eq 'AsTask' -and $_.IsGenericMethod -and
            $_.GetParameters().Count -eq 1
        } | Select-Object -First 1
    $task = $method.MakeGenericMethod($ResultType).Invoke($null, @($Operation))
    $task.Wait()
    return $task.Result
}

function Read-ImageText([string]$Path, $Engine) {
    $file = Await-WinRt ([Windows.Storage.StorageFile]::GetFileFromPathAsync($Path)) ([Windows.Storage.StorageFile])
    $stream = Await-WinRt ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
    try {
        $decoder = Await-WinRt ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
        $bitmap = Await-WinRt ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
        try {
            $result = Await-WinRt ($Engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])
            return (($result.Text -replace "[\r\n]+", ' ') -replace '\s+', ' ').Trim()
        } finally { $bitmap.Dispose() }
    } finally { $stream.Dispose() }
}

$folder = (Resolve-Path -LiteralPath $CaptureFolder).Path
$engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
if (-not $engine) { throw 'O OCR do Windows nao esta disponivel.' }

$detections = [System.Collections.Generic.List[object]]::new()
$lastBySide = @{ left = ''; right = '' }
$images = Get-ChildItem -LiteralPath $folder -File -Filter '*.jpg' | Sort-Object Name

foreach ($image in $images) {
    if ($image.Name -notmatch '^(left|right)-(\d+)\.jpg$') { continue }
    $side = $Matches[1]
    $frame = [int]$Matches[2]
    $text = Read-ImageText $image.FullName $engine

    # O HUD normalmente contem numero + nome (Brasil) ou nome + numero (adversario).
    # Ignora textos de replay/comandos e guarda somente candidatos com letras e digitos.
    if ($text -notmatch '\p{L}' -or $text -notmatch '\d') { continue }
    if ($text -match '^(Pular|Replay|Subst)') { continue }

    $normalized = $text.ToUpperInvariant().Trim()
    if ($normalized -eq $lastBySide[$side]) { continue }
    $lastBySide[$side] = $normalized
    $detections.Add([pscustomobject]@{
        frame = $frame
        seconds = [math]::Round($frame / 5.0, 1)
        side = $side
        player = $text
        source = $image.Name
    })
}

$output = Join-Path $folder 'players-detected.json'
$detections | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath $output -Encoding UTF8
$detections | Format-Table frame, seconds, side, player -AutoSize
Write-Host "RESULTADO $output deteccoes=$($detections.Count)"
