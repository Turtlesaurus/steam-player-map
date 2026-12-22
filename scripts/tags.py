"""List every searchable tag a game has.

Games with tags on Steam use those. The few without any yet get their store genres, plus any
tag in text_tags.json that their name or description mentions. That list holds only tags where a mention
matched the real tag at least 70% of the time across 42,000 tagged games.
"""
import json, os, re

from categories import HERE, SAME, STORE_GENRES, plain

SKIP = {"Experience", "Gaming", "Foreign", "Football", "Masterpiece", "Modern", "Sequel"}
ENOUGH = 5  # with this many player tags, trust them alone


def pattern(tag):
    words = [w for w in re.split(r"[^a-z0-9]+", tag.lower()) if w]
    return re.compile(r"(?<![a-z0-9])" + r"[\W_]*".join(map(re.escape, words)) + r"s?(?![a-z0-9])")


TEXT = [(t, pattern(t)) for t in json.load(open(os.path.join(HERE, "text_tags.json"), encoding="utf-8"))]


def tags_for(meta):
    m = meta or {}
    found = list(m.get("tags") or [])
    if len(found) < ENOUGH:
        text = f"{m.get('name') or ''} {plain(m.get('description'))}".lower()
        found += [g for g in m.get("genres") or [] if g in STORE_GENRES] + [t for t, p in TEXT if p.search(text)]
    return list(dict.fromkeys(SAME.get(t, t) for t in found if t not in SKIP))
