"""Y-STR allele calling from an electropherogram trace.

Input  : CSV text with two columns `base_pair,rfu` (header optional).
Output : {locus: {"alleles": [int|float, ...], "confidence": float}}

Pipeline:
  1. Parse trace -> (bp[], rfu[]) arrays.
  2. scipy.signal.find_peaks with a minimum RFU threshold (default 200).
  3. Map each peak's base-pair position to a locus + allele via the STR ladder.
  4. Stutter filter: a peak one repeat unit (n-1 allele) below a larger parent
     peak, with height < 15% of the parent, is discarded as PCR stutter.
"""

from __future__ import annotations

import io

import numpy as np
from scipy.signal import find_peaks, peak_prominences

# 16 Y-STR loci supported by the platform.
LOCI: list[str] = [
    "DYS390",
    "DYS389I",
    "DYS389II",
    "DYS385a",
    "DYS385b",
    "DYS19",
    "DYS391",
    "DYS392",
    "DYS393",
    "DYS438",
    "DYS439",
    "DYS448",
    "DYS456",
    "DYS458",
    "DYS635",
    "YGATAH4",
]

# Per-locus ladder: each locus occupies a base-pair window. Allele number is
# derived from the distance of a peak from the locus reference position, in
# units of the repeat length. Values are an internally-consistent synthetic
# ladder (real kits use kit-specific bins; the mapping logic is identical).
# ref_bp corresponds to ref_allele; repeat = nucleotides per repeat unit.
_REPEAT = 4
LADDER: dict[str, dict] = {
    "DYS390": {"ref_bp": 100, "ref_allele": 24, "lo": 86, "hi": 122},
    "DYS389I": {"ref_bp": 130, "ref_allele": 13, "lo": 123, "hi": 145},
    "DYS389II": {"ref_bp": 160, "ref_allele": 29, "lo": 146, "hi": 188},
    "DYS385a": {"ref_bp": 200, "ref_allele": 11, "lo": 189, "hi": 211},
    "DYS385b": {"ref_bp": 224, "ref_allele": 14, "lo": 212, "hi": 238},
    "DYS19": {"ref_bp": 252, "ref_allele": 15, "lo": 239, "hi": 269},
    "DYS391": {"ref_bp": 280, "ref_allele": 10, "lo": 270, "hi": 296},
    "DYS392": {"ref_bp": 308, "ref_allele": 11, "lo": 297, "hi": 327},
    "DYS393": {"ref_bp": 336, "ref_allele": 13, "lo": 328, "hi": 354},
    "DYS438": {"ref_bp": 364, "ref_allele": 10, "lo": 355, "hi": 379},
    "DYS439": {"ref_bp": 392, "ref_allele": 12, "lo": 380, "hi": 408},
    "DYS448": {"ref_bp": 424, "ref_allele": 19, "lo": 409, "hi": 449},
    "DYS456": {"ref_bp": 464, "ref_allele": 15, "lo": 450, "hi": 482},
    "DYS458": {"ref_bp": 496, "ref_allele": 17, "lo": 483, "hi": 519},
    "DYS635": {"ref_bp": 532, "ref_allele": 22, "lo": 520, "hi": 560},
    "YGATAH4": {"ref_bp": 572, "ref_allele": 12, "lo": 561, "hi": 590},
}

DEFAULT_RFU_THRESHOLD = 200.0
STUTTER_RATIO = 0.15


def parse_trace(csv_text: str) -> tuple[np.ndarray, np.ndarray]:
    """Parse a `base_pair,rfu` CSV (header optional) into sorted numpy arrays."""
    bp: list[float] = []
    rfu: list[float] = []
    for raw in io.StringIO(csv_text):
        line = raw.strip()
        if not line:
            continue
        parts = line.replace("\t", ",").split(",")
        if len(parts) < 2:
            continue
        try:
            x, y = float(parts[0]), float(parts[1])
        except ValueError:
            continue  # header or junk row
        bp.append(x)
        rfu.append(y)
    if not bp:
        raise ValueError("No numeric (base_pair, rfu) rows found in trace.")
    order = np.argsort(bp)
    return np.asarray(bp)[order], np.asarray(rfu)[order]


