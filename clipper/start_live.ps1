# Live clipping WITHOUT Docker (no VmmemWSL): recorder + Twitch chat logger + light moment finder run as normal
# Windows processes at BelowNormal priority, so Chrome and the PC stay smooth.
# Needs: setup.ps1 done once (Python venv with faster-whisper, numpy, Pillow, yt-dlp) and ffmpeg on PATH.
#   powershell -File clipper\start_live.ps1 https://www.twitch.tv/<channel>
#   powershell -File clipper\start_live.ps1 https://www.youtube.com/watch?v=<id> -Name speed
# Moments: out\moments\<name>\moments.jsonl     Stop: clipper\stop_live.ps1 <name>
param([Parameter(Mandatory = $true)][string]$Url, [string]$Name = "", [string]$Base = (Join-Path $PSScriptRoot "..\out"))
if (-not $Name) { $Name = ($Url.TrimEnd('/') -split '[/=]')[-1] -replace '[^A-Za-z0-9_-]', '' }
$live = $PSScriptRoot
$env:LIVE_BASE = $Base
$out = Join-Path $Base "live_$Name"
New-Item -ItemType Directory -Force $out | Out-Null

function Start-Low([string[]]$PyArgs, [string]$Log) {
    # Started through WMI so the process is NOT a child of this shell: closing the shell (or the app recycling it)
    # no longer kills the clipper (19 Nov, three streams died at 06:55). Hidden window, BelowNormal priority.
    $venv = Join-Path $PSScriptRoot "..\.venv\Scripts\python.exe"
    $py = if (Test-Path $venv) { (Resolve-Path $venv).Path } else { (Get-Command python).Source }
    # WMI processes do not inherit this shell's variables: LIVE_BASE is set inside the cmd line
    $cmd = "cmd /c `"set `"LIVE_BASE=$Base`"&& `"$py`" $($PyArgs -join ' ') > `"$Log`" 2> `"$Log.err`"`""
    $si = New-CimInstance -ClassName Win32_ProcessStartup -ClientOnly -Property @{ShowWindow = [uint16]0; PriorityClass = [uint32]16384}
    $r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{CommandLine = $cmd; CurrentDirectory = $PSScriptRoot; ProcessStartupInformation = $si}
    if ($r.ReturnValue -ne 0) { Write-Warning "start failed ($($r.ReturnValue)): $cmd" }
}
Start-Low @("-u", "`"$live\record_live.py`"", "`"$Url`"", "`"$out`"") (Join-Path $Base "live_${Name}_record.log")
$chat = ""
if ($Url -match 'twitch\.tv/([A-Za-z0-9_]+)') {
    $chat = $Matches[1].ToLower()
    Start-Low @("-u", "`"$live\twitch_chat.py`"", $chat) (Join-Path $Base "chat_${chat}_reader.log")
}
$args2 = @("-u", "`"$live\live_moments.py`"", "`"$out`"")
if ($chat) { $args2 += $chat }
Start-Low $args2 (Join-Path $Base "live_${Name}_moments.log")
Write-Output "live clipping started (native) for $Url -> $Base\moments\$Name"

