"""Tests for Y-STR allele calling."""

import pytest

from app.services.allele_caller import call_alleles, synthesize_trace


def test_calls_known_profile():
    profile = {"DYS390": [24], "DYS19": [15], "DYS392": [11]}
    trace = synthesize_trace(profile)
    calls = call_alleles(trace)
    assert calls["DYS390"]["alleles"] == [24]
    assert calls["DYS19"]["alleles"] == [15]
    assert 0.0 <= calls["DYS390"]["confidence"] <= 1.0


def test_stutter_is_filtered():
    # synthesize_trace adds an n-1 stutter peak at ~9% height; it must be dropped.
    profile = {"DYS390": [24]}
    calls = call_alleles(synthesize_trace(profile))
    assert calls["DYS390"]["alleles"] == [24]  # 23 (stutter) filtered out


def test_empty_input_raises():
    with pytest.raises(ValueError):
        call_alleles("base_pair,rfu\n")
