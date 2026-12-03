# One-time setup on Windows 10/11:  powershell -ExecutionPolicy Bypass -File setup.ps1
# Creates .venv, installs the Python packages, checks ffmpeg, gets the caption font, makes the out folders and
# config.toml. Safe to run again.
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

Write-Host "1/5 Python venv"
$py = (Get-Command py -ErrorAction SilentlyContinue)
if (-not (Test-Path .venv)) {
    if ($py) { & py -3.12 -m venv .venv } else { & python -m venv .venv }
}
& .venv\Scripts\python.exe -m pip install --upgrade pip -q
& .venv\Scripts\python.exe -m pip install -r requirements.txt -q

Write-Host "2/5 ffmpeg"
if (-not (Get-Command ffmpeg -ErrorAction SilentlyContinue)) {
    Write-Warning "ffmpeg not found. Install it once:  winget install Gyan.FFmpeg   then open a new terminal."
}

Write-Host "3/5 caption font (TikTok Sans, SIL Open Font License)"
New-Item -ItemType Directory -Force fonts | Out-Null
if (-not (Test-Path fonts\TikTokSans.ttf)) {
    $u = "https://github.com/google/fonts/raw/main/ofl/tiktoksans/TikTokSans%5Bopsz,slnt,wdth,wght%5D.ttf"
    try { Invoke-WebRequest $u -OutFile fonts\TikTokSans.ttf -UseBasicParsing }
    catch { Write-Warning "font download failed: captions will use Arial Black instead" }
}
# colour emoji in titles come from Windows itself (Segoe UI Emoji); nothing to download

Write-Host "4/5 folders"
foreach ($d in "out", "out\moments", "out\shorts", "out\picked", "out\vod", "data", "assets\sfx", "assets\music", "assets\overlays") {
    New-Item -ItemType Directory -Force $d | Out-Null
}

Write-Host "5/5 config"
if (-not (Test-Path config.toml)) {
    Copy-Item config.example.toml config.toml
    Write-Host "   config.toml created: fill in your channel, slots and streamers before the first run."
}
& .venv\Scripts\python.exe -m pytest -q tests 2>$null | Select-Object -Last 1
Write-Host "Done. Open this folder in Claude Code (desktop app, Code tab) and say: start the daily run."
