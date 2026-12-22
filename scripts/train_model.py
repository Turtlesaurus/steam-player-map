"""Rebuild model.json, the classifier that sorts new games with no player tags.

    pip install scikit-learn
    python scripts/train_model.py steamdb.min.json.gz

It learns from games that do have tags: description + store genres -> tag-based category.
Tested on games released since June 2024, it matched the tag-based category 62% of the time
and one of a game's top three categories 86% of the time.
"""
import gzip, json, os, re, sys

import numpy as np
from sklearn.feature_extraction.text import CountVectorizer, TfidfTransformer
from sklearn.svm import LinearSVC

from categories import HERE, STORE_GENRES, from_tags, plain


def words(g):
    t = " ".join("gzz" + re.sub(r"\W", "", x).lower() for x in g["genres"] or [] if x in STORE_GENRES)
    return " ".join(re.findall(r"[a-z0-9]+", f"{t} {g['name']} {g['name']} {plain(g['description'])[:2500]}".lower()))


games = [g for g in json.load(gzip.open(sys.argv[1])) if g.get("steam_appid") and len(g.get("tags") or []) >= 8 and len(plain(g.get("description"))) > 80]
pairs = [(words(g), from_tags(g["tags"], [])) for g in games]
pairs = [p for p in pairs if p[1]]
x, y = [p[0] for p in pairs], np.array([p[1] for p in pairs])
vec = CountVectorizer(binary=True, min_df=25, max_features=14000, ngram_range=(1, 2), token_pattern=r"\S+")
tfidf = TfidfTransformer()
m = LinearSVC(C=0.08).fit(tfidf.fit_transform(vec.fit_transform(x)), y)
keep = np.abs(m.coef_ * tfidf.idf_).max(0) > 0.18
out = {"classes": list(m.classes_), "bias": [round(float(b), 3) for b in m.intercept_],
       "w": {t: [round(float(tfidf.idf_[j]), 3)] + [int(round(float(c) * 1000)) for c in m.coef_[:, j]]
             for j, t in enumerate(vec.get_feature_names_out()) if keep[j]}}
json.dump(out, open(os.path.join(HERE, "model.json"), "w", encoding="utf-8"), separators=(",", ":"), ensure_ascii=False)
print(f"{len(pairs):,} games, {keep.sum():,} terms")
