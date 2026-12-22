"""Download the latest data and rebuild site/data. Standard library only.

    python scripts/update.py                      download, then build
    python scripts/update.py --census DIR --catalogue FILE.json.gz    build from local copies
"""
import argparse, collections, csv, datetime as dt, glob, gzip, io, json, os, re, sys, urllib.request

from categories import category, plain
from tags import tags_for

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT, HIST = os.path.join(ROOT, "site", "data"), os.path.join(ROOT, "history")
CENSUS = ["https://thegamecensus.com/data/", "https://raw.githubusercontent.com/aimaniac555/thegamecensus-data/main/data/"]
CATALOGUE = "https://github.com/leinstay/steamdb/releases/latest/download/steamdb.min.json.gz"
TOP, KEEP_DAYS, MIN_REVIEWS, NEW_WINDOWS = 1000, 400, 10, (30, 90, 365)
EXPLICIT_TAGS = {"Hentai", "NSFW"}
EXPLICIT = re.compile(r"\b(hentai|nsfw|erotic\w*|sexual\w*|nud(e|es|ity)|lewd|porn\w*|ecchi|uncensored|sexy|sex|stripper|striptease|futanari|milf|r18|18\+|gooning|gooner|goon to|cuck(ed|old)?|ntr|boobs?|horny|hot (girls?|moms?))", re.I)


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "steam-player-map (daily build)"})
    with urllib.request.urlopen(req, timeout=300) as r:
        return r.read()


def census(name, need, folder):
    """Read a Game Census CSV: a local folder if given, else the live site, else its GitHub mirror."""
    err = None
    for base in ([folder] if folder else CENSUS):
        try:
            raw = open(os.path.join(base, name), "rb").read() if folder else get(base + name)
            rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8"))))
            if len(rows) < 1000 or not need <= set(rows[0]):
                raise ValueError(f"unexpected contents ({len(rows)} rows)")
            print(f"{name}: {len(rows):,} rows from {base}")
            return rows
        except Exception as e:
            err = e
            print(f"{name}: {base} failed: {e}", file=sys.stderr)
    raise SystemExit(f"No source worked for {name}: {err}")


def merge_history(rows, today):
    """Add new days to history/YYYY-MM.csv, so games that later drop out keep their past."""
    hist = collections.defaultdict(dict)
    for f in sorted(glob.glob(os.path.join(HIST, "*.csv"))):
        for r in csv.DictReader(open(f, encoding="utf-8")):
            hist[r["app_id"]][r["date"]] = int(r["max_players"])
    for r in rows:
        if r["date"] < today:  # today is still being counted
            hist[r["app_id"]][r["date"]] = int(r["max_players"])
    months = collections.defaultdict(list)
    for a, s in hist.items():
        for d, v in s.items():
            months[d[:7]].append((d, int(a), v))
    os.makedirs(HIST, exist_ok=True)
    for m, rs in months.items():
        with open(os.path.join(HIST, m + ".csv"), "w", encoding="utf-8", newline="\n") as f:
            f.write("app_id,date,max_players\n" + "".join(f"{a},{d},{v}\n" for d, a, v in sorted(rs)))
    return hist


def write(name, rows):
    with open(os.path.join(OUT, name), "w", encoding="utf-8", newline="\n") as f:
        f.write("[\n" + ",\n".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) for r in rows) + "\n]\n")


