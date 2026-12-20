# Themes

Learns what you watch and proposes a page of themes, each with suggested videos. It runs next to Piped on
voltaire, so every client that talks to the Piped API can show the same themes.

## How it works

Every night (09:00 UTC) and for each Piped user with watch history:

1. **Reads the watch history** from Piped's database. Videos stopped within the first 30 seconds are left out.
2. **Fetches each video's category, tags and description** from the Piped backend, once per video.
3. **Turns each video into a meaning vector** with a small multilingual model
   (`paraphrase-multilingual-MiniLM-L12-v2`, runs on the CPU, ships in the image), and **groups** similar
   videos. A group needs at least two videos.
4. **Ranks the groups** by how much of their videos was watched, with recent viewing counting more
   (interest halves every 60 days). Keeps the top 12, plus 4 spares.
5. **Names each group** and writes a search query for it with a local Ollama model (`gemma3:4b`). If Ollama
   can't be reached, names come from the group's most distinctive words.
6. **Fills each theme** with up to 20 videos from a Piped search for that query, leaving out videos already
   watched, shorts and clips under 2 minutes.

Hiding a theme takes effect at once, and a spare takes its place. A hidden theme stays hidden as it gains
videos, because it is recognised by its meaning rather than by its exact list of videos.

## API

On the Piped API hostname, with the Piped login token in `Authorization`, as for Piped's own
authenticated calls:

| Call | Does |
|---|---|
| `GET /themes` | `{updated, pending, hiddenCount, themes: [{id, name, query, category, channels, watchedCount, videos}]}`. `videos` are Piped stream items. `pending` is true until the first run for this user has finished; the first call starts that run. |
| `POST /themes/{id}/hide` | Hides a theme. Answers with the updated list. |
| `POST /themes/unhide` | Shows hidden themes again (from the next run, which starts right away). |
| `GET /themes/health` | `{ok: true}` |

## Settings

Environment variables, set in `deploy/compose.yaml` (with defaults from `/docker/piped/.env`):

| Variable | Default | |
|---|---|---|
| `PGHOST`, `PGUSER`, `PGPASSWORD`, `PGDATABASE` | | Piped's Postgres (or a `DATABASE_URL`, with special characters in the password URL-encoded) |
| `PIPED_API` | `http://piped:8080` | Piped backend, inside the stack |
| `OLLAMA_URL` | `http://host.docker.internal:11434` | Empty: no model, word-based names |
| `OLLAMA_MODEL` | `gemma3:4b` | |
| `RUN_AT` | `09:00` | Nightly run, UTC |

## Development

```
cd themes
uv run pytest
```

`themes.load_csv` and `themes.enrich` let you try the theme finder on a CSV export of `watch_history`
without the service.
