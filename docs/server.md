# Piped on voltaire

The files are in [`deploy/`](../deploy) and go to `/docker/piped` on voltaire. The compose file uses absolute paths under `/docker/piped`. They're Piped's official nginx setup ([TeamPiped/Piped-Docker](https://github.com/TeamPiped/Piped-Docker)) with these changes:

- Hostnames, port and database password come from `.env`.
- nginx fills the hostnames into the files in `nginx/templates/*.conf.template` when it starts.
- Container names start with `piped-` so they don't clash with other stacks.
- No watchtower; update the images from Dockhand instead.

## Containers

| Service | Purpose |
|---|---|
| `piped` (backend) | API, accounts, feeds; talks to YouTube |
| `piped-proxy` | Proxies video and image traffic so clients never contact Google directly |
| `piped-frontend` | Web UI used on the laptop |
| `bg-helper` | Generates PO tokens that YouTube now requires |
| `nginx` | Routes the three hostnames to the right containers |
| `postgres` | Accounts, subscriptions, playlists |

## Hostnames

Piped needs **three hostnames**: frontend, API and proxy. All three point at voltaire, and nginx tells them apart by name.

1. **Local DNS only:** add three records in the router, Pi-hole or AdGuard pointing at voltaire's IP (192.168.6.4). This is the simplest, but only works at home.
2. **Reverse proxy with TLS (recommended):** put the existing reverse proxy, or one on Tailscale, in front of `voltaire:${PIPED_PORT}` for the three names. Clients get HTTPS and it works away from home if the proxy is reachable over Tailscale.

Android apps block plain `http://` by default, so I expect LibreTube to need **HTTPS** (unverified). That makes option 2 the safer choice.

## First start

1. Copy the contents of this repo's `deploy/` folder to `/docker/piped` on voltaire, then add `/docker/piped/compose.yaml` as a stack in Dockhand.
2. In `/docker/piped`, copy `.env.example` to `.env`. Set the hostnames, `HTTP_MODE`, `PIPED_PORT` and a strong `POSTGRES_PASSWORD`.
3. Copy `config/config.properties.example` to `config/config.properties`. Fill in the three URLs and the same database password.
4. Start the stack, open `https://<FRONTEND_HOSTNAME>` and register your account.
5. Set `DISABLE_REGISTRATION: true` in `config.properties` and restart `piped-backend`.

## Notes

- `DISABLE_PUBSUB` and `FEED_REFRESH` are set because YouTube can't push new-video notifications to an instance that isn't public. Piped checks subscribed channels every 15 minutes instead. These settings were added to Piped in May 2026; if your image ignores them, the subscription feed only updates when a channel is opened.
- The database lives in `/docker/piped/data/db`. Add it to voltaire's backups: it holds your subscriptions and playlists.
- If YouTube blocks your home IP (playback fails with errors), check the Piped issue tracker first. LibreTube can still play videos because it gets them directly by default; only account sync depends on this server.

## Layout on voltaire

```
/docker/piped/
├── compose.yaml
├── .env                      # from .env.example, not in git
├── config/config.properties  # from config.properties.example, not in git
├── nginx/
│   ├── nginx.conf
│   ├── ytproxy.conf
│   └── templates/*.conf.template
└── data/db/                  # Postgres, created on first start: back this up
```
