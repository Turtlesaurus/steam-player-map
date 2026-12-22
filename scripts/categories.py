"""Give every game one category.

Order of preference:
1. overrides.json     hand-picked, by Steam app id. Edit this to fix a game.
2. player tags        weighted by how specific a tag is and how many votes it has
3. text classifier    for new games with no tags: store description + genres (model.json)
4. store genres       last resort
"""
import collections, json, os, re

HERE = os.path.dirname(os.path.abspath(__file__))
OVER = json.load(open(os.path.join(HERE, "overrides.json"), encoding="utf-8"))
MODEL = json.load(open(os.path.join(HERE, "model.json"), encoding="utf-8"))

# category -> {tag or genre: weight}
M={
'Shooters':{'FPS':3,'Battle Royale':5,'Hero Shooter':5,'Third-Person Shooter':3,'Shooter':2,'Extraction Shooter':5,'Looter Shooter':4,'Arena Shooter':4,'Boomer Shooter':4,"Shoot 'Em Up":3,'Bullet Hell':1.5,'Tactical Shooter':4},
'MOBA':{'MOBA':6,'Auto Battler':5},
'MMO':{'MMORPG':5,'Massively Multiplayer':1.6},
'RPG':{'RPG':2,'JRPG':4,'Action RPG':3.2,'CRPG':4.5,'Party-Based RPG':3.5,'Souls-like':4,'Hack and Slash':1.8,'Dungeon Crawler':2,'Strategy RPG':3,'Tactical RPG':3,'Creature Collector':2,'Role-playing':1,'Role-playing (RPG)':1.5,'Turn-Based Combat':1.2},
'Survival & crafting':{'Survival':2.6,'Open World Survival Craft':5,'Crafting':1.8,'Zombies':.8,'Base-Building':1.3,'Base Building':1.3},
'Horror':{'Survival Horror':4,'Psychological Horror':3.5,'Horror':3},
'Strategy & MOBA':{'Strategy':1.5,'RTS':3.5,'Grand Strategy':5,'4X':5,'Turn-Based Strategy':3,'Turn-Based Tactics':3,'Real Time Tactics':3,'Wargame':3,'Tower Defense':3.5,'Real Time Strategy (RTS)':2,'Turn-based strategy (TBS)':2},
'Management & builders':{'City Builder':5,'Colony Sim':5,'Management':3,'Automation':4.5,'Resource Management':1.8,'Building':1.4,'Economy':1.2,'Transportation':1.5,'Job Simulator':2,'Shop Keeper':4},
'Life & farming sims':{'Life Sim':4,'Farming Sim':5,'Dating Sim':2.5,'Agriculture':1.5,'Cozy':1.6,'Fishing':1.5,'Hunting':2.5,'Decorating':2},
'Vehicles & racing':{'Racing':4,'Automobile Sim':4.5,'Driving':3,'Flight':3.2,'Trains':4.5,'Combat Racing':4,'Vehicular Combat':2.5,'Naval':1.2,'Tanks':3,'Motorbike':3},
'Sports':{'Sports':4,'Football (Soccer)':5,'Football (American)':5,'Basketball':5,'Baseball':5,'Golf':4,'Skateboarding':4,'Wrestling':4,'Hockey':5,'Boxing':3,'Pool':4,'Sport':3,'Cycling':4},
'Fighting & beat ’em ups':{'Fighting':4,'2D Fighter':5,'3D Fighter':5,"Beat 'em up":3.5,'Spectacle fighter':2.5},
'Roguelikes':{'Rogue-like':3,'Rogue-lite':3,'Action Roguelike':4.5,'Roguelike Deckbuilder':5,'Roguelike':3,'Traditional Roguelike':4,'Bullet Heaven':3},
'Cards & board':{'Card Game':3.6,'Card Battler':3.2,'Trading Card Game':5,'Board Game':4,'Tabletop':3.5,'Chess':5,'Mahjong':5,'Deckbuilding':2.6,'Poker':5,'Solitaire':4,'Card & Board Game':2},
'Platformers':{'Platformer':3.2,'Metroidvania':5,'2D Platformer':4,'3D Platformer':4,'Precision Platformer':4.5,'Side Scroller':1.5,'Platform':1.5},
'Puzzle & casual':{'Puzzle':3,'Casual':1.1,'Hidden Object':4,'Match 3':4,'Rhythm':3.5,'Word Game':4,'Trivia':4,'Logic':2.5,'Typing':3,'Quiz/Trivia':3,'Music':1.5,'Arcade':.9,'Jigsaw Puzzle':4,'Escape Room':4,'Organizing':2.5,'Spelling':3,'Falling Blocks':3,'Puzzle Platformer':1.5},
'Idle & desktop':{'Idler':5,'Clicker':4.5,'Utilities':6,'Software':6,'Animation & Modeling':6,'Design & Illustration':5,'Photo Editing':5,'Audio Production':5,'Video Production':5,'Game Development':3,'Desktop Companion':6,'Incremental':4},
'Party & co-op':{'Party Game':4,'Social Deduction':5,'Party':3.5,'Memes':1,'Local Multiplayer':.7,'Hobby Sim':.5},
'Story & visual novels':{'Visual Novel':4.5,'Interactive Fiction':3.5,'Point & Click':3,'Walking Simulator':3.2,'Choices Matter':1.8,'Story Rich':1.5,'Narrative':1,'Point-and-click':2,'Detective':1.8,'Mystery':1,'Multiple Endings':.6},
'Action adventure':{'Action-Adventure':2.8,'Adventure':1.2,'Action':1,'Open World':1.4,'Stealth':2,'Assassin':1.5,'Exploration':.8,'Third Person':.5},
'Sandbox & sims':{'Sandbox':2.2,'Simulation':1.2,'Simulator':.6,'Physics':1.4,'Immersive Sim':1,'Level Editor':1.4,'Destruction':1,'Cleaning':2.5},
}

