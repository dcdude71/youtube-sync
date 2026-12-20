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
| `postgres` | Accounts, subscriptions, playlists, watch history |
| `themes` | Learns viewing themes from watch history every night and suggests videos for each ([themes/](../themes/README.md)) |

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

1. Copy the contents of this repo's `deploy/` folder to `/docker/piped` on voltaire (the `backend/` folder isn't needed there any more) and add `/docker/piped/compose.yaml` as a stack in Dockhand.
2. In `/docker/piped`, copy `.env.example` to `.env`. Set the hostnames, `HTTP_MODE`, `PIPED_PORT` and a strong `POSTGRES_PASSWORD`.
3. Copy `config/config.properties.example` to `config/config.properties`. Fill in the three URLs and the same database password.
4. Start the stack, open `https://<FRONTEND_HOSTNAME>` and register your account.
5. Set `DISABLE_REGISTRATION: true` in `config.properties` and restart `piped-backend`.

## Backend build

The official `1337kavin/piped` image was last built on 2026-05-29. Its NewPipeExtractor no longer gets streams from YouTube: `/streams` returns a single 360p stream, or fails with "Could not get any stream", and the web player stays black. LibreTube is not affected because it ships its own extractor.

So the stack uses its own backend image, `ghcr.io/dcdude71/piped-backend`, built by GitHub Actions (`.github/workflows/backend-image.yml`):

- `backend/build.sh` takes upstream NewPipeExtractor at `NPE_TAG`, applies Piped's extractor patches from `backend/patches/extractor/`, builds Piped-Backend at `BACKEND_COMMIT` with `backend/patches/backend/` (the API changes since May), and writes `deploy/backend/piped.jar` and `VERSION`. `deploy/backend/Dockerfile` wraps that jar in the same runtime as the official image.
- The workflow runs it on every push that touches `backend/` or `deploy/backend/`, daily when a new extractor release or Piped-Backend commit appears (and then commits the bump to `build.sh`), and every Monday anyway for base-image fixes. Images are tagged `latest` and `<backend commit>-npe-<extractor tag>`.
- If a patch stops applying, the run fails and GitHub emails you. Fix the patch on the laptop: `backend/build.sh` still runs locally (JDK 21), with `NPE_TAG=… BACKEND_COMMIT=…` in the environment to try other versions.
- The frontend is our own too: `ghcr.io/dcdude71/piped-frontend`, from the fork at github.com/dcdude71/piped-frontend (branch `custom`), rebuilt on every push and merged with upstream weekly.
- Dockhand keeps its own copy of the stack file. When `compose.yaml` changes, paste it into the stack's editor in Dockhand too, or Dockhand redeploys the old version.

To update everything: pull and redeploy the stack in Dockhand, then clear nginx's API cache:

```bash
docker exec piped-nginx sh -c 'rm -rf /tmp/pipedapi_cache/*' && docker restart piped-nginx
```

Clearing the cache matters after a backend update: nginx caches API answers (up to 60 minutes after last use) and a restart doesn't clear them, so videos opened before the update keep the old backend's answer. Run `docker compose` with the hostnames in `/docker/piped/.env`, or redeploy from Dockhand: Dockhand supplies its own variables, and the shell doesn't see them.

Check it with `curl -s https://<BACKEND_HOSTNAME>/streams/dQw4w9WgXcQ | grep -o '"url":"https://pipedproxy' | wc -l`: a working build returns 20 or more, the broken one returns 1.

## Notes

- `DISABLE_PUBSUB` and `FEED_REFRESH` are set because YouTube can't push new-video notifications to an instance that isn't public. Piped checks subscribed channels every 15 minutes instead. These settings were added to Piped in May 2026; if your image ignores them, the subscription feed only updates when a channel is opened.
- The database lives in `/docker/piped/data/db`. Add it to voltaire's backups: it holds your subscriptions and playlists.
- If playback fails again, first rebuild with the newest extractor (see "Backend build"); if that doesn't help, YouTube may be blocking your home IP: check the Piped and NewPipeExtractor issue trackers. LibreTube can still play videos because it gets them directly by default; only account sync depends on this server.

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

The themes service keeps its own data in the Docker volume `piped-themes`: hidden themes and cached video details. It rebuilds everything else every night.
