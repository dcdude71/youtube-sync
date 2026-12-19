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

Our frontend fork also syncs the watch history and a few display settings with the login, so every browser you log in from shows the same history.

## TV: SmartTube Piped

Our SmartTube fork, [dcdude71/smarttube-piped](https://github.com/dcdude71/smarttube-piped). It syncs subscriptions and playlists with Piped both ways.

1. Install the `arm64-v8a` APK from the repo's latest release. It installs next to the official SmartTube and then updates itself.
2. Don't sign in to a Google account in it.
3. **Settings → Piped sync → Log in to a Piped server**: the API URL `https://<BACKEND_HOSTNAME>`, username and password.

Details, and what to do when an upstream update breaks the fork: [tv.md](tv.md).

## Importing subscriptions

Piped web: **Subscriptions → Import**. It accepts NewPipe, FreeTube and Google Takeout files.

- **From SmartTube:** the official app and SmartTube Piped keep separate lists. SmartTube Piped's first sync merges its own list with Piped's, so channels followed there reach Piped without exporting anything.
- **Afterwards:** export from Piped (**Subscriptions → Export**) whenever you want an offline backup.