# the catalogue mixes spellings from different stores and years: old -> what Steam uses now
SAME = {"Role-playing": "RPG", "Role-playing (RPG)": "RPG", "Turn-based": "Turn-Based", "Real-time": "Real-Time",
    "Point-and-click": "Point & Click", "Rogue-like": "Roguelike", "Rogue-lite": "Roguelite", "Shoot 'em Up": "Shoot 'Em Up",
    "Off-road": "Offroad", "Detective-mystery": "Detective", "Managerial": "Management", "FPP": "First-Person", "TPP": "Third Person",
    "Soccer": "Football (Soccer)", "Educational": "Education", "Economic": "Economy", "Party": "Party Game", "Free To Play": "Free to Play",
    "Virtual life": "Life Sim", "Farming": "Farming Sim", "Simulator": "Simulation", "Sport": "Sports", "Base-Building": "Base Building",
    "Puzzle-Platformer": "Puzzle Platformer", "e-sports": "eSports", "Dog": "Dogs", "Vampire": "Vampires", "Dwarf": "Dwarves", "Elf": "Elves",
    "Assassin": "Assassins", "Pool": "Billiards", "Snooker": "Billiards", "Fox": "Foxes", "Mouse only": "Mouse Only"}

NAME = {"MOBA": "Strategy & MOBA"}
BY_TAG = collections.defaultdict(list)
for _c, _m in M.items():
    for _t, _w in _m.items():
        BY_TAG[_t].append((_c, _w))
for _old, _new in SAME.items():
    if _old in BY_TAG and _new not in BY_TAG:
        BY_TAG[_new] = BY_TAG[_old]

STORE_GENRES = {"Indie", "Casual", "Simulation", "Action", "Strategy", "Adventure", "RPG", "Sports", "Racing",
    "Utilities", "Education", "Early Access", "Free To Play", "Massively Multiplayer", "Animation & Modeling",
    "Design & Illustration", "Video Production", "Audio Production", "Photo Editing", "Game Development",
    "Web Publishing", "Software Training"}


def plain(html):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html or ""))


def from_text(name, description, genres):
    text = " ".join("gzz" + re.sub(r"\W", "", g).lower() for g in genres if g in STORE_GENRES)
    text += f" {name} {name} {plain(description)[:2500]}"
    w = re.findall(r"[a-z0-9]+", text.lower())
    grams = set(w) | {a + " " + b for a, b in zip(w, w[1:])}
    score, norm = [0.0] * len(MODEL["classes"]), 0.0
    for g in grams:
        row = MODEL["w"].get(g)
        if row:
            idf = row[0]
            norm += idf * idf
            for i, c in enumerate(row[1:]):
                score[i] += idf * c / 1000
    norm = norm ** 0.5 or 1
    score = [s / norm + b for s, b in zip(score, MODEL["bias"])]
    return MODEL["classes"][score.index(max(score))]


def from_tags(tags, genres):
    score = collections.Counter()
    for i, t in enumerate(tags):
        for c, w in BY_TAG.get(t, []):
            score[c] += w * max(0.25, 1 - 0.055 * i)
    for t in genres:
        for c, w in BY_TAG.get(t, []):
            score[c] += w * (0.25 if tags else 1)
    return NAME.get(score.most_common(1)[0][0], score.most_common(1)[0][0]) if score else None


def category(app_id, meta):
    if str(app_id) in OVER:
        return OVER[str(app_id)]
    m = meta or {}
    tags, genres, desc = m.get("tags") or [], m.get("genres") or [], m.get("description")
    if len(tags) < 5 and desc and len(plain(desc)) > 80:
        return from_text(m.get("name") or "", desc, genres)
    return from_tags(tags, genres) or "Action adventure"
