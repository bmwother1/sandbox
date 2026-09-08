# scout

A social-momentum equity screener. It reads public discussion (Reddit and
friends), works out which tickers are being talked about *unusually* — not
merely a lot — and then puts every one of those names through a quantitative
filter stack before it will show them to you.

```sh
python3 -m scout demo        # full pipeline on generated data, no network, no keys
```

## Read this before anything else

Retail-sentiment alpha is real, thin, and decays fast. Whatever edge exists
lives in two places:

- **Detection speed** — catching mention acceleration in the first hours,
  before the name is obvious.
- **Filtering** — most attention spikes are bots, brigades, or names that
  already ran. Separating those from the rest is most of the work, and it is
  where this tool spends most of its code.

This project will not make you a hedge fund. What it will do is give you a
systematic, measurable, and honestly-evaluated version of a process that people
usually run on vibes. It ships with a backtester specifically so you can find
out whether it works for you rather than taking anyone's word for it — mine
included.

Nothing here is investment advice.

## What makes it different from a mention counter

A naive version of this ranks tickers by how often they appear. That fails in
four ways, and each has a specific countermeasure:

| Failure | What actually happens | Countermeasure |
|---|---|---|
| English words | `IT`, `ALL`, `ONE`, `OPEN`, `CEO` top every list | Per-symbol ambiguity handling with confidence scoring — a bare ambiguous symbol needs financial context or option syntax nearby |
| Mega caps | NVDA and TSLA are always the most-mentioned names | Every attention feature is a *surprise* measure against that symbol's own trailing baseline, not a level |
| Bot pumps | A few dollars of accounts manufacture a spike | Author concentration, new-account ratio, near-duplicate text detection, venue concentration — blended into a spam score that gates |
| Already ran | Attention peaks *because* the move happened | Explicit lateness penalty on 20-day and 5-day momentum, plus attention deceleration |

The one methodological point worth stating plainly: **the trailing baseline
excludes the window being tested.** If it did not, a growing spike would inflate
the very standard it is measured against, and the z-score would quietly decay
toward nothing exactly when it mattered. There is a test asserting this.

## Install

```sh
git clone <this repo> && cd scout
pip install -e .        # optional; `python3 -m scout` works without installing
```

Python 3.11+. No dependencies.

## Use

```sh
scout demo                       # offline, generated data — start here
scout ingest                     # pull documents into the local store
scout scan                       # ingest, score, rank
scout scan --explain 3           # full attribution for the top three
scout scan --size                # also size a book from the results
scout scan --html report.html    # write a shareable report
scout backtest --simulate        # validate the machinery on known signal
scout backtest                   # evaluate the scores THIS install produced
scout config --write config.json # dump every threshold to edit
```

### Reddit credentials

Anonymous access works but is throttled hard. For real use, create a "script"
app at <https://www.reddit.com/prefs/apps> and set:

```sh
export REDDIT_CLIENT_ID=...
export REDDIT_CLIENT_SECRET=...
export SCOUT_USER_AGENT="scout/1.0 by /u/yourname"
```

That moves you to ~100 requests/minute.

### The store is the point

The mention baseline can only be built by running repeatedly over time. A
single `scan` on a cold database can compare tickers against each other but not
against their own history, which is the comparison that carries the signal. Run
it on a schedule:

```sh
*/20 * * * * cd /path/to/scout && /usr/bin/python3 -m scout scan --json >> scans.jsonl
```

After a few weeks, `scout backtest` has something real to evaluate.

## How a name is scored

Four categories, rank-normalized cross-sectionally and blended. Ranking first is
deliberate: raw features live on incompatible scales, and blending them directly
hands control of the model to whichever feature has the fattest tail that day.

- **Attention (38%)** — robust z-score of the recent mention rate against the
  symbol's own three-week baseline; velocity; acceleration; novelty (how unusual
  it is for this name to be discussed at all).
- **Crowd quality (15%)** — author dispersion, cross-community breadth, share of
  mentions carrying an actual opinion, inverse spam score.
- **Confirmation (27%)** — relative volume, volume z-score, where the close sits
  in the day's range, position against the 20-day average, one-day move.
- **Setup (20%)** — Amihud illiquidity (thin names move on modest flow),
  range compression, short interest, distance from the 52-week high.

Then hard gates (price, dollar volume, mention floor, distinct authors, spam
ceiling, market cap, maximum prior run) and multiplicative penalties (lateness,
spam, uninformed chatter, negative crowd stance).

