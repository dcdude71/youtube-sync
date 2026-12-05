# youtube-sync

YouTube without a Google account, with no ads, SponsorBlock, and the same subscriptions and bookmarks on every device.

## Setup

A self-hosted **Piped** instance on **voltaire** holds the account (subscriptions and playlists). Each device's app connects to it.

| Device | App | Ads / sponsors | Synced through Piped |
|---|---|---|---|
| Phone, tablet | [LibreTube](https://github.com/libre-tube/LibreTube) | No ads; SponsorBlock, also on downloaded videos | Subscriptions, playlists |
| Laptop | Piped web page | No ads; SponsorBlock built in | Subscriptions, playlists |
| TV (Android box) | SmartTube (for now) | No ads; SponsorBlock | **Not synced yet**, see [docs/tv.md](docs/tv.md) |

- **Bookmarks** are a Piped playlist named `Watch later`.
- **Offline viewing:** use LibreTube downloads on the phone or tablet.
- **Play position** is saved on each device and not synced (nice to have, see [docs/tv.md](docs/tv.md)).

## Docs

- [docs/server.md](docs/server.md): deploying Piped on voltaire with Dockhand
- [docs/clients.md](docs/clients.md): setting up LibreTube, the browser and the TV, and importing subscriptions
- [docs/tv.md](docs/tv.md): the TV gap and the SmartTube fork idea
- [docs/decisions.md](docs/decisions.md): options considered and why this one won

## Status

- [ ] Piped deployed on voltaire
- [ ] Account created, subscriptions imported, registration disabled
- [ ] LibreTube tested: login, feed, downloads, SponsorBlock
- [ ] Laptop browser tested
- [ ] Decide on TV sync (SmartTube fork or not)
