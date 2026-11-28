# Kirim project ke board lalu restart app. Jalankan di laptop:  .\deploy.ps1
# Tidak mengirim: database (*.db), __pycache__, .env (rahasia; kirim manual sekali saja).
param(
    [string]$Target = "arduino@devsquad-unoq.local",
    [string]$Dir    = "/home/arduino/ArduinoApps/devsquad",
    [switch]$NoRestart
)
$ErrorActionPreference = "Stop"
$root  = $PSScriptRoot
$stage = Join-Path $env:TEMP "kpdk-deploy"
if (Test-Path $stage) { Remove-Item $stage -Recurse -Force }
New-Item -ItemType Directory $stage | Out-Null

robocopy "$root\python" "$stage\python" /E /XF *.db /XD __pycache__ | Out-Null
robocopy "$root\sketch" "$stage\sketch" /E | Out-Null
Copy-Item "$root\app.yaml" $stage

ssh $Target "mkdir -p $Dir"
scp -r "$stage\python" "$stage\sketch" "$stage\app.yaml" "${Target}:$Dir/"
if ($LASTEXITCODE -ne 0) { throw "scp gagal" }

if (-not $NoRestart) {
    # Perintah penuh (alias ~/.bashrc tidak terbaca oleh ssh non-interaktif)
    ssh $Target "arduino-app-cli app stop user:devsquad; arduino-app-cli app start user:devsquad"
}
Write-Host "Selesai." -ForegroundColor Green
