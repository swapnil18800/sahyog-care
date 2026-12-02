"""Public, non-PHI reading material from data/kb/*.md (front matter: title, specialty)."""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

from ..db import ROOT
from .booking import SPECIALTIES

KB_DIR = ROOT / "data" / "kb"


@lru_cache(maxsize=1)
def _articles() -> list[dict]:
    out = []
    for path in sorted(KB_DIR.glob("*.md")):
        raw = path.read_text(encoding="utf-8")
        meta, body = {}, raw
        if raw.startswith("---"):
            _, front, body = raw.split("---", 2)
            for line in front.strip().splitlines():
                k, _, v = line.partition(":")
                meta[k.strip()] = v.strip()
        out.append({"id": path.stem, "title": meta.get("title", path.stem),
                    "specialty": meta.get("specialty", ""), "body": body.strip()})
    return out


def _terms(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def search_articles(query: str, limit: int = 3) -> list[dict]:
    q = _terms(query)
    scored = [(len(q & _terms(a["title"] + " " + a["body"] + " " + a["specialty"])), a)
              for a in _articles()]
    hits = [a for s, a in sorted(scored, key=lambda x: -x[0]) if s][:limit]
    return [{"id": a["id"], "title": a["title"], "specialty": a["specialty"],
             "excerpt": a["body"][:600]} for a in hits]


def article(article_id: str) -> dict | None:
    return next((a for a in _articles() if a["id"] == article_id), None)


def specialty_info(specialty: str) -> dict:
    key = specialty.strip().lower().replace(" ", "_")
    if key not in SPECIALTIES:
        return {"error": {"code": "UNKNOWN_SPECIALTY",
                          "message": f"Known specialties: {', '.join(SPECIALTIES)}."}}
    related = [a for a in _articles() if a["specialty"] == key]
    return {"specialty": key, "label": SPECIALTIES[key],
            "about": related[0]["body"][:600] if related else "",
            "articles": [{"id": a["id"], "title": a["title"]} for a in related]}
