# List the top live Twitch streams in one category (default: GTA 6), biggest first.
#   powershell -File find_live.ps1 [grand-theft-auto-vi] [15]
# Uses Twitch's public web GraphQL endpoint with the public web Client-ID (no account, no token).
param([string]$Slug = "grand-theft-auto-vi", [int]$Count = 15)
$q = '{"query":"query { game(slug: \"' + $Slug + '\") { name viewersCount streams(first: ' + $Count + ') { edges { node { title viewersCount broadcaster { login } } } } } }"}'
$tmp = Join-Path $env:TEMP "twitch_find_live.json"
[IO.File]::WriteAllText($tmp, $q)
$r = curl.exe -s -X POST "https://gql.twitch.tv/gql" -H "Client-ID: kimne78kx3ncx6brgo4mv6wki5h1ko" -H "Content-Type: application/json" --data "@$tmp" | ConvertFrom-Json
"$($r.data.game.name): $($r.data.game.viewersCount) viewers"
$r.data.game.streams.edges | ForEach-Object {
    "{0,7} | https://www.twitch.tv/{1} | {2}" -f $_.node.viewersCount, $_.node.broadcaster.login, $_.node.title
}
