"""Run with: python test_service.py  (no network needed; the library is mocked)"""
import sys
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import app as svc  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

client = TestClient(svc.app)


def test_video_id_forms():
    vid = "dQw4w9WgXcQ"
    for url in [vid, f"https://www.youtube.com/watch?v={vid}&t=10",
                f"https://youtu.be/{vid}", f"youtube.com/shorts/{vid}",
                f"https://m.youtube.com/embed/{vid}"]:
        assert svc.extract_video_id(url) == vid, url
    assert svc.extract_video_id("https://example.com/watch?v=dQw4w9WgXcQ") is None
    assert svc.extract_video_id("not a url") is None


class FakeSnippet:
    def __init__(self, text, start):
        self.text, self.start = text, start


def fake_api(snippets=None, raises=None):
    class FakeApi:
        def fetch(self, video_id, languages=("en",)):
            if raises:
                raise raises
            return snippets
    return FakeApi


def test_transcript_joined_and_segmented(monkeypatch=None):
    snips = [FakeSnippet("Hello there", 0.0), FakeSnippet("RAG\nexplained.", 2.5)]
    svc.YouTubeTranscriptApi = fake_api(snips)
    r = client.post("/transcript", json={"url": "https://youtu.be/dQw4w9WgXcQ"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["text"] == "Hello there RAG explained."
    assert body["segments"][1] == {"text": "RAG\nexplained.", "start": 2.5}


def test_bad_url_is_400():
    assert client.post("/transcript", json={"url": "https://example.com"}).status_code == 400


def test_library_error_is_502_not_500():
    svc.YouTubeTranscriptApi = fake_api(raises=RuntimeError("no captions"))
    r = client.post("/transcript", json={"url": "dQw4w9WgXcQ"})
    assert r.status_code == 502 and "RuntimeError" in r.json()["detail"]


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("PASS", name)
