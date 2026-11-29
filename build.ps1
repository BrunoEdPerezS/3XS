param(
    [switch]$SkipInstaller,
    [switch]$NoClean
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root

Write-Host "== PyInstaller ==" -ForegroundColor Cyan
$args = @("-m", "PyInstaller", "--noconfirm")
if (-not $NoClean) { $args += "--clean" }
$args += "stemsep.spec"
& python @args
if ($LASTEXITCODE -ne 0) { throw "PyInstaller fallo" }

$dist = Join-Path $root "dist\stemSEP"
if (-not (Test-Path $dist)) { throw "No se genero dist\stemSEP" }

Write-Host "== ZIP ==" -ForegroundColor Cyan
$zip = Join-Path $root "dist\stemSEP.zip"
if (Test-Path $zip) { Remove-Item $zip -Force }
Compress-Archive -Path (Join-Path $dist "*") -DestinationPath $zip -CompressionLevel Optimal

if (-not $SkipInstaller) {
    $iscc = Get-Command iscc.exe -ErrorAction SilentlyContinue
    if ($iscc) {
        Write-Host "== Inno Setup ==" -ForegroundColor Cyan
        & $iscc.Source (Join-Path $root "installer.iss")
        if ($LASTEXITCODE -ne 0) { throw "Inno Setup fallo" }
    } else {
        Write-Warning "iscc.exe no encontrado. Instala Inno Setup 6 para generar el instalador."
    }
}

Write-Host "Build listo: $dist" -ForegroundColor Green
