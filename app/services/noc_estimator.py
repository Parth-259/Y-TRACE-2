"""Number-of-Contributors (NOC) estimation.

Two layers:
  1. Maximum-allele-count floor. For haploid single-copy Y-STR loci, the minimum
     number of contributors equals the largest number of distinct alleles seen at
     any single locus.
  2. Bayesian posterior over 1..max_contributors using an occupancy model
     (a closed-form Dirichlet/uniform-multinomial): the probability of observing
     `d` distinct alleles at a locus when `N` haploid contributors each draw one
     allele from `a` roughly-equiprobable alleles is

         P(d | N, a) = C(a, d) * Surj(N, d) / a**N

     where Surj(N, d) is the number of surjections of N items onto d classes.
     The per-locus likelihoods multiply; a uniform prior over N is applied; the
     result is normalised to a posterior. MAP estimate is the reported NOC.
"""

from __future__ import annotations

import math


def _surjections(n: int, d: int) -> int:
    """Number of onto functions from an n-set to a d-set (inclusion-exclusion)."""
    return sum((-1) ** j * math.comb(d, j) * (d - j) ** n for j in range(d + 1))


def _occupancy_prob(d: int, n: int, a: int) -> float:
    """P(exactly d distinct alleles | n draws from a equiprobable alleles)."""
    if d < 1 or d > n or d > a:
        return 0.0
    return math.comb(a, d) * _surjections(n, d) / (a**n)


def estimate_noc(
    allele_calls: dict[str, dict],
    max_contributors: int = 5,
    allele_diversity: int = 8,
) -> dict:
    """Return {noc, posterior:[p1..p5], allele_floor, max_alleles}."""
    distinct_counts = [len(set(v["alleles"])) for v in allele_calls.values() if v.get("alleles")]
    if not distinct_counts:
        return {
            "noc": 1,
            "posterior": [1.0] + [0.0] * (max_contributors - 1),
            "allele_floor": 0,
            "max_alleles": 0,
        }

    max_alleles = max(distinct_counts)
    allele_floor = max_alleles  # haploid single-copy floor

    # Log-likelihood per candidate N (uniform prior => add nothing).
    log_likelihoods: list[float] = []
    for n in range(1, max_contributors + 1):
        ll = 0.0
        for d in distinct_counts:
            p = _occupancy_prob(d, n, allele_diversity)
            ll += math.log(p) if p > 0 else -1e9  # impossible (d>N) heavily penalised
        log_likelihoods.append(ll)

    # Softmax to a normalised posterior.
    m = max(log_likelihoods)
    exps = [math.exp(ll - m) for ll in log_likelihoods]
    total = sum(exps) or 1.0
    posterior = [round(e / total, 6) for e in exps]

    noc = max(range(max_contributors), key=lambda i: posterior[i]) + 1
    # Never report fewer contributors than the hard allele floor.
    noc = max(noc, allele_floor)
    return {
        "noc": int(noc),
        "posterior": posterior,
        "allele_floor": int(allele_floor),
        "max_alleles": int(max_alleles),
    }
