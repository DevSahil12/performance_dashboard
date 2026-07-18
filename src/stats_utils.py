import numpy as np
import pandas as pd
from scipy import stats
import statsmodels.api as sm
import statsmodels.formula.api as smf


def wilson_ci(successes: int, n: int, alpha=0.05):
    """Wilson score interval -- safe for proportions near 0 or 1 and small n,
    unlike the naive normal-approximation interval."""
    if n == 0:
        return (np.nan, np.nan)
    p = successes / n
    z = stats.norm.ppf(1 - alpha / 2)
    denom = 1 + z**2 / n
    centre = p + z**2 / (2 * n)
    adj = z * np.sqrt((p * (1 - p) + z**2 / (4 * n)) / n)
    lo = (centre - adj) / denom
    hi = (centre + adj) / denom
    return (max(0, lo), min(1, hi))


def two_proportion_ztest(s1, n1, s2, n2):
    """Standard two-proportion z-test. Returns (z, p_value, diff, diff_ci)."""
    p1, p2 = s1 / n1, s2 / n2
    p_pool = (s1 + s2) / (n1 + n2)
    se_pool = np.sqrt(p_pool * (1 - p_pool) * (1 / n1 + 1 / n2))
    z = (p1 - p2) / se_pool if se_pool > 0 else 0
    p_val = 2 * (1 - stats.norm.cdf(abs(z)))
    se_diff = np.sqrt(p1 * (1 - p1) / n1 + p2 * (1 - p2) / n2)
    diff = p1 - p2
    ci = (diff - 1.96 * se_diff, diff + 1.96 * se_diff)
    return z, p_val, diff, ci


def srm_chi_square(counts: dict, expected_ratio: dict):
    """Sample-ratio mismatch check. counts={'A':n,'B':n}, expected_ratio e.g. {'A':0.5,'B':0.5}."""
    total = sum(counts.values())
    obs = np.array(list(counts.values()))
    exp = np.array([expected_ratio[k] * total for k in counts.keys()])
    chi2, p = stats.chisquare(obs, exp)
    return chi2, p, p < 0.01  # SRM flag threshold


def naive_correlation(df: pd.DataFrame, latency_col="api_latency_ms", outcome_col="converted"):
    """UNADJUSTED point-biserial correlation -- deliberately naive, used to
    demonstrate the correlation-vs-causation pitfall before the controlled model."""
    d = df.dropna(subset=[latency_col, outcome_col])
    r, p = stats.pointbiserialr(d[outcome_col], d[latency_col])
    return r, p, len(d)


def controlled_logit(df: pd.DataFrame):
    """Logistic regression: converted ~ latency + error + device_tier + network_tier.
    This is the CONTROLLED estimate -- device_tier and network_tier are the
    known confounders (they affect both latency and conversion), so including
    them separates the true latency effect from "poorer users on worse phones"."""
    d = df.dropna(subset=["api_latency_ms", "converted", "device_tier", "network_tier"]).copy()
    d["latency_100ms"] = d["api_latency_ms"] / 100
    model = smf.logit(
        "converted ~ latency_100ms + error_occurred + C(device_tier) + C(network_tier)",
        data=d,
    ).fit(disp=0)
    return model, d


def predicted_conversion_at(model, latency_100ms, error=0, device="mid_tier", network="4g"):
    """Predict conversion probability at a specific latency, holding segment fixed."""
    row = pd.DataFrame({
        "latency_100ms": [latency_100ms],
        "error_occurred": [error],
        "device_tier": [device],
        "network_tier": [network],
    })
    return model.predict(row).iloc[0]


def bootstrap_ci_mean(values: np.ndarray, n_boot=2000, alpha=0.05, seed=42):
    rng = np.random.default_rng(seed)
    values = values[~np.isnan(values)]
    if len(values) == 0:
        return (np.nan, np.nan)
    boots = [rng.choice(values, size=len(values), replace=True).mean() for _ in range(n_boot)]
    lo, hi = np.percentile(boots, [100 * alpha / 2, 100 * (1 - alpha / 2)])
    return lo, hi
