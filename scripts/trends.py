"""Per-tag numbers for people deciding what to make: demand, supply and reception.

Demand     share of releases that reached HIT reviews, among games out for at least SETTLE days,
           plus players in the most-played games with the tag
Supply     releases per 30 days over the past year, and the last 90 days against the 90 before
Reception  middle review score, among games with enough reviews to have one
"""
import collections, datetime as dt, itertools, math, statistics

HIT, SETTLE, SCORED, BINS, MIN_GAMES = 100, 30, 10, 12, 40
STEPS = (50, 70, 80, 95)  # review-score bands: under 50, 50-69, 70-79, 80-94, 95+

GENRES = set("""Action RPG|Action Roguelike|Action-Adventure|Arcade|Auto Battler|Automation|Automobile Sim|Base Building|Battle Royale|Beat 'em up|Board Game|Boomer Shooter|Bullet Heaven|Bullet Hell|Card Battler|Card Game|Character Action Game|Choose Your Own Adventure|City Builder|Clicker|Collectathon|Colony Sim|Creature Collector|CRPG|Dating Sim|Deckbuilding|Desktop Companion|Dungeon Crawler|Escape Room|Extraction Shooter|Falling Blocks|Farming Sim|Fighting|2D Fighter|3D Fighter|Flight|FPS|Grand Strategy|Hack and Slash|Hero Shooter|Hidden Object|Hobby Sim|Horror|Idler|Immersive Sim|Incremental|Interactive Fiction|Job Simulator|JRPG|Life Sim|Looter Shooter|Management|Match 3|Medical Sim|Metroidvania|MMORPG|MOBA|Mystery Dungeon|On-Rails Shooter|Open World Survival Craft|Otome|Outbreak Sim|Party Game|Party-Based RPG|Pinball|Platformer|2D Platformer|3D Platformer|Precision Platformer|Point & Click|Political Sim|Psychological Horror|Puzzle|Puzzle Platformer|Racing|Combat Racing|Real Time Tactics|Rhythm|Roguelike|Roguelite|Roguelike Deckbuilder|RPG|RTS|Action RTS|Runner|Sandbox|Shoot 'Em Up|Shop Keeper|Simulation|Social Deduction|Sokoban|Solitaire|Souls-like|Space Sim|Spectacle fighter|Sports|Stealth|Strategy|Strategy RPG|Survival|Survival Horror|Tactical RPG|Third-Person Shooter|Top-Down Shooter|Tower Defense|Trading Card Game|Traditional Roguelike|Trivia|Turn-Based Strategy|Turn-Based Tactics|Twin Stick Shooter|Typing|Visual Novel|Walking Simulator|Wargame|Word Game|4X|God Game|Arena Shooter""".split("|"))
THEMES = set("""Fantasy|Dark Fantasy|Sci-fi|Cyberpunk|Steampunk|Post-apocalyptic|Dystopian|Medieval|Historical|Alternate History|World War I|World War II|Cold War|Military|War|Futuristic|Space|Mars|Aliens|Robots|Mechs|Zombies|Vampires|Werewolves|Demons|Dragons|Dinosaurs|Pirates|Ninja|Samurai|Vikings|Western|Noir|Crime|Heist|Detective|Mystery|Thriller|Supernatural|Lovecraftian|Gothic|Mythology|Magic|Superhero|Espionage|Conspiracy|Hacking|Cats|Dogs|Animals|Foxes|Birds|Horses|Wolves|Capybaras|Nature|Underwater|Underground|Snow|Trains|Tanks|Naval|Sailing|Submarine|Cooking|Agriculture|Mining|Fishing|Hunting|Cleaning|Decorating|Organizing|Cozy|Wholesome|Relaxing|Cute|Dark|Dark Humor|Dark Comedy|Comedy|Funny|Parody|Satire|Surreal|Psychedelic|Psychological|Emotional|Philosophical|Romance|LGBTQ+|Family Friendly|Political|Politics|Capitalism|Economy|Music|Science|Programming|Education|Martial Arts|Swordplay|Archery|Time Travel|Faith|Xianxia|Wuxia|Rome|Assassins|Villain Protagonist|Investigation|Trading|Gambling|Dice|Offroad|Motorbike|Bikes""".split("|"))
# Mostly added by fans of games that already did well, or not a creative choice, so they'd mislead here
LEAVE_OUT = set("""Great Soundtrack|Soundtrack|Replay Value|Addictive|Beautiful|Epic|Classic|Cult Classic|Masterpiece|Memes|Nostalgia|Immersive|Well-Written|Lore-Rich|Moddable|Mod|Reboot|Remake|Benchmark|Crowdfunded|Kickstarter|Early Access|Free to Play|Indie|Casual|Action|Adventure|Singleplayer|Sexual Content|Nudity|Mature|Hentai|NSFW|Utilities|Software|Software Training|Animation & Modeling|Design & Illustration|Video Production|Audio Production|Photo Editing|Web Publishing|Game Development|Hardware|Steam Machine|TrackIR|Based On A Novel|Games Workshop|LEGO|Warhammer 40K|Dungeons & Dragons|Movie|Feature Film|Documentary|Episodic|Violent|Gore|Blood|Atmospheric|Difficult""".split("|"))


