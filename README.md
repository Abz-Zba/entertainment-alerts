# Entertainment Alerts

A free RSS-to-Telegram notifier for Malayalam, Tamil, Telugu, Kannada, Hindi,
Hollywood, and anime. Uses standard GitHub-hosted Linux runners on a public
repository. No hosting, AI service, Apprise, pip packages, or paid API required.

## Setup

1. Open Telegram and message the verified @BotFather. Send /newbot and follow the prompts.
   Copy the bot token privately; never post it in a commit, issue, or chat.
2. Open your new bot and press Start. Send a private message like "hello".
3. Get your numeric chat ID. On Windows, open PowerShell and paste:

   ```powershell
   $secret = Read-Host "Paste bot token" -AsSecureString
   $token = [System.Net.NetworkCredential]::new("", $secret).Password
   $r = Invoke-RestMethod -Uri ("https://api.telegram.org/bot" + $token + "/getUpdates")
   $r.result | ForEach-Object { if ($_.message.chat.type -eq "private") { $_.message.chat.id } }
   Remove-Variable token,secret,r
   ```

   Use the ID from your own private conversation. If no number appears, send another message
   and rerun. Use a dedicated new bot without a webhook.
4. In GitHub, go to this repository > Settings > Secrets and variables > Actions.
   Select New repository secret and add both:
   - TELEGRAM_BOT_TOKEN: the token from BotFather
   - TELEGRAM_CHAT_ID: your numeric ID
5. Go to Actions > Entertainment alerts > Run workflow. Choose test; run it.
   A Telegram connection confirmation should arrive. Run it again in monitor mode
   to baseline feeds; old items will not be sent. Scheduled runs follow automatically.

## Operation

Runs at minutes 7, 22, 37, 52 of each hour UTC (approximately every 15 minutes).
GitHub may delay or skip scheduled runs. The workflow sends only to the configured
chat. It stores feed/item hashes and normalized public headlines in state.json
via automated commits. No Telegram credentials or chat IDs are written to state.
It skips broken sources, bounds network time, and sends at most 15 alerts per run.
It suppresses obvious gossip, reviews, rumours and repeat URLs/titles, with
conservative fuzzy matching. A newly working or newly added feed is silently
baselined. Delivery is best-effort: a failed state commit after a send can repeat it.

The feeds are listed in feeds.json, with initial direct checks in feed-verification.json.
The dry run was able to parse 25 of 31 feeds; YouTube endpoints may intermittently
return HTTP errors. The monitor retries them on later runs. Headline matching is
English-oriented and imperfect, and a headline is not independent proof of a release.
Release-date announcements are distinguished from headlines reporting availability.
Actual episode coverage depends on what feeds publish; this is not a complete
airing-calendar database. No copyrighted files or streams are downloaded.

## Maintenance
- Add, remove or edit feeds in feeds.json (name, category, URL).
- Disable the workflow from its Actions page to stop monitoring.
- Rotate the BotFather token if exposed, and update the corresponding GitHub secret.
- GitHub can disable scheduled workflows after 60 days without repository activity;
  re-enable via Actions if needed. Public standard runner usage is free under GitHub's
  applicable policies. Don't switch to paid larger runners.
- Local syntax and rule tests: `python -m unittest -v`.
- Local feed check (no credentials or messages): `python monitor.py --dry-run`.