Every score decomposes. `scout scan --explain 3` prints each feature's
percentile, each penalty applied, and the raw values behind them — a score you
cannot decompose is one you cannot debug or sensibly override.

## Sentiment, specifically

Off-the-shelf sentiment models are wrong on this corpus. "Puts" reads as
neutral, "bagholder" is unknown, and profanity reads as negative when in this
register it is usually intensifying. So the module scores two things:

- `polarity` — affective tone
- `stance` — directional view, derived mainly from *position* language

They disagree usefully. *"This company is garbage but I'm long calls into
earnings"* scores polarity −0.77, stance +0.83. Stance feeds the model; the
spread between them across a crowd measures disagreement, which is itself
informative.

## Measuring it

`scout backtest` reports, per horizon: information coefficient (rank
correlation of score with forward return), quintile bucket returns, hit rate,
t-statistic, and top-minus-bottom spread. It applies a configurable slippage
charge (60bps default) because these are small, thinly traded names and
frictionless backtests on them are fiction.

Two things it deliberately does *not* do: measure entry at anything better than
the signal day's close, or hide the sample size. Monotonic quintiles on a few
hundred observations are suggestive; a single top-bucket number is not.

On generated worlds (`scout backtest --simulate`) the machinery recovers the
planted signal — IC around +0.22 to +0.30 at five to ten sessions, with
monotonic quintiles. **That measures the plumbing, not live edge.** The signal
was planted by the generator. It is a floor: a model that cannot find signal
known to exist will certainly not find signal that might not.

## The simulator

`scout/simulation.py` builds a seeded world where every ticker gets an archetype
that drives both its mention process and its price path:

- `runner` — organic mention ramp that *precedes* a real move (the target)
- `pump` — bot cluster, duplicate text, new accounts, round-trip price
- `faded` — already up big, attention arriving late
- `perennial` — always heavily mentioned regardless (the mega-cap control)
- `quiet` — background

Bars extend past "now", and the fixture market-data provider refuses to serve
any bar the screener could not have seen. That point-in-time discipline is what
makes the backtest honest, and there is a test asserting the future never leaks.

## Layout

```
scout/
  cli.py            command line
  screen.py         orchestration: ingest -> extract -> enrich -> score
  pipeline.py       documents -> weighted mentions
  features.py       mentions + bars -> model inputs
  scoring.py        gates, rank-blend, penalties, attribution
  risk.py           stop-based sizing, liquidity and concentration caps
  backtest.py       IC, quintiles, hit rate, t-stats
  simulation.py     seeded synthetic world with ground truth
  store.py          SQLite persistence (the baseline lives here)
  universe.py       tradable symbols + the words that masquerade as them
  config.py         every threshold, in one place
  report.py         terminal / JSON / HTML
  nlp/              ticker extraction, finance sentiment, spam detection
  market/           market-data providers (Yahoo, extensible)
  sources/          Reddit and the source protocol
  util/             stats, HTTP with rate limiting and caching
```

## Extending it

- **A bigger universe.** The bundled list is a curated liquid subset. Point
  `universe_csv` at a full exchange listing (Nasdaq Trader's files, a broker
  export) and the scanner picks up genuinely obscure small caps — which is
  where most of the upside in this strategy lives.
- **More sources.** Implement `fetch(limit) -> Iterable[Document]` and add it to
  the source list. Stocktwits, Discord exports, and X all fit the same shape.
- **A real market feed.** `YahooMarketData` uses a public, undocumented endpoint
  that gets rearranged without notice. Put a paid feed behind the same
  `MarketData` protocol for anything you actually trade.
- **Short-interest data.** The squeeze module is weak without it. Ortex or
  similar behind `Quote.short_percent_float` would improve the setup category
  materially.

## Tests

```sh
python3 -m unittest discover -s tests -t . -v
```

117 tests. The integration suite runs the whole pipeline against seeded worlds
and asserts on ground truth: planted runners reach the top, bot pumps never do,
already-extended names get pushed down, mega caps do not win on raw volume, and
the score's information coefficient stays positive.

## Limits, honestly

- Signal quality depends entirely on ingest breadth. Fifteen subreddits at a
  20-minute cadence is a real feed; one subreddit once a day is not.
- The bundled universe misses most true micro caps.
- Without short-interest data the squeeze detection is a proxy at best.
- The backtest assumes you can transact near the close of the signal day. On a
  $2 stock with a 3% spread, you cannot; raise `--slippage` accordingly.
- No intraday bars, so it cannot distinguish a morning spike from a late-day
  fade within the signal session.
