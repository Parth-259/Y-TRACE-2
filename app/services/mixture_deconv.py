"""Simplified NOCIt-inspired mixture deconvolution.

Given per-locus allele calls and an NOC estimate, separate the mixture into
contributor profiles. At each locus the observed alleles are assigned to
contributors in descending population-frequency order (a major contributor is
more likely to carry the common allele); contributors beyond the number of
distinct observed alleles are filled with the most frequent observed allele.

Each contributor's profile is scored by the product of its per-locus marginal
frequencies, normalised across contributors into a relative probability. Match
status is decided by checking the profile against the reference database.
"""

from __future__ import annotations

from sqlmodel import Session

from app.services.lr_engine import (
    _norm,
    count_matches,
    load_stratum,
    marginal_frequencies,
)


def deconvolve(session: Session, allele_calls: dict[str, dict], noc: int) -> list[dict]:
    """Return a list of contributor dicts with profile, probability, match_status."""
    if noc < 1:
        noc = 1
    stratum = load_stratum(session)
    freqs = marginal_frequencies(stratum)
    loci = list(allele_calls.keys())

    # Build one profile per contributor.
    profiles: list[dict[str, int]] = [{} for _ in range(noc)]
    for locus in loci:
        observed = sorted(set(allele_calls[locus]["alleles"]))
        locus_freqs = freqs.get(locus, {})
        ranked = sorted(observed, key=lambda a: locus_freqs.get(_norm(a), 0.0), reverse=True)
        for i in range(noc):
            profiles[i][locus] = ranked[i] if i < len(ranked) else ranked[0]

    # Relative probability of each contributor profile.
    raw_scores: list[float] = []
    for profile in profiles:
        score = 1.0
        for locus, allele in profile.items():
            score *= max(freqs.get(locus, {}).get(_norm(allele), 1e-4), 1e-4)
        raw_scores.append(score)
    total = sum(raw_scores) or 1.0

    results: list[dict] = []
    for i, profile in enumerate(profiles):
        prob = raw_scores[i] / total
        exact = count_matches(stratum, profile)
        partial = _best_partial_fraction(stratum, profile)
        if exact > 0:
            status = "Matched"
        elif partial >= 0.7:
            status = "Partial"
        else:
            status = "Unknown"
        results.append(
            {
                "contributor_id": i + 1,
                "label": "Major" if i == 0 else ("Minor" if i == 1 else f"Contributor {i + 1}"),
                "allele_profile": {k: int(v) for k, v in profile.items()},
                "probability": round(prob, 4),
                "match_status": status,
            }
        )
    return results


def _best_partial_fraction(stratum: list[dict], profile: dict) -> float:
    """Highest fraction of loci that any single reference record matches."""
    if not profile:
        return 0.0
    loci = list(profile.keys())
    best = 0
    for rec in stratum:
        hits = sum(1 for loc in loci if _norm(rec.get(loc)) == _norm(profile[loc]))
        best = max(best, hits)
    return best / len(loci)
