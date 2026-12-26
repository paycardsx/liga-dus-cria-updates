param(
    [Parameter(Mandatory = $true)][string]$InputPng,
    [Parameter(Mandatory = $true)][string]$OutputIco
)

Add-Type -AssemblyName System.Drawing
$source = [System.Drawing.Bitmap]::FromFile($InputPng)
$sizes = @(16, 24, 32, 48, 64, 128, 256)
$images = @()

foreach ($size in $sizes) {
    $bitmap = New-Object System.Drawing.Bitmap($size, $size, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
    $graphics = [System.Drawing.Graphics]::FromImage($bitmap)
    $graphics.Clear([System.Drawing.Color]::Transparent)
    $graphics.CompositingMode = [System.Drawing.Drawing2D.CompositingMode]::SourceCopy
    $graphics.CompositingQuality = [System.Drawing.Drawing2D.CompositingQuality]::HighQuality
    $graphics.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
    $graphics.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::HighQuality
    $graphics.PixelOffsetMode = [System.Drawing.Drawing2D.PixelOffsetMode]::HighQuality
    $graphics.DrawImage($source, 0, 0, $size, $size)
    $stream = New-Object System.IO.MemoryStream
    $dib = New-Object System.IO.BinaryWriter($stream)
    $pixelBytes = $size * $size * 4
    $maskRowBytes = [int]([Math]::Ceiling($size / 32.0) * 4)
    $maskBytes = $maskRowBytes * $size
    $dib.Write([uint32]40)
    $dib.Write([int32]$size)
    $dib.Write([int32]($size * 2))
    $dib.Write([uint16]1)
    $dib.Write([uint16]32)
    $dib.Write([uint32]0)
    $dib.Write([uint32]$pixelBytes)
    $dib.Write([int32]0)
    $dib.Write([int32]0)
    $dib.Write([uint32]0)
    $dib.Write([uint32]0)
    for ($y = $size - 1; $y -ge 0; $y--) {
        for ($x = 0; $x -lt $size; $x++) {
            $pixel = $bitmap.GetPixel($x, $y)
            $dib.Write([byte]$pixel.B)
            $dib.Write([byte]$pixel.G)
            $dib.Write([byte]$pixel.R)
            $dib.Write([byte]$pixel.A)
        }
    }
    $dib.Write((New-Object byte[] $maskBytes))
    $dib.Flush()
    $images += ,$stream.ToArray()
    $dib.Dispose()
    $stream.Dispose()
    $graphics.Dispose()
    $bitmap.Dispose()
}
$source.Dispose()

$file = [System.IO.File]::Open($OutputIco, [System.IO.FileMode]::Create)
$writer = New-Object System.IO.BinaryWriter($file)
$writer.Write([uint16]0)
$writer.Write([uint16]1)
$writer.Write([uint16]$images.Count)
$offset = 6 + (16 * $images.Count)
for ($index = 0; $index -lt $images.Count; $index++) {
    $size = $sizes[$index]
    $writer.Write([byte]($(if ($size -eq 256) { 0 } else { $size })))
    $writer.Write([byte]($(if ($size -eq 256) { 0 } else { $size })))
    $writer.Write([byte]0)
    $writer.Write([byte]0)
    $writer.Write([uint16]1)
    $writer.Write([uint16]32)
    $writer.Write([uint32]$images[$index].Length)
    $writer.Write([uint32]$offset)
    $offset += $images[$index].Length
}
foreach ($image in $images) {
    $writer.Write($image)
}
$writer.Dispose()
$file.Dispose()
