# Restart ONLY the Twitch chat loggers and moment finders (after a code change) - the recorders keep running, so no
# stream time is lost. Reads every running record_live.py to know which streams are live.
#   powershell -File clipper\restart_scorers.ps1
param([string]$Base = (Join-Path $PSScriptRoot "..\out"))
$live = $PSScriptRoot
function Start-Low([string[]]$PyArgs, [string]$Log) {
    $venv = Join-Path $PSScriptRoot "..\.venv\Scripts\python.exe"
    $py = if (Test-Path $venv) { (Resolve-Path $venv).Path } else { (Get-Command python).Source }
    $cmd = "cmd /c `"set `"LIVE_BASE=$Base`"&& `"$py`" $($PyArgs -join ' ') > `"$Log`" 2> `"$Log.err`"`""
    $si = New-CimInstance -ClassName Win32_ProcessStartup -ClientOnly -Property @{ShowWindow = [uint16]0; PriorityClass = [uint32]16384}
    $r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{CommandLine = $cmd; CurrentDirectory = $live; ProcessStartupInformation = $si}
    if ($r.ReturnValue -ne 0) { Write-Warning "start failed ($($r.ReturnValue)): $cmd" }
}
$procs = Get-CimInstance Win32_Process -Filter "Name='python.exe'"
$procs | Where-Object { $_.CommandLine -match 'live_moments\.py|twitch_chat\.py' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
foreach ($p in ($procs | Where-Object { $_.CommandLine -match 'record_live\.py' })) {
    if ($p.CommandLine -notmatch 'record_live\.py"?\s+"?([^"\s]+)"?\s+"?([^"]+?)"?\s*$') { continue }
    $url, $out = $Matches[1], $Matches[2]
    $name = (Split-Path $out -Leaf) -replace '^live_', ''
    $chat = ""
    if ($url -match 'twitch\.tv/([A-Za-z0-9_]+)') {
        $chat = $Matches[1].ToLower()
        Start-Low @("-u", "`"$live\twitch_chat.py`"", $chat) (Join-Path $Base "chat_${chat}_reader.log")
    }
    $a2 = @("-u", "`"$live\live_moments.py`"", "`"$out`"")
    if ($chat) { $a2 += $chat }
    Start-Low $a2 (Join-Path $Base "live_${name}_moments.log")
    Write-Output "restarted scorer for $name ($url)"
}
