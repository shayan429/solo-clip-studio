# Content Rewards: find, join, clip, submit, prove

## Find (once a day)
`python campaigns/cr_scan.py` lists active CPM campaigns in your niche that pay on YouTube, with budget left, rate,
minimum payout, how many clips are approved so far and whether the organiser is verified. `--detail <id>` prints one
campaign's rules text and payout table.

## Check before joining (all must pass)
1. Active, not paused, at least `campaigns.min_budget_left` left, and not burning so fast it could hit $0 before your
   clips reach the minimum views (compare with yesterday's scan).
2. Pays on YouTube (a row with a $/1K rate). Pools are skipped unless `allow_pools = true`.
3. Minimum payout reachable (lower is better: $3 = 3K views).
4. Your niche and your channel can serve it (e.g. a GTA 6 streamer you can record or whose replays exist).
5. Not gambling, crypto, trading, vape, adult or anything the owner bans. Prefer verified organisers.
6. No application or pre-approval you cannot meet.
7. `campaigns.auto_join = true` in config.toml, or the owner said yes to this campaign.

## Join
Open `https://contentrewards.com/c/campaigns/<id>` in the owner's Chrome, read the brief, click **Join Campaign**.
After joining, the reference materials unlock: read them all (Notion rules pages scroll lazily: scroll step by step
and collect the text). Save `campaigns/briefs/<campaign>.md` with:
- pay ($/1K, min, max), budget at join time, link
- footage rule (which streams / replays only)
- required overlay or logo (download it to `assets/overlays/`, check it has a transparent background)
- required caption line, hashtags, @mention, banned things (links, music, words)
- audience rule (e.g. 40 %+ US / UK / CA / AU), engagement rule, how long clips must stay public
- proof route (analytics form / Discord ticket) and what the recording must show

## Make the clip
Only from the campaign's own footage. Follow `docs/STYLE.md` and every brief rule (overlay all clip long:
`mk_live_short.py --logo assets/overlays/<file>.png:640:40`). Viewer check 8+/10.

## Submit (within 30 minutes of publishing; later is refused forever)
Campaign page -> **Submit clip** -> paste the Shorts link -> tick "I've read the requirements" -> Submit clip.
Then `python log/post_log.py submitted <post_id> --cr-id <submission id>`. If the session might be interrupted,
publish only when you can submit right after.

## Proof (after the clip passes the minimum views)
Most organisers check a phone screen recording of the video's own analytics (YouTube app: the video -> Analytics ->
Audience / Viewers -> Locations, every section, starting from the phone home screen). Tell the owner which clip and the
exact steps; the owner records and sends. Never edit or fake analytics.

## Never
Open Earnings / Payouts / Balance / Withdraw / bank pages, enter payment details, or join anything the checks reject.
