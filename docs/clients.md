# Clients

## Phone and tablet: LibreTube

Install it from F-Droid or [GitHub releases](https://github.com/libre-tube/LibreTube/releases).

1. In **Settings → Instance**, add a custom instance with the API URL `https://<BACKEND_HOSTNAME>`.
2. Select it as the **authentication instance** and log in with your Piped account. Subscriptions and playlists are now stored on the server.
3. Keep getting videos directly from YouTube (the default since v31), so playback doesn't depend on voltaire's proxy.
4. Under **SponsorBlock**, choose which segments to skip (sponsor, self-promo, intro and so on).
5. Bookmark a video with **Add to playlist → Watch later**. Create the playlist once; it then appears on every device.
6. **Downloads** are local to each device and skip SponsorBlock segments.

> Menu names may differ slightly between versions. Update this file once it's tested.

## Laptop: browser

Open `https://<FRONTEND_HOSTNAME>` and log in. SponsorBlock is built in (see Preferences). Bookmark the page or install it as a web app.

## TV: SmartTube (for now)

Keep using SmartTube without an account. Its subscriptions aren't synced, so follow new channels on the TV by hand for now. See [tv.md](tv.md) for the plan.

## Importing subscriptions

Piped web: **Subscriptions → Import**. It accepts NewPipe, FreeTube and Google Takeout files.

- **From SmartTube:** check whether your version can export subscriptions (backup settings). If it can't, re-subscribe by hand in Piped. That's a one-time job.
- **Afterwards:** export from Piped (**Subscriptions → Export**) whenever you want an offline backup.
