# youtube-sync

YouTube without a Google account, with no ads, SponsorBlock, and the same subscriptions and bookmarks on every device.

## Setup

A self-hosted **Piped** instance on **voltaire** holds the account (subscriptions and playlists). Each device's app connects to it.

| Device | App | Ads / sponsors | Synced through Piped |
|---|---|---|---|
| Phone, tablet | [LibreTube](https://github.com/libre-tube/LibreTube) | No ads; SponsorBlock, also on downloaded videos | Subscriptions, playlists |
| Laptop | Piped web page (our fork, [dcdude71/piped-frontend](https://github.com/dcdude71/piped-frontend)) | No ads; SponsorBlock built in | Subscriptions, playlists, watch history, some settings |
| TV (Shield) | SmartTube Piped (our fork, [dcdude71/smarttube-piped](https://github.com/dcdude71/smarttube-piped)) | No ads; SponsorBlock | Subscriptions, playlists (two-way); watch history (TV → Piped) |

- **Bookmarks** are a Piped playlist named `Watch later`.
- **Offline viewing:** use LibreTube downloads on the phone or tablet.
- **Watch history** syncs between browsers through the backend's `/history` endpoints (patch `backend/patches/0003`). The TV adds what it plays to it (one way, from SmartTube Piped 32.99-piped.1). LibreTube keeps its own history.
- **Play position** is saved on each device and not synced.

## Docs

- [docs/server.md](docs/server.md): deploying Piped on voltaire with Dockhand
- [docs/clients.md](docs/clients.md): setting up LibreTube, the browser and the TV, and importing subscriptions
- [docs/tv.md](docs/tv.md): the SmartTube Piped fork on the TV: what syncs, setup, how it follows upstream
- [docs/decisions.md](docs/decisions.md): options considered and why this one won

## Status

- [x] Piped deployed on voltaire (own backend and frontend images, built by GitHub Actions)
- [x] Account created, subscriptions imported, registration disabled
- [x] LibreTube tested: login, feed, downloads, SponsorBlock
- [x] Laptop browser tested (HLS by default, so long videos play to the end)
- [x] TV sync: SmartTube Piped fork, released by its own workflow on each new upstream SmartTube release
- [ ] Backups of the Piped database (`/docker/piped/data/db`)