def clean(n):
    return re.sub(r"\s+", " ", re.sub("[™®©]", "", n)).strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--census")
    ap.add_argument("--catalogue")
    a = ap.parse_args()
    today = dt.datetime.now(dt.timezone.utc).date().isoformat()
    os.makedirs(OUT, exist_ok=True)

    ccu = census("ccu-daily-top2000.csv", {"app_id", "date", "max_players"}, a.census)
    index = {r["app_id"]: r for r in census("games-index.csv", {"app_id", "name", "release_date", "total_positive", "total_negative"}, a.census)}
    raw = open(a.catalogue, "rb").read() if a.catalogue else get(CATALOGUE)
    cat = [g for g in json.loads(gzip.decompress(raw)) if g.get("steam_appid")]
    del raw
    print(f"catalogue: {len(cat):,} games")

    def reviews(app, g):
        """(positive %, total) from whichever source has seen more reviews."""
        r, best = index.get(app), (None, 0)
        if r:
            p, n = int(r["total_positive"] or 0), int(r["total_negative"] or 0)
            if p + n:
                best = (round(100 * p / (p + n)), p + n)
        if g and g.get("steam_reviews_percent") is not None and (g.get("steam_reviews_count") or 0) > best[1]:
            best = (g["steam_reviews_percent"], g["steam_reviews_count"])
        return best

    # --- most played -------------------------------------------------------
    hist = merge_history(ccu, today)
    meta = {str(g["steam_appid"]): g for g in cat}
    live = {r["app_id"] for r in ccu} & set(index)
    live -= {i for i in live if set((meta.get(i) or {}).get("tags") or []) & EXPLICIT_TAGS}
    last = max(d for i in live for d in hist[i])
    first = max(min(d for i in live for d in hist[i]), (dt.date.fromisoformat(last) - dt.timedelta(KEEP_DAYS - 1)).isoformat())
    n = (dt.date.fromisoformat(last) - dt.date.fromisoformat(first)).days + 1
    days = [(dt.date.fromisoformat(first) + dt.timedelta(i)).isoformat() for i in range(n)]

    def avg(i, k):
        v = [hist[i][d] for d in days[-k:] if d in hist[i]]
        return sum(v) / len(v) if v else 0

    keep = set()
    for k in (1, 7, 30):
        keep |= set(sorted(live, key=lambda i: (-avg(i, k), int(i)))[:TOP])
    rows = []
    for i in sorted(keep, key=lambda i: (-avg(i, 7), int(i))):
        r, (pos, rev) = index[i], reviews(i, meta.get(i))
        rows.append([int(i), clean((meta.get(i) or r)["name"]), category(i, meta.get(i)), r["release_date"], int(r.get("is_free") == "true"),
                     pos, rev, [hist[i].get(d) for d in days]])
    if len(rows) < TOP:
        raise SystemExit(f"Only {len(rows)} games, keeping the old data")

    # --- new releases ------------------------------------------------------
    rel = [g for g in cat if g.get("release_precision") == "day" and (g.get("release_date") or "9") < today]
    end = max(g["release_date"] for g in rel)
    start = {w: (dt.date.fromisoformat(end) - dt.timedelta(w - 1)).isoformat() for w in NEW_WINDOWS}
    rel = [g for g in rel if g["release_date"] >= start[max(NEW_WINDOWS)]
           and not set(g.get("tags") or []) & EXPLICIT_TAGS and not EXPLICIT.search(g["name"] + " " + plain(g.get("description")))]
    counts, new, keepnew = {w: collections.Counter() for w in NEW_WINDOWS}, {}, set()
    tagged, by_tag = {}, {w: collections.defaultdict(collections.Counter) for w in NEW_WINDOWS}
    for g in rel:
        i = str(g["steam_appid"])
        c, (pos, rev), tagged[i] = category(i, g), reviews(i, g), tags_for(g)
        for w in NEW_WINDOWS:
            if g["release_date"] >= start[w]:
                counts[w][c] += 1
                for t in tagged[i]:
                    by_tag[w][t][c] += 1
        if rev >= MIN_REVIEWS:
            new[i] = [int(i), clean(g["name"]), c, g["release_date"], int(any(x.lower() == "free to play" for x in g.get("genres") or [])), pos, rev]
    for w in NEW_WINDOWS:
        keepnew |= set(sorted((i for i in new if new[i][3] >= start[w]), key=lambda i: (-new[i][6], int(i)))[:TOP])
    write("games.json", rows)
    write("new.json", [new[i] for i in sorted(keepnew, key=lambda i: (-new[i][6], int(i)))])

    # --- searchable tags: names, then each shown game's tags as positions in that list -------------
    for i in keep:
        tagged.setdefault(i, tags_for(meta.get(i)))
    shown = sorted(keep | keepnew, key=int)
    names = sorted({t for i in shown for t in tagged[i]} | {t for w in by_tag.values() for t in w}, key=str.lower)
    at, cats = {t: k for k, t in enumerate(names)}, sorted({c for w in counts.values() for c in w})
    with open(os.path.join(OUT, "tags.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump({"tags": names, "cats": cats, "games": {i: [at[t] for t in tagged[i]] for i in shown},
                   "released": {str(w): {at[t]: {cats.index(c): n for c, n in sorted(v.items())} for t, v in sorted(by_tag[w].items())} for w in NEW_WINDOWS}},
                  f, ensure_ascii=False, separators=(",", ":"))
    json.dump({"first": first, "last": last, "days": n, "newEnd": end,
               "windows": {str(w): {"start": start[w], "counts": dict(counts[w].most_common())} for w in NEW_WINDOWS}},
              open(os.path.join(OUT, "meta.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"most played: {len(rows)} games, {first} to {last}. new: {len(keepnew)} shown,",
          {w: sum(c.values()) for w, c in counts.items()}, "released to", end)


if __name__ == "__main__":
    main()
