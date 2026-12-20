import numpy as np

import themes

NOW = 1_800_000_000_000
DAY = 86_400_000


def video(video_id, title, channel="Some Channel", tags=(), position=600, duration=600, age_days=0):
    return themes.Watched(video_id, title, channel, "/channel/x", duration, position, NOW - age_days * DAY,
                          tags=list(tags))


class FakeEmbedder:
    """Puts videos on one of a few fixed directions according to a keyword in the title."""
    AXES = {"car": 0, "cook": 1, "code": 2}

    def embed(self, texts):
        for text in texts:
            v = np.full(len(self.AXES), 0.05)
            for word, axis in self.AXES.items():
                if word in text.lower():
                    v[axis] = 1.0
            yield v


def history():
    return [
        video("car00000001", "Car review: V12 supercar", tags=["supercar", "review"]),
        video("car00000002", "Classic car restoration", tags=["supercar", "restoration"]),
        video("car00000003", "Track car day", tags=["supercar"]),
        video("cook0000001", "Cook a burger", tags=["recipe"], age_days=120),
        video("cook0000002", "Cook pasta at home", tags=["recipe"], age_days=120),
        video("code0000001", "Code with AI", tags=["coding"], position=10),  # stopped early: ignored
        video("code0000002", "Learn to code in Rust", tags=["coding"]),
    ]


def test_groups_similar_videos_and_ranks_recent_full_viewing_first():
    found = themes.find_themes(history(), now_ms=NOW, embedder=FakeEmbedder())
    assert [sorted(t["video_ids"]) for t in found] == [
        ["car00000001", "car00000002", "car00000003"],
        ["cook0000001", "cook0000002"],
    ]
    assert "supercar" in found[0]["name"].lower()


def test_theme_needs_two_videos_watched_past_thirty_seconds():
    found = themes.find_themes(history(), now_ms=NOW, embedder=FakeEmbedder())
    assert not any("code0000002" in t["video_ids"] for t in found)


def test_hidden_theme_stays_hidden_after_it_gains_videos():
    before = themes.find_themes(history()[:3] + history()[3:5], now_ms=NOW, embedder=FakeEmbedder())[0]
    after = themes.find_themes(history() + [video("car00000004", "Car auction")], now_ms=NOW,
                               embedder=FakeEmbedder())[0]
    assert before["id"] != after["id"]
    assert themes.is_hidden(after, [{"id": before["id"], "centroid": before["centroid"]}])
    cooking = themes.find_themes(history(), now_ms=NOW, embedder=FakeEmbedder())[1]
    assert not themes.is_hidden(cooking, [{"id": before["id"], "centroid": before["centroid"]}])


def test_suggestions_skip_watched_videos_shorts_and_clips(monkeypatch):
    def item(video_id, duration=900, short=False, kind="stream"):
        return {"type": kind, "url": f"/watch?v={video_id}", "title": video_id, "duration": duration,
                "isShort": short, "uploaderName": "Other"}

    pages = {None: {"items": [item("watched0001"), item("short000001", short=True), item("clip0000001", 60),
                              item("channel0001", kind="channel"), item("good0000001")], "nextpage": "p2"},
             "p2": {"items": [item("good0000001"), item("good0000002")], "nextpage": None}}

    class Response:
        def __init__(self, data):
            self.data = data

        def json(self):
            return self.data

    monkeypatch.setattr(themes.requests, "get", lambda url, params, timeout: Response(pages[params.get("nextpage")]))
    found = themes.suggest("http://piped", "supercar reviews", {"watched0001"})
    assert [v["url"] for v in found] == ["/watch?v=good0000001", "/watch?v=good0000002"]
