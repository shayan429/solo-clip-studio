# Stop native live clipping for one stream (recorder, chat logger, moment finder and their streamlink/ffmpeg).
#   powershell -File clipper\stop_live.ps1 <name or channel>      ("all" stops every stream)
param([Parameter(Mandatory = $true)][string]$Name)
$pat = if ($Name -eq "all") { "record_live.py|twitch_chat.py|live_moments.py|streamlink|live_.*piece_" } else { [regex]::Escape($Name) }
Get-CimInstance Win32_Process | Where-Object {
    $_.Name -match '^(python|ffmpeg)' -and $_.CommandLine -match $pat -and $_.CommandLine -match 'live|streamlink|chat'
} | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue; "stopped $($_.ProcessId) $($_.Name)" }

