"""Four subagents for literature review. Each does one job on the local sample corpus."""
import math
import re

try:
    from .corpus import CORPUS
except ImportError:
    from corpus import CORPUS

STOP = {"the", "and", "of", "a", "an", "in", "for", "on", "to", "with", "how", "is", "are", "we", "our", "that", "by", "from"}
CURRENT_YEAR = 2026


def tokens(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in STOP and len(t) > 1]


class SearchSubagent:
    """Ranks sample abstracts by TF-IDF-style overlap with the topic."""
    name = "SearchSubagent"

    def search(self, topic: str, k: int = 5) -> list[dict]:
        q = set(tokens(topic))
        if not q:
            return []
        n = len(CORPUS)
        docs = [(d, set(tokens(d["title"] + " " + d["text"]))) for d in CORPUS]
        df = {t: sum(1 for _, s in docs if t in s) for t in q}
        scored = []
        for d, s in docs:
            score = sum(math.log((n + 1) / (df[t] + 1)) + 1 for t in q if t in s)
            if score > 0:
                scored.append({**d, "score": round(score, 2), "matched": sorted(q & s)})
        scored.sort(key=lambda x: x["score"], reverse=True)
        return scored[:k]


class CritiqueSubagent:
    """Flags weak evidence. These are rules about the record, not a judgement of the paper's quality."""
    name = "CritiqueSubagent"

    def review(self, doc: dict) -> list[str]:
        flags = []
        if doc["sample_size"] < 100:
            flags.append(f"small sample ({doc['sample_size']})")
        if CURRENT_YEAR - doc["year"] > 3:
            flags.append(f"older than three years ({doc['year']})")
        if not doc["limitations"]:
            flags.append("no limitations stated")
        elif "small" in doc["limitations"].lower() or "only" in doc["limitations"].lower():
            flags.append("limitations noted: " + doc["limitations"])
        return flags


class ReaderSubagent:
    """Pulls the sentences from each source that best match the topic."""
    name = "ReaderSubagent"

    def claims(self, doc: dict, topic: str, k: int = 2) -> list[dict]:
        q = set(tokens(topic))
        sentences = [s.strip() for s in re.split(r"(?<=\.)\s+", doc["text"]) if s.strip()]
        ranked = sorted(sentences, key=lambda s: len(q & set(tokens(s))), reverse=True)
        return [{"doc_id": doc["id"], "sentence": s} for s in ranked[:k] if q & set(tokens(s))]


class WriterSubagent:
    """Drafts a short review. Every claim carries the ID of the sample abstract it came from."""
    name = "WriterSubagent"

    def draft(self, topic: str, docs: list[dict], claims: list[dict], flags: dict) -> str:
        lines = [f"# Draft review: {topic}", "",
                 "This draft uses only the fictional sample abstracts in this demo. It is not a real literature review.", "",
                 "## Findings"]
        for c in claims:
            lines.append(f"- {c['sentence']} [{c['doc_id']}]")
        lines += ["", "## Sources included"]
        for d in docs:
            lines.append(f"- [{d['id']}] {d['title']} ({d['year']}, n={d['sample_size']})")
        open_points = [f"{d['id']}: {', '.join(flags[d['id']])}" for d in docs if flags.get(d["id"])]
        lines += ["", "## Open questions and caveats"] + ([f"- {p}" for p in open_points] or ["- None flagged."])
        return "\n".join(lines)
