# Decisions

## 2026-12-05: Piped on moliere + LibreTube + browser

**Requirements:**
- no Google account
- no ads, with SponsorBlock
- subscriptions and bookmarks synced across TV, phone and tablet, and laptop
- offline downloads on phone and tablet
- the laptop can be a browser
- play-position sync is nice to have
- another TV app is fine if it's stable and blocks ads

**Considered:**

| Option | Verdict |
|---|---|
| Self-hosted **Invidious** + Clipious | Rejected. Clipious (the Invidious app for Android and TV) was archived in January 2026, and an unofficial fork's activity is unclear. Invidious stays the fallback for the laptop and the account if Piped fails. |
| Self-hosted **Piped** + LibreTube | **Chosen.** LibreTube is active (v32.x, 2026) with downloads, SponsorBlock and Piped-account sync. The Piped backend and front-end are still maintained (commits in May and December 2026). |
| **Grayjay** (FUTO), phone + desktop | Built-in device sync and no server. But no Android TV app, SponsorBlock support unconfirmed, and some sync reliability reports. |
| Local apps (Tubular or PipePipe, FreeTube, SmartTube) + manual export | Nothing to host, but nothing syncs and the lists drift apart. |

**Hosting:** moliere rather than racine (Synology): it's a Linux box that already runs Docker stacks (MinusPod) and is managed with Dockhand. Running at home also matters because YouTube blocks datacenter IPs, which is why almost no public instances still work.
