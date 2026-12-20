"""Learns viewing themes from Piped watch history.

Each watched video becomes a "meaning" vector (a small multilingual model reads its title, tags,
category and the start of its description). Similar videos are grouped, each group is named by
its most distinctive words, and groups are ranked by how much of their videos was watched,
recent viewing counting more.
"""

import csv
import hashlib
import html
import json
import math
import re
import os
import time
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import requests
from sklearn.cluster import AgglomerativeClustering

MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
MIN_WATCHED_S = 30
HALF_LIFE_DAYS = 60
MAX_THEMES = 12
MAX_CANDIDATES = 20  # extra themes stand in for hidden ones
HIDDEN_SIMILARITY = 0.85
DISTANCE = 0.75
MIN_VIDEOS = 2  # a theme needs at least this many watched videos  # cosine distance under which videos join one group (lower = more, tighter themes)

STOPWORDS = set("""
a about after all also an and any are as at be been best but by can could did do does don for from
get got has have how i if in into is it its just like make more most my new no not now of on one or
our out over s so some than that the their them then there these they this to too up us vs was way
we what when which who why will with you your official video full episode part ft feat amp quot
au aux avec ce ces dans de des du elle en est et il je la le les leur mais nous on ou par pas
pour qui que sa se ses son sur un une vous
""".split())


@dataclass
class Watched:
    video_id: str
    title: str
    channel: str
    channel_url: str
    duration: float
    position: float
    watched_at: int
    category: str = ""
    tags: list = field(default_factory=list)
    description: str = ""

    def weight(self, now_ms):
        fraction = min(1.0, self.position / self.duration) if self.duration > 0 else 0.5
        age_days = max(0.0, (now_ms - self.watched_at) / 86_400_000)
        return fraction * math.pow(0.5, age_days / HALF_LIFE_DAYS)

    def text(self):
        return " . ".join(filter(None, [
            self.title,
            self.category,
            ", ".join(self.tags[:15]),
            self.description[:300],
        ]))


def load_csv(path):
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            yield Watched(row["video_id"], row["title"], row["uploader_name"], row["uploader_url"],
                          float(row["duration"] or 0), float(row["current_time_s"] or 0),
                          int(row["watched_at"]))


def enrich(videos, api_url, cache_dir):
    """Adds category, tags and description from Piped's /streams, cached on disk (for trying it out locally;
    the service keeps them in its own store)."""
    cache_dir = Path(cache_dir)
    cache_dir.mkdir(parents=True, exist_ok=True)
    for v in videos:
        cached = cache_dir / f"{v.video_id}.json"
        if cached.exists():
            data = json.loads(cached.read_text())
        else:
            try:
                r = requests.get(f"{api_url}/streams/{v.video_id}", timeout=30)
                data = r.json()
                data = {k: data.get(k) for k in ("category", "tags", "description")}
            except Exception:
                data = {}
            cached.write_text(json.dumps(data))
            time.sleep(0.3)
        v.category = data.get("category") or ""
        v.tags = data.get("tags") or []
        v.description = clean_description(data.get("description") or "")


def clean_description(text):
    return re.sub(r"<[^>]+>|https?://\S+", " ", html.unescape(text))


def load_embedder():
    from fastembed import TextEmbedding
    return TextEmbedding(MODEL, cache_dir=os.environ.get("MODEL_DIR"))


def is_hidden(theme, hidden, similarity=HIDDEN_SIMILARITY):
    """A theme counts as hidden when it is one the user hid, or close enough to it in meaning: theme ids
    change as new videos join a theme, so a hidden theme is recognised by its centroid."""
    for h in hidden:
        if h["id"] == theme["id"]:
            return True
        if h.get("centroid") and float(np.dot(theme["centroid"], h["centroid"])) >= similarity:
            return True
    return False


def find_themes(videos, now_ms=None, embedder=None):
    now_ms = now_ms or int(time.time() * 1000)
    videos = [v for v in videos if v.position >= MIN_WATCHED_S]
    if len(videos) < 2:
        return []

    if embedder is None:
        embedder = load_embedder()
    vectors = np.array(list(embedder.embed([v.text() for v in videos])))
    vectors /= np.linalg.norm(vectors, axis=1, keepdims=True)

    labels = AgglomerativeClustering(n_clusters=None, distance_threshold=DISTANCE,
                                     metric="cosine", linkage="average").fit_predict(vectors)

    groups = [g for g in sorted(set(labels)) if sum(1 for l in labels if l == g) >= MIN_VIDEOS]
    themes = []
    for g in groups:
        members = [v for v, l in zip(videos, labels) if l == g]
        categories = _count(v.category for v in members if v.category)
        channels = _count(v.channel for v in members)
        name_words = _name(members, videos)
        category = max(categories, key=categories.get) if categories else ""
        centroid = vectors[[i for i, l in enumerate(labels) if l == g]].mean(axis=0)
        themes.append({
            "id": _theme_id(members),
            "centroid": (centroid / np.linalg.norm(centroid)).tolist(),
            "name": " · ".join(w.title() if w.islower() else w for w in name_words) or category or "?",
            "query": " ".join(name_words[:2]) or category,
            "category": category,
            "score": round(sum(v.weight(now_ms) for v in members), 3),
            "videos": [v.title for v in members],
            "video_ids": [v.video_id for v in members],
            "channels": sorted(channels, key=channels.get, reverse=True),
        })
    themes.sort(key=lambda t: t["score"], reverse=True)
    return themes[:MAX_CANDIDATES]