def _bp_to_locus_allele(bp_val: float) -> tuple[str, int] | None:
    for locus, cfg in LADDER.items():
        if cfg["lo"] <= bp_val <= cfg["hi"]:
            allele = cfg["ref_allele"] + round((bp_val - cfg["ref_bp"]) / _REPEAT)
            return locus, int(allele)
    return None


def call_alleles(
    csv_text: str,
    rfu_threshold: float = DEFAULT_RFU_THRESHOLD,
    stutter_ratio: float = STUTTER_RATIO,
) -> dict[str, dict]:
    """Detect peaks and return per-locus allele calls with a confidence score."""
    bp, rfu = parse_trace(csv_text)

    peak_idx, props = find_peaks(rfu, height=rfu_threshold, distance=2)
    if peak_idx.size == 0:
        return {}

    proms = peak_prominences(rfu, peak_idx)[0]
    max_rfu = float(rfu.max()) or 1.0

    # Collect candidate calls grouped by locus: {locus: [(allele, height, prom)]}
    grouped: dict[str, list[tuple[int, float, float]]] = {}
    for i, pk in enumerate(peak_idx):
        hit = _bp_to_locus_allele(float(bp[pk]))
        if hit is None:
            continue
        locus, allele = hit
        grouped.setdefault(locus, []).append((allele, float(rfu[pk]), float(proms[i])))

    results: dict[str, dict] = {}
    for locus, calls in grouped.items():
        # Stutter filter: drop allele (a-1) if its height < ratio * parent(a) height.
        by_allele = {a: h for a, h, _ in calls}
        kept = []
        for allele, height, prom in calls:
            parent = by_allele.get(allele + 1)
            if parent is not None and height < stutter_ratio * parent:
                continue  # filtered as n-1 stutter of the (allele+1) parent
            kept.append((allele, height, prom))

        if not kept:
            continue
        kept.sort(key=lambda t: t[1], reverse=True)
        alleles = sorted({a for a, _, _ in kept})
        # Confidence: mean peak height (vs strongest peak) blended with prominence.
        heights = np.array([h for _, h, _ in kept])
        prom_arr = np.array([p for _, _, p in kept])
        conf = float(
            np.clip(0.5 * heights.mean() / max_rfu + 0.5 * prom_arr.mean() / max_rfu, 0, 1)
        )
        results[locus] = {"alleles": alleles, "confidence": round(conf, 3)}

    return results


def synthesize_trace(profile: dict[str, list[int]], rfu: float = 1500.0, noise: float = 8.0) -> str:
    """Generate a realistic electropherogram CSV for a known profile.

    Used by the demo loader and tests. Adds a small n-1 stutter peak (~9%) and
    low Gaussian baseline noise so the allele caller has something real to do.
    """
    rng = np.random.default_rng(seed=int(sum(sum(v) for v in profile.values())) or 1)
    x = np.arange(80, 600, 1.0)
    y = np.abs(rng.normal(0, noise, size=x.shape))

    def add_peak(center: float, height: float, width: float = 1.4) -> None:
        nonlocal y
        y = y + height * np.exp(-0.5 * ((x - center) / width) ** 2)

    for locus, alleles in profile.items():
        cfg = LADDER.get(locus)
        if not cfg:
            continue
        for allele in alleles:
            center = cfg["ref_bp"] + (allele - cfg["ref_allele"]) * _REPEAT
            add_peak(center, rfu)
            add_peak(center - _REPEAT, rfu * 0.09)  # stutter (should be filtered)

    lines = ["base_pair,rfu"]
    lines += [f"{int(bp)},{val:.1f}" for bp, val in zip(x, y, strict=False)]
    return "\n".join(lines)