def summarize(games):
    """games: [(days since release, positive %, reviews)]"""
    settled = [r for d, _, r in games if d >= SETTLE]
    scores = [p for _, p, r in games if r >= SCORED]
    bins = [0] * BINS
    for d, _, _ in games:
        if d // 30 < BINS:
            bins[BINS - 1 - d // 30] += 1
    bands = [0] * (len(STEPS) + 1)
    for p in scores:
        bands[sum(p >= s for s in STEPS)] += 1
    now, before = sum(bins[-3:]), sum(bins[-6:-3])
    return {"n": len(games), "settled": len(settled), "hits": sum(r >= HIT for r in settled),
            "typical": round(statistics.median(settled)) if settled else 0,
            "score": round(statistics.median(scores)) if len(scores) >= 20 else None, "bands": bands, "bins": bins,
            "now": now, "before": before}


def low(hits, n, z=1.96):
    """Low end of the 95% range for a share (Wilson), so a lucky handful of games can't top a list."""
    p = hits / n
    return (p + z * z / (2 * n) - z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / (1 + z * z / n)


def standouts(games, tags, limit=12, least=60, per_tag=2):
    """Pairs of genre and theme tags whose games did clearly better than those of either tag alone.

    games: [(days since release, reviews, tags)]. Pairs that mostly overlap say nothing new, so they're skipped.
    """
    ok = {t for t, v in tags.items() if v["group"] != "other" and v["settled"]}
    count, hits = collections.Counter(), collections.Counter()
    for d, r, ts in games:
        if d >= SETTLE:
            for pair in itertools.combinations(sorted(ok & set(ts)), 2):
                count[pair] += 1
                hits[pair] += r >= HIT
    odds = {t: tags[t]["hits"] / tags[t]["settled"] for t in ok}
    found = []
    for (a, b), n in count.items():
        if n >= least and n < 0.6 * min(tags[a]["settled"], tags[b]["settled"]):
            lo, best = low(hits[a, b], n), max(odds[a], odds[b])
            if lo > best * 1.1:
                found.append((lo, a, b, n, hits[a, b]))
    used, out = collections.Counter(), []
    for lo, a, b, n, h in sorted(found, reverse=True):
        if used[a] < per_tag and used[b] < per_tag:
            used[a] += 1
            used[b] += 1
            out.append((a, b, n, h))
    return out[:limit]


def build(released, end, played, tags_of):
    """released: [(app id, date, positive %, reviews)]; played: [(app id, players, players before or None)]"""
    last = dt.date.fromisoformat(end)
    by = {}
    everything = []
    for i, d, p, r in released:
        g = ((last - dt.date.fromisoformat(d)).days, p or 0, r)
        everything.append(g)
        for t in tags_of(i):
            by.setdefault(t, []).append(g)
    crowd = {}
    for i, now, before in played:
        for t in tags_of(i):
            c = crowd.setdefault(t, [0, 0, 0, 0])
            c[0] += now
            c[3] += 1
            if before:
                c[1] += now
                c[2] += before
    out = {}
    for t, g in by.items():
        if len(g) < MIN_GAMES or t in LEAVE_OUT:
            continue
        c = crowd.get(t, [0, 0, 0, 0])
        out[t] = {**summarize(g), "group": "genre" if t in GENRES else "theme" if t in THEMES else "other", "players": round(c[0]), "playing": c[3],
                  "trend": round((c[1] / c[2] - 1) * 100, 1) if c[2] else None}
    last_day = lambda d: (last - dt.date.fromisoformat(d)).days
    pairs = standouts([(last_day(d), r, tags_of(i)) for i, d, _, r in released], out)
    return {"end": end, "mixes": pairs, "hit": HIT, "settle": SETTLE, "all": summarize(everything), "tags": out}
