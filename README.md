# Steam player map

A Finviz-style map of Steam: the 1,000 most-played games by category, and what's newly released.
It's a static site in `site/`, with no build step or server. A GitHub Action refreshes the data every day.

## Put it online

1. Make the repo public. GitHub Pages needs that on a free plan.
2. Go to **Settings > Pages** and set **Source** to **GitHub Actions**.
3. Go to **Actions > Update data and publish > Run workflow**.

The site then updates itself every day at about 11:23 UTC.

## Run it locally

    python scripts/update.py          # downloads about 75 MB, needs about 3 GB of memory
    python -m http.server -d site     # then open http://localhost:8000

## Change things

| To change | Edit |
|---|---|
| A game in the wrong category | `scripts/overrides.json` (Steam app id: category) |
| How tags map to categories | `scripts/categories.py` |
| Tile sizing or the one-quarter cap | `weight` and `CAP` in `site/index.html` |
| New-release windows, review minimum, explicit-game filter | top of `scripts/update.py` |
| Searchable tags, spellings and what counts as a mention | `scripts/tags.py`, `scripts/text_tags.json` |
| What Trends measures, tag groups and tags it leaves out | `scripts/trends.py` |
| The link preview image (1200 x 630, no dates so it doesn't go stale) | `site/preview.png` |
| How Steam is asked for tags and reviews | `scripts/steam.py` |
| The classifier for games with too few tags | `scripts/train_model.py` |

## Links

Everything after `#` describes a view, so any view can be shared:

| Link | Shows |
|---|---|
| `#top-week-tag-roguelike` | Most played, last week, tagged Roguelike |
| `#new-90-in-horror` | Horror games released in the last 90 days |
| `#top-month-review-list` | Top 1,000 for the month as a list, by review score |
| `#trends-theme` | Demand and supply for theme tags |
| `#trends-genre-table-open` | Possible openings, as a table |
| `#trends-genre-about-roguelike` | One tag's demand, supply and reception |
| `#trends-genre-about-cozy--horror` | A mix of two or three tags, joined by `--` |
| `#top-week-game-730` | One game's details, by Steam app id |

If you rename the repo or add your own domain, update the `canonical` and `og:` addresses at the top of `site/index.html`.

## Data

- **Tags, reviews and release dates:** Steam's public store API, asked again every day for everything released in the past year plus the 2,000 most-played games. New games' tags fill in as players and developers add them. If Steam is down, the last answers are reused.
- **Player counts:** [The Game Census](https://thegamecensus.com/data), CC BY 4.0. Credit is required and is in the page footer.
- **The list of games and their descriptions:** [Game Gauntlets catalogue](https://github.com/leinstay/steamdb), published under GPL-3.0. Read its terms before charging for this site.
- `history/` keeps every day of player counts, so games that drop off the list keep their past. The year view turns on by itself after 395 days of data.

Not affiliated with Valve or Steam.
