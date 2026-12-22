"""Ask Steam's public store API for the current tags and reviews of many games at once.

New games gain tags and reviews daily, so everything is asked again on every run. Answers are kept in
cache/steam.json (saved between runs by the workflow), so a bad day at Steam falls back to the last good ones.
"""
import datetime as dt, json, os, time, urllib.error, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, "cache", "steam.json")
API = "https://api.steampowered.com/IStoreBrowseService/GetItems/v1/?input_json="
NAMES = "https://store.steampowered.com/tagdata/populartags/english"
BATCH, PAUSE, TRIES, GIVE_UP = 100, 0.4, 4, 5


def day(t):
    return dt.datetime.fromtimestamp(t, dt.timezone.utc).date().isoformat() if t else None


def ask(url):
    for n in range(TRIES):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "steam-player-map (daily build)"}), timeout=60) as r:
                return json.loads(r.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, ValueError, OSError) as e:
            err = e
            if n < TRIES - 1:
                time.sleep(60 if getattr(e, "code", 0) == 429 else 5 * (n + 1))
    raise RuntimeError(err)


def fetch(ids, offline=False):
    """{app id: {"tags": [names, most voted first], "pos": %, "rev": count, "type": n, "adult": bool, "soon": bool, "date": released, "first": earlier early-access or original date, if any}}"""
    try:
        known = json.load(open(CACHE, encoding="utf-8"))
    except (OSError, ValueError):
        known = {}
    if offline:
        return known
    ids, got, bad = sorted({int(i) for i in ids}), 0, 0
    try:
        names = {t["tagid"]: t["name"].strip() for t in ask(NAMES)}
        for k in range(0, len(ids), BATCH):
            q = {"ids": [{"appid": i} for i in ids[k:k + BATCH]], "context": {"language": "english", "country_code": "US"},
                 "data_request": {"include_tag_count": 20, "include_reviews": True, "include_release": True}}
            try:
                items = ask(API + urllib.parse.quote(json.dumps(q, separators=(",", ":"))))["response"].get("store_items", [])
                bad = 0
            except (RuntimeError, KeyError) as e:
                bad += 1
                print(f"steam: batch at {k} failed: {e}")
                if bad >= GIVE_UP:
                    raise RuntimeError("too many failures in a row")
                continue
            for g in items:
                if g.get("success") != 1 or "appid" not in g:
                    continue
                s = (g.get("reviews") or {}).get("summary_filtered") or {}
                rel = g.get("release") or {}
                tags = sorted(g.get("tags") or [], key=lambda t: -t.get("weight", 0))
                known[str(g["appid"])] = {"tags": [names[t["tagid"]] for t in tags if t["tagid"] in names], "pos": s.get("percent_positive", 0),
                    "rev": s.get("review_count", 0), "type": g.get("type", 0), "adult": 3 in (g.get("content_descriptorids") or []),
                    "soon": bool(rel.get("is_coming_soon")), "date": day(rel.get("steam_release_date")),
                    "first": day(rel.get("original_steam_release_date") or rel.get("original_release_date"))}
                got += 1
            time.sleep(PAUSE)
    except RuntimeError as e:
        print(f"steam: stopped early, using earlier answers for the rest: {e}")
    print(f"steam: {got:,} of {len(ids):,} games answered")
    os.makedirs(os.path.dirname(CACHE), exist_ok=True)
    want = {str(i) for i in ids}
    known = {i: v for i, v in known.items() if i in want}
    json.dump(known, open(CACHE, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    return known
