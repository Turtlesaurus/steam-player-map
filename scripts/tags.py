"""List every searchable tag a game has.

Games with player tags on Steam use those. Others (mostly new releases) get their store genres, plus any
tag in text_tags.json that their name or description mentions. That list holds only tags where a mention
matched the real tag at least 70% of the time across 42,000 tagged games.
"""
import json, os, re

from categories import HERE, STORE_GENRES, plain

# the catalogue mixes spellings from different stores
SAME = {"Role-playing": "RPG", "Role-playing (RPG)": "RPG", "Turn-based": "Turn-Based", "Real-time": "Real-Time",
    "Point-and-click": "Point & Click", "Roguelike": "Rogue-like", "Shoot 'em Up": "Shoot 'Em Up", "Off-road": "Offroad",
    "Detective-mystery": "Detective", "Managerial": "Management", "FPP": "First-Person", "TPP": "Third Person",
    "Soccer": "Football (Soccer)", "Educational": "Education", "Economic": "Economy", "Party": "Party Game",
    "Free To Play": "Free to Play", "Virtual life": "Life Sim", "Farming": "Farming Sim", "Simulator": "Simulation", "Sport": "Sports"}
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
