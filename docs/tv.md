# TV

The TV (NVIDIA Shield, Android 11) runs **SmartTube Piped**, our fork of SmartTube that syncs with the Piped account. It's a separate app (`io.github.dcdude71.smarttube.piped`) and installs next to the official SmartTube.

- Repo: [dcdude71/smarttube-piped](https://github.com/dcdude71/smarttube-piped), branch `piped` (public, MIT like upstream)
- Releases: built and signed by GitHub Actions; the app updates itself from them

## What syncs

| | TV ↔ Piped |
|---|---|
| Subscriptions | Two-way |
| Playlists (incl. `Watch later`) | Two-way |
| Watch history, play position | No: SmartTube keeps its own |

- The first sync merges both sides and removes nothing. After that it's a three-way merge with the list from the last sync, so it knows which side added or removed something.
- Changes made on the TV reach Piped within about a minute.
- Changes made elsewhere reach the TV at app start, every 30 minutes, or with **Settings → Piped sync → Sync now**.
- Don't sign in to a Google account in the app: the sync uses SmartTube's local subscriptions, which it only uses without one.
- The app logs in to the Piped **API** hostname with Piped's own token, so that hostname must stay outside Cloudflare Access (only the frontend is behind it).

## Setup on the TV

1. Install the `arm64-v8a` APK from the repo's latest release (or let the in-app updater do it).
2. **Settings → Piped sync → Log in to a Piped server**: the API URL, username and password.

## How the fork follows upstream

- `.github/workflows/piped-release.yml` runs daily (and on push). When upstream SmartTube has a new release, beta (`32.99`) or stable (`32.99s`), it rebases `piped` onto it, builds the signed APKs and publishes:
  - a release tagged `<version>-piped`
  - the moving `latest` release with `smarttube_piped.json`, which the in-app updater reads
- Version code: upstream's × 10 + the fork revision (32.99-piped = 24890).
- The fork changes three things in upstream files: the settings entry, a one-line start-up hook in `SplashPresenter`, and the `stpiped` build variant. Everything else is in `common/.../common/piped/`.

### When the automatic rebase fails

The run fails with "The fork's patches don't apply to <tag>". Usually upstream changed the code next to one of the three hooks (32.99s renamed `runBackgroundTasks()` to `runAppInitTasks()`, for example). By hand:

```bash
cd ~/Work/smarttube-piped
git fetch upstream --tags --force
git rebase --onto <new tag> <old tag> piped   # resolve, keeping upstream's CRLF line endings
git submodule update --init --recursive       # the new tag may need newer submodules
./gradlew :smarttubetv:assembleStpipedRelease # JDK 17
git push --force-with-lease origin piped      # CI then builds and publishes the release
```

Commit as `dcdude71 <dcdude71@users.noreply.github.com>` (set in the clone's git config).

## Testing on the Shield

- adb over the network: `adb connect 192.168.3.60:5555`. A new computer must be accepted on the TV first ("Allow USB debugging?").
- Test with a **release** build (`assembleStpipedRelease`, signed with the key in `~/Work/smarttube-piped-signing/`, linked as `keystore.properties` in the clone). Debug builds add a network logger and profiler that run out of memory during playback.
- The signing key is also in the repo's GitHub secrets. Keep a backup: without it, updates can't be installed over the current app.

## History

The TV was the gap in the original plan: SmartTube without a Google account keeps subscriptions only on the box, and the one TV client for Piped/Invidious accounts (Clipious) was archived in January 2026. LibreTube is a phone app and awkward with a remote, so we forked SmartTube (December 2026): subscriptions first, playlists from 32.80-piped.1, and following upstream beta releases from 32.97-piped.
