"""Pure-Python statistics.

No numpy. Everything here runs on a stdlib interpreter, which matters because
this tool is meant to be droppable onto a box with nothing installed and still
work. Functions are written to be total: they return a defined value for empty
or degenerate input rather than raising, because a screener that dies on a
ticker with three data points is useless in production.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence

# A standard-normal scale factor. MAD * 1.4826 estimates sigma for Gaussian
# data, which lets robust z-scores be read on the same scale as ordinary ones.
_MAD_TO_SIGMA = 1.4826

# Anything below this counts as zero dispersion. A constant series does not sum
# to exactly its own mean in binary floating point, so an exact `== 0` check
# lets a residual of ~1e-18 through and produces a Sharpe ratio of 1e16.
_EPS = 1e-12


def mean(xs: Sequence[float]) -> float:
    if not xs:
        return 0.0
    return sum(xs) / len(xs)


def median(xs: Sequence[float]) -> float:
    if not xs:
        return 0.0
    s = sorted(xs)
    n = len(s)
    mid = n // 2
    if n % 2:
        return s[mid]
    return (s[mid - 1] + s[mid]) / 2.0


def stdev(xs: Sequence[float], ddof: int = 1) -> float:
    n = len(xs)
    if n - ddof <= 0:
        return 0.0
    mu = mean(xs)
    return math.sqrt(sum((x - mu) ** 2 for x in xs) / (n - ddof))


def mad(xs: Sequence[float]) -> float:
    """Median absolute deviation, scaled to be comparable to a standard deviation."""
    if not xs:
        return 0.0
    med = median(xs)
    return median([abs(x - med) for x in xs]) * _MAD_TO_SIGMA


def zscore(x: float, xs: Sequence[float]) -> float:
    sd = stdev(xs)
    if sd <= _EPS:
        return 0.0
    return (x - mean(xs)) / sd


def robust_z(x: float, xs: Sequence[float]) -> float:
    """Z-score built on median/MAD instead of mean/stdev.

    Mention counts are violently fat-tailed: one prior meme spike in the
    baseline window inflates the standard deviation enough to hide the next
    one. The median and MAD ignore that outlier, so today's spike still reads
    as a spike.
    """
    if not xs:
        return 0.0
    scale = mad(xs)
    if scale <= _EPS:
        # Degenerate baseline (e.g. a ticker that is always mentioned exactly
        # zero times). Any positive observation is meaningful, but the z-score
        # is undefined, so fall back to a bounded surprise measure.
        med = median(xs)
        return 0.0 if x == med else math.copysign(min(abs(x - med), 10.0), x - med)
    return (x - median(xs)) / scale


def ewma(xs: Sequence[float], halflife: float) -> float:
    """Exponentially weighted mean, most recent element weighted highest."""
    if not xs:
        return 0.0
    if halflife <= 0:
        return xs[-1]
    decay = 0.5 ** (1.0 / halflife)
    num = 0.0
    den = 0.0
    # Walk backwards so index 0 of the weight sequence is the newest point.
    for age, x in enumerate(reversed(xs)):
        w = decay ** age
        num += w * x
        den += w
    return num / den if den else 0.0


def slope(ys: Sequence[float], xs: Sequence[float] | None = None) -> float:
    """OLS slope of ys against xs (defaults to 0,1,2,... i.e. per-period drift)."""
    n = len(ys)
    if n < 2:
        return 0.0
    if xs is None:
        xs = list(range(n))
    mx, my = mean(xs), mean(ys)
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys, strict=True))
    den = sum((x - mx) ** 2 for x in xs)
    if den == 0.0:
        return 0.0
    return num / den


def pct_change(a: float, b: float) -> float:
    """Fractional change from a to b. Returns 0 when the base is non-positive."""
    if a <= 0:
        return 0.0
    return (b - a) / a


def clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


def winsorize(xs: Sequence[float], limit: float = 0.05) -> list[float]:
    """Clip the extreme `limit` fraction of each tail to the surviving bound."""
    n = len(xs)
    if n < 3 or limit <= 0:
        return list(xs)
    s = sorted(xs)
    # k elements are clipped off each tail, so the surviving bounds are the
    # k-th value from each end — not the (k-1)-th, which would clip nothing.
    k = min(max(1, int(n * limit)), (n - 1) // 2)
    lo, hi = s[k], s[n - 1 - k]
    return [clamp(x, lo, hi) for x in xs]


def ranks(xs: Sequence[float]) -> list[float]:
    """Ordinal ranks, 0-based, with ties averaged."""
    n = len(xs)
    if n == 0:
        return []
    order = sorted(range(n), key=lambda i: xs[i])
    out = [0.0] * n
    i = 0
    while i < n:
        j = i
        while j + 1 < n and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        avg = (i + j) / 2.0
        for k in range(i, j + 1):
            out[order[k]] = avg
        i = j + 1
    return out


def rank_normalize(xs: Sequence[float]) -> list[float]:
    """Map values onto [0, 1] by rank.

    Every feature in the scoring model goes through this. Raw feature values
    live on wildly different scales (a z-score of 8, a ratio of 0.03, a count
    of 400) and blending them directly would let whichever feature happens to
    have the widest units dominate the composite. Ranking makes the weights in
    the config mean what they say.
    """
    n = len(xs)
    if n == 0:
        return []
    if n == 1:
        return [0.5]
    r = ranks(xs)
    return [v / (n - 1) for v in r]


def spearman(a: Sequence[float], b: Sequence[float]) -> float:
    """Rank correlation. This is the information coefficient in the backtest."""
    if len(a) != len(b) or len(a) < 3:
        return 0.0
    ra, rb = ranks(a), ranks(b)
    ma, mb = mean(ra), mean(rb)
    num = sum((x - ma) * (y - mb) for x, y in zip(ra, rb, strict=True))
    da = math.sqrt(sum((x - ma) ** 2 for x in ra))
    db = math.sqrt(sum((y - mb) ** 2 for y in rb))
    if da == 0.0 or db == 0.0:
        return 0.0
    return num / (da * db)


def percentile(xs: Sequence[float], q: float) -> float:
    """Linear-interpolated percentile; q in [0, 1]."""
    if not xs:
        return 0.0
    s = sorted(xs)
    if len(s) == 1:
        return s[0]
    pos = clamp(q, 0.0, 1.0) * (len(s) - 1)
    lo = int(math.floor(pos))
    hi = int(math.ceil(pos))
    if lo == hi:
        return s[lo]
    return s[lo] + (s[hi] - s[lo]) * (pos - lo)


def herfindahl(counts: Iterable[float]) -> float:
    """Concentration index on [0, 1]. 1 = everything in one bucket.

    Used two ways: across subreddits (low = the name is spreading, which is the
    good kind of attention) and across authors (high = a handful of accounts are
    doing all the talking, which is the bad kind).
    """
    vals = [c for c in counts if c > 0]
    total = sum(vals)
    if total <= 0:
        return 1.0
    return sum((c / total) ** 2 for c in vals)


def entropy_norm(counts: Iterable[float]) -> float:
    """Shannon entropy normalized to [0, 1]. The inverse view of herfindahl."""
    vals = [c for c in counts if c > 0]
    total = sum(vals)
    if total <= 0 or len(vals) < 2:
        return 0.0
    h = -sum((c / total) * math.log(c / total) for c in vals)
    return h / math.log(len(vals))


def sharpe(returns: Sequence[float], periods_per_year: int = 252) -> float:
    """Annualized Sharpe of a return series, risk-free assumed zero."""
    if len(returns) < 2:
        return 0.0
    sd = stdev(returns)
    if sd <= _EPS:
        return 0.0
    return (mean(returns) / sd) * math.sqrt(periods_per_year)


def max_drawdown(equity: Sequence[float]) -> float:
    """Largest peak-to-trough fraction of an equity curve. Returned positive."""
    if not equity:
        return 0.0
    peak = equity[0]
    worst = 0.0
    for v in equity:
        peak = max(peak, v)
        if peak > 0:
            worst = max(worst, (peak - v) / peak)
    return worst


def t_stat(xs: Sequence[float]) -> float:
    """One-sample t-statistic against zero. Guards against small-n false wins."""
    n = len(xs)
    if n < 2:
        return 0.0
    sd = stdev(xs)
    if sd <= _EPS:
        return 0.0
    return mean(xs) / (sd / math.sqrt(n))