def _count(items):
    counts = {}
    for item in items:
        counts[item] = counts.get(item, 0) + 1
    return counts


def _words(text):
    return [w for w in re.findall(r"[^\W\d_]{3,}", text.lower()) if w not in STOPWORDS]


def _name(members, everyone):
    """Up to 3 words that describe the group: tags and title words shared by several of its videos
    and rare elsewhere, leaving out the channels' own names."""
    channel_words = {w for v in members for w in _words(v.channel)}
    df_all = _count(w for v in everyone for w in set(_words(v.title) + [t.lower() for t in v.tags]))
    scores = {}
    for v in members:
        seen = set()
        for tag in v.tags:
            t = tag.lower().strip()
            if 3 <= len(t) <= 25 and not any(c in t.split() for c in channel_words) and t not in seen:
                scores[t] = scores.get(t, 0) + 2
                seen.add(t)
        for w in _words(v.title):
            if w not in channel_words and w not in seen:
                scores[w] = scores.get(w, 0) + 1
                seen.add(w)
    need = 2 if len(members) > 1 else 1
    ranked = []
    for term, score in scores.items():
        shared = sum(1 for v in members if term in (v.title.lower() + " " + " ".join(v.tags).lower()))
        if shared >= need:
            ranked.append((score * shared / math.log(2 + df_all.get(term, 1)), term))
    ranked.sort(reverse=True)
    name = []
    for _, term in ranked:
        if not any(term in n or n in term for n in name):
            name.append(term)
        if len(name) == 3:
            break
    return name


def _theme_id(members):
    return hashlib.sha1(",".join(sorted(v.video_id for v in members)).encode()).hexdigest()[:12]


NAMING_PROMPT = """These YouTube videos were grouped together because someone watched them. Give the group a \
short, natural category name (2 to 4 words), like a section title on a video site, plus a YouTube search query \
(2 to 5 words) that would find more videos of this kind from other channels. Use the language most of the \
titles are in. Answer only with JSON: {{"name": "...", "query": "..."}}

Videos:
{videos}"""


def name_with_llm(themes, ollama_url, model, timeout=300):
    """Replaces the word-based names and queries with ones from a local model. Keeps the word-based ones
    for a theme when the model can't be reached or answers badly."""
    for theme in themes:
        try:
            r = requests.post(f"{ollama_url}/api/generate", timeout=timeout, json={
                "model": model, "stream": False, "format": "json", "options": {"temperature": 0, "seed": 1},
                "prompt": NAMING_PROMPT.format(videos="\n".join("- " + t for t in theme["videos"][:12])),
            })
            answer = json.loads(r.json()["response"])
            name, query = str(answer.get("name", "")).strip(), str(answer.get("query", "")).strip()
            if 2 <= len(name) <= 60 and 2 <= len(query) <= 80:
                theme["name"], theme["query"] = name, query
        except Exception:
            continue
    return themes


def suggest(api_url, query, exclude_ids, count=20, min_duration=120):
    """Videos for a theme: Piped search results that weren't watched and aren't shorts."""
    found, seen, nextpage = [], set(exclude_ids), None
    for _ in range(3):
        params = {"q": query, "filter": "videos"}
        if nextpage:
            params["nextpage"] = nextpage
        url = f"{api_url}/nextpage/search" if nextpage else f"{api_url}/search"
        data = requests.get(url, params=params, timeout=60).json()
        for item in data.get("items", []):
            video_id = (item.get("url") or "").split("v=")[-1]
            if (item.get("type") != "stream" or item.get("isShort") or not video_id or video_id in seen
                    or (item.get("duration") or 0) < min_duration):
                continue
            seen.add(video_id)
            found.append({k: item.get(k) for k in ("url", "title", "thumbnail", "uploaderName", "uploaderUrl",
                                                   "uploaderAvatar", "uploaderVerified", "duration", "uploaded",
                                                   "uploadedDate", "views")})
            if len(found) >= count:
                return found
        nextpage = data.get("nextpage")
        if not nextpage:
            break
    return found
