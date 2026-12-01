"""Tests for V2/F5.02 — SLA- and hardware-aware profile selection."""

from __future__ import annotations

from pathlib import Path

import pytest

from backend.core import ConfigError, load_runtime_profiles
from backend.orchestration import ProfileChoiceRequest, SlaTier, select_runtime_profile

ROOT = Path(__file__).resolve().parents[2]


def test_v2_f5_02_fast_profile_selects_xiyansql_and_accurate_selects_hati() -> None:
    """V2-T-F5.02-01: Fast SLA picks xiyansql-fast; accurate SLA picks hati-enterprise."""
    profiles = list(load_runtime_profiles(ROOT / "configs" / "profiles").values())

    fast_decision = select_runtime_profile(
        profiles,
        ProfileChoiceRequest(sla_tier=SlaTier.FAST, available_vram_mib=6800),
    )
    assert fast_decision.selected_profile.profile_id == "xiyansql-fast"
    assert "xiyansql-bird" in fast_decision.rejected_profiles

    acc_decision = select_runtime_profile(
        profiles,
        ProfileChoiceRequest(sla_tier=SlaTier.ACCURATE, available_vram_mib=6800),
    )
    assert acc_decision.selected_profile.profile_id == "hati-enterprise"


def test_v2_f5_02_rejects_oversized_models_when_vram_insufficient() -> None:
    """V2-T-F5.02-02: Models exceeding available VRAM are never selected."""
    profiles = list(load_runtime_profiles(ROOT / "configs" / "profiles").values())

    # With 6200 MiB, Hati (6400 MiB) is excluded and only XiYan (6100 MiB) fits
    tight = select_runtime_profile(
        profiles,
        ProfileChoiceRequest(sla_tier=SlaTier.ACCURATE, available_vram_mib=6200),
    )
    assert tight.selected_profile.profile_id == "xiyansql-fast"
    assert "hati-enterprise" in tight.rejected_profiles

    # Explicit request for Hati with insufficient VRAM fails
    with pytest.raises(ConfigError, match="yetersiz VRAM"):
        select_runtime_profile(
            profiles,
            ProfileChoiceRequest(
                sla_tier=SlaTier.ACCURATE,
                available_vram_mib=5000,
                requested_profile_id="hati-enterprise",
            ),
        )

    # With 4000 MiB, no 7B/9B profile fits
    with pytest.raises(ConfigError, match="uyumlu profil bulunamadı"):
        select_runtime_profile(
            profiles,
            ProfileChoiceRequest(sla_tier=SlaTier.FAST, available_vram_mib=4000),
        )
