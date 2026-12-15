"""Transcript service for the YouTube RAG Assistant page.

POST /transcript  {"url": "..."}  ->  {"video_id", "text", "segments"}
GET  /health

Fetches the caption track YouTube already provides for a video (via the
youtube-transcript-api package). Only works for videos that have captions
enabled, and YouTube can block requests from some cloud IP ranges.
"""
import re
from urllib.parse import parse_qs, urlparse

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from youtube_transcript_api import YouTubeTranscriptApi

app = FastAPI(title="YouTube Transcript Service")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # the demo page may be served from GitHub Pages or localhost
    allow_methods=["POST", "GET"],
    allow_headers=["*"],
)

VIDEO_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")


class TranscriptRequest(BaseModel):
    url: str


def extract_video_id(url: str) -> str | None:
    """Accept a bare 11-character id or the common YouTube URL forms."""
    url = url.strip()
    if VIDEO_ID.match(url):
        return url
    parsed = urlparse(url if "://" in url else "https://" + url)
    host = parsed.netloc.lower().removeprefix("www.").removeprefix("m.")
    candidate = None
    if host == "youtu.be":
        candidate = parsed.path.lstrip("/").split("/")[0]
    elif host in ("youtube.com", "music.youtube.com"):
        if parsed.path == "/watch":
            candidate = parse_qs(parsed.query).get("v", [None])[0]
        elif parsed.path.startswith(("/embed/", "/shorts/", "/live/")):
            candidate = parsed.path.split("/")[2]
    return candidate if candidate and VIDEO_ID.match(candidate) else None


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/transcript")
def transcript(req: TranscriptRequest) -> dict:
    video_id = extract_video_id(req.url)
    if not video_id:
        raise HTTPException(400, "Could not find a YouTube video id in that URL.")
    try:
        fetched = YouTubeTranscriptApi().fetch(video_id, languages=("en",))
    except Exception as exc:  # captions missing, disabled, or blocked
        raise HTTPException(502, f"Transcript not available for this video: {type(exc).__name__}")
    segments = [{"text": s.text, "start": s.start} for s in fetched]
    text = " ".join(s["text"].replace("\n", " ").strip() for s in segments if s["text"].strip())
    if not text:
        raise HTTPException(502, "The transcript for this video is empty.")
    return {"video_id": video_id, "text": text, "segments": segments}
