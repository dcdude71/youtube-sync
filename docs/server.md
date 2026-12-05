# Piped on voltaire

The files are in [`deploy/`](../deploy) and go to `/docker/piped` on voltaire. The compose file uses absolute paths under `/docker/piped`. They're Piped's official nginx setup ([TeamPiped/Piped-Docker](https://github.com/TeamPiped/Piped-Docker)) with these changes:

- Hostnames, port and database password come from `.env`.
- nginx fills the hostnames into the files in `nginx/templates/*.conf.template` when it starts.
- nginx looks up the containers' addresses again every 10 seconds (`resolver` in `nginx.conf`, `resolve` in the templates), so restarting or recreating the backend or frontend doesn't leave nginx answering 502. Needs nginx 1.27.3 or newer, which `nginx:mainline-alpine` has.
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

Piped needs **three hostnames**: frontend, API and proxy. All three go to the same nginx container (`voltaire:8180`), and nginx tells them apart by the `Host` header.

### Cloudflare Tunnel (chosen)

In Zero Trust, go to **Networks → Tunnels → your tunnel → Public hostnames** and add:

| Public hostname | Service | Used by |
|---|---|---|
| `piped.<domain>` | `http://192.168.6.4:8180` | Laptop browser (web UI) |
| `pipedapi.<domain>` | `http://192.168.6.4:8180` | LibreTube and the web UI (login, subscriptions, playlists) |
| `pipedproxy.<domain>` | `http://192.168.6.4:8180` | Video and thumbnails in the web UI |

If `cloudflared` runs on voltaire itself, `http://localhost:8180` works too. Keep the `Host` header as it is: don't set an "HTTP Host Header" override, because nginx needs the original name.

Then set these values:
- In `.env`: the three hostnames and `HTTP_MODE=https` (Cloudflare handles TLS; nginx stays on plain HTTP inside the LAN).
- In `config.properties`: `https://` URLs for `PROXY_PART`, `API_URL` and `FRONTEND_URL`.

Security, now that the instance is reachable from the internet:
- **Turn off sign-ups** (`DISABLE_REGISTRATION: true`) as soon as your account exists.
- **Don't put Cloudflare Access on `pipedapi` or `pipedproxy`.** LibreTube and the web UI call them directly and can't complete an Access login. Access on `piped.<domain>` alone is fine if you want it.

**Video through Cloudflare:** watching in the browser streams every video through `pipedproxy` and therefore through Cloudflare. Cloudflare's free-plan terms restrict serving large amounts of video. One person watching should go unnoticed. LibreTube fetches video directly from YouTube by default and doesn't use the proxy, so only laptop viewing goes through Cloudflare.

## First start

1. On the laptop, run `backend/build.sh` (see "Backend build" below). Then copy the contents of this repo's `deploy/` folder to `/docker/piped` on voltaire, run `docker build -t piped-backend:local /docker/piped/backend`, and add `/docker/piped/compose.yaml` as a stack in Dockhand.
2. In `/docker/piped`, copy `.env.example` to `.env`. Set the hostnames, `HTTP_MODE`, `PIPED_PORT` and a strong `POSTGRES_PASSWORD`.
3. Copy `config/config.properties.example` to `config/config.properties`. Fill in the three URLs and the same database password.
4. Start the stack, open `https://<FRONTEND_HOSTNAME>` and register your account.
5. Set `DISABLE_REGISTRATION: true` in `config.properties` and restart `piped-backend`.

## Backend build

The official `1337kavin/piped` image was last built on 2026-05-29. Its NewPipeExtractor no longer gets streams from YouTube: `/streams` returns a single 360p stream, or fails with "Could not get any stream", and the web player stays black. LibreTube is not affected because it ships its own extractor.

So the stack builds the backend image itself:

- `backend/build.sh` (run on the laptop, needs JDK 21) takes upstream NewPipeExtractor at `NPE_TAG`, applies Piped's extractor patches from `backend/patches/extractor/`, builds Piped-Backend at `BACKEND_COMMIT` with `backend/patches/backend/` (the API changes since May), and writes `deploy/backend/piped.jar` and `VERSION`. Both are git-ignored.
- `deploy/backend/Dockerfile` wraps that jar in the same runtime as the official image. You build it on voltaire as `piped-backend:local`; `compose.yaml` only refers to that image (`pull_policy: never`), so Dockhand never pulls the outdated official one.
- Dockhand keeps its own copy of the stack file. When `compose.yaml` changes, paste it into the stack's editor in Dockhand too, or Dockhand redeploys the old version.

To update, for example when playback breaks again after a new extractor release:

```bash
# laptop: bump NPE_TAG in backend/build.sh, then
backend/build.sh
rsync -av deploy/ 192.168.6.4:/docker/piped/
# voltaire
docker build -t piped-backend:local /docker/piped/backend
# then redeploy the stack in Dockhand (or: cd /docker/piped && docker compose up -d)
docker exec piped-nginx sh -c 'rm -rf /tmp/pipedapi_cache/*' && docker restart piped-nginx
```

Clearing the cache matters: nginx caches API answers (up to 60 minutes after last use) and a restart doesn't clear them, so videos opened before the update keep the old backend's answer. Run `docker compose` with the hostnames in `/docker/piped/.env`, or redeploy from Dockhand: Dockhand supplies its own variables, and the shell doesn't see them.

Check it with `curl -s https://<BACKEND_HOSTNAME>/streams/dQw4w9WgXcQ | grep -o '"url":"https://pipedproxy' | wc -l`: a working build returns 20 or more, the broken one returns 1.

## Notes

- `DISABLE_PUBSUB` and `FEED_REFRESH` are set because YouTube can't push new-video notifications to an instance that isn't public. Piped checks subscribed channels every 15 minutes instead. These settings were added to Piped in May 2026; if your image ignores them, the subscription feed only updates when a channel is opened.
- The database lives in `/docker/piped/data/db`. Add it to voltaire's backups: it holds your subscriptions and playlists.
- If playback fails again, first rebuild with the newest extractor (see "Backend build"); if that doesn't help, YouTube may be blocking your home IP: check the Piped and NewPipeExtractor issue trackers. LibreTube can still play videos because it gets them directly by default; only account sync depends on this server.

## Layout on voltaire

```
/docker/piped/
├── compose.yaml
├── backend/                  # Dockerfile + piped.jar from backend/build.sh
├── .env                      # from .env.example, not in git
├── config/config.properties  # from config.properties.example, not in git
├── nginx/
│   ├── nginx.conf
│   ├── ytproxy.conf
│   └── templates/*.conf.template
└── data/db/                  # Postgres, created on first start: back this up
```
