"""Likelihood-ratio engine + jackknife (SHAP-style) locus importance.

Match probability `p` for a query haplotype within a population stratum is the
fraction of reference records that match the query at all queried loci, with a
conservative 1/(2N) minimum-frequency floor (N = stratum size). LR = 1/p.

Per-locus importance is computed by jackknife: drop one locus, recompute the LR,
and report the change. A locus that, when removed, sharply lowers the LR was
contributing strongly to the rarity (and hence the strength) of the match.
"""

from __future__ import annotations

from sqlmodel import Session, select

from app.models.population import HaplotypeRecord


def load_stratum(
    session: Session,
    region: list[str] | None = None,
    language_group: list[str] | None = None,
) -> list[dict]:
    """Return the allele dicts of all reference records in the chosen stratum."""
    stmt = select(HaplotypeRecord)
    if region:
        stmt = stmt.where(HaplotypeRecord.region.in_(region))  # type: ignore[attr-defined]
    if language_group:
        stmt = stmt.where(HaplotypeRecord.language_group.in_(language_group))  # type: ignore[attr-defined]
    return [r.alleles for r in session.exec(stmt).all()]


def _norm(value) -> str:
    """Normalise an allele value for comparison (handles 11 vs '11' vs 11.0)."""
    try:
        f = float(value)
        return str(int(f)) if f.is_integer() else str(f)
    except (TypeError, ValueError):
        return str(value)


def count_matches(stratum: list[dict], haplotype: dict, exclude: str | None = None) -> int:
    """Records matching the query at every queried locus (optionally dropping one)."""
    loci = [loc for loc in haplotype if loc != exclude]
    if not loci:
        return len(stratum)
    matches = 0
    for rec in stratum:
        if all(_norm(rec.get(loc)) == _norm(haplotype[loc]) for loc in loci):
            matches += 1
    return matches


def _lr_from(
    stratum: list[dict], haplotype: dict, exclude: str | None = None
) -> tuple[float, float]:
    n = len(stratum)
    if n == 0:
        return 0.0, 0.0
    m = count_matches(stratum, haplotype, exclude=exclude)
    p = m / n
    floor = 1.0 / (2 * n)
    p = max(p, floor)
    return 1.0 / p, p


def compute_lr(
    session: Session,
    haplotype: dict,
    region: list[str] | None = None,
    language_group: list[str] | None = None,
) -> dict:
    """Return {lr, population_frequency, n_matches, stratum_size, shap_values}."""
    stratum = load_stratum(session, region, language_group)
    n = len(stratum)
    if n == 0:
        return {
            "lr": 0.0,
            "population_frequency": 0.0,
            "n_matches": 0,
            "stratum_size": 0,
            "shap_values": {},
            "frequency_statement": "No reference records for the selected stratum.",
        }

    lr_full, p_full = _lr_from(stratum, haplotype)
    n_matches = count_matches(stratum, haplotype)

    # Jackknife importance per locus: LR_full - LR_without_locus.
    shap: dict[str, float] = {}
    for locus in haplotype:
        lr_without, _ = _lr_from(stratum, haplotype, exclude=locus)
        shap[locus] = round(lr_full - lr_without, 4)

    one_in = int(round(1.0 / p_full)) if p_full > 0 else 0
    return {
        "lr": round(lr_full, 4),
        "population_frequency": p_full,
        "n_matches": int(n_matches),
        "stratum_size": int(n),
        "shap_values": shap,
        "frequency_statement": f"1 in {one_in:,} individuals in the selected population",
    }


def marginal_frequencies(stratum: list[dict]) -> dict[str, dict[str, float]]:
    """P(allele) at each locus across the stratum — used by mixture deconvolution."""
    counts: dict[str, dict[str, int]] = {}
    totals: dict[str, int] = {}
    for rec in stratum:
        for locus, allele in rec.items():
            key = _norm(allele)
            counts.setdefault(locus, {}).setdefault(key, 0)
            counts[locus][key] += 1
            totals[locus] = totals.get(locus, 0) + 1
    freqs: dict[str, dict[str, float]] = {}
    for locus, allele_counts in counts.items():
        tot = totals[locus] or 1
        freqs[locus] = {a: c / tot for a, c in allele_counts.items()}
    return freqs
