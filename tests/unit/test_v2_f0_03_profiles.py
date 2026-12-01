"""Tests for V2/F0.03 — ADR-compliant runtime profiles."""

from __future__ import annotations

from pathlib import Path

import pytest

from backend.core import (
    ConfigError,
    ProfileKind,
    RuntimeProfile,
    load_runtime_profile,
    load_runtime_profiles,
)

ROOT = Path(__file__).resolve().parents[2]
PROFILES_DIR = ROOT / "configs" / "profiles"


def test_v2_f0_03_profiles_match_adr_0012_and_0016() -> None:
    """V2-T-F0.03-01: Every profile matches ADR-0012 and ADR-0016 parameters exactly."""
    profiles = load_runtime_profiles(PROFILES_DIR)
    assert set(profiles.keys()) == {"hati-enterprise", "xiyansql-fast", "xiyansql-bird"}

    hati = profiles["hati-enterprise"]
    assert hati.kind is ProfileKind.PRODUCTION
    assert hati.model_key == "hati-glint-sql-9b"
    assert hati.quantization == "Q4_K_M"
    assert hati.context_length == 5120
    assert hati.thinking_threshold == 0.8
    assert hati.vote_candidates == 1
    assert hati.max_attempts == 3
    assert hati.grammar_constrained is False

    xiyan_fast = profiles["xiyansql-fast"]
    assert xiyan_fast.kind is ProfileKind.PRODUCTION
    assert xiyan_fast.model_key == "xiyansql-qwencoder-7b"
    assert xiyan_fast.quantization == "Q5_K_M"
    assert xiyan_fast.context_length == 8192
    assert xiyan_fast.thinking_threshold == 0.5
    assert xiyan_fast.vote_candidates == 1
    assert xiyan_fast.max_attempts == 3
    assert xiyan_fast.grammar_constrained is False

    bird = profiles["xiyansql-bird"]
    assert bird.kind is ProfileKind.RESEARCH
    assert bird.model_key == "xiyansql-qwencoder-7b"
    assert bird.context_length == 8192
    assert bird.thinking_threshold == 0.8
    assert bird.vote_candidates == 2
    assert bird.max_attempts == 3
    assert bird.grammar_constrained is False


def test_v2_f0_03_rejects_incompatible_context_four_candidates_and_gbnf(tmp_path: Path) -> None:
    """V2-T-F0.03-02: Incompatible context, vote_candidates=4, or GBNF cannot enter production."""
    # Incompatible context for Hati (4096 or 8192)
    for bad_ctx in (4096, 8192):
        with pytest.raises(ValueError, match="bağlam uzunluğu"):
            RuntimeProfile(
                profile_id="bad-hati",
                kind=ProfileKind.PRODUCTION,
                model_key="hati-glint-sql-9b",
                quantization="Q4_K_M",
                context_length=bad_ctx,
                thinking_threshold=0.8,
                vote_candidates=1,
                vote_threshold=0.8,
                max_attempts=3,
                grammar_constrained=False,
            )

    # 4 candidates rejected from production profile
    with pytest.raises(ValueError, match="vote_candidates"):
        RuntimeProfile(
            profile_id="bad-vote",
            kind=ProfileKind.PRODUCTION,
            model_key="xiyansql-qwencoder-7b",
            quantization="Q5_K_M",
            context_length=8192,
            thinking_threshold=0.5,
            vote_candidates=4,
            vote_threshold=0.7,
            max_attempts=3,
            grammar_constrained=False,
        )

    # GBNF enabled rejected
    with pytest.raises(ValueError, match="GBNF"):
        RuntimeProfile(
            profile_id="bad-gbnf",
            kind=ProfileKind.PRODUCTION,
            model_key="xiyansql-qwencoder-7b",
            quantization="Q5_K_M",
            context_length=8192,
            thinking_threshold=0.5,
            vote_candidates=1,
            vote_threshold=0.7,
            max_attempts=3,
            grammar_constrained=True,
        )

    # TOML file with 4 candidates fails load_runtime_profile with ConfigError
    bad_toml = tmp_path / "bad_prod.toml"
    bad_toml.write_text(
        'profile_id = "bad"\n'
        'kind = "production"\n'
        'model_key = "xiyansql-qwencoder-7b"\n'
        'quantization = "Q5_K_M"\n'
        "context_length = 4096\n"
        "thinking_threshold = 0.5\n"
        "vote_candidates = 4\n"
        "vote_threshold = 0.7\n"
        "max_attempts = 3\n"
        "grammar_constrained = false\n",
        encoding="utf-8",
    )
    with pytest.raises(ConfigError):
        load_runtime_profile(bad_toml)
