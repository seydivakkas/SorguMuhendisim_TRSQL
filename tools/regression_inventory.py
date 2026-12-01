"""Regression and security test inventory verifier (V2/F0.10, V2-X-01)."""

from __future__ import annotations

import argparse
import ast
import json
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

_FORBIDDEN_SECURITY_MARKS: frozenset[str] = frozenset({"skip", "skipif", "xfail"})


class RegressionGateError(RuntimeError):
    """Raised when security tests are missing, deleted, or marked skip/xfail."""


class RegressionManifest(BaseModel):
    """Summary of test collection diff against the v1.0 420/166 baseline."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    total_collected: int = Field(ge=0)
    security_collected: int = Field(ge=0)
    baseline_total: int = Field(ge=0)
    baseline_security_count: int = Field(ge=0)
    missing_baseline_security_ids: tuple[str, ...]
    skipped_security_findings: tuple[str, ...]
    added_security_ids: tuple[str, ...]
    gate_passed: bool


def load_baseline_security_ids(path: Path) -> tuple[str, ...]:
    """Load pinned v1.0 security test node IDs."""
    if not path.is_file():
        raise RegressionGateError(f"Güvenlik test envanteri bulunamadı: {path}")
    return tuple(line.strip() for line in path.read_text(encoding="utf-8").splitlines() if line.strip())


def _dotted_name(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        prefix = _dotted_name(node.value)
        return f"{prefix}.{node.attr}" if prefix else node.attr
    if isinstance(node, ast.Call):
        return _dotted_name(node.func)
    return ""


def detect_security_skips(security_dir: Path) -> tuple[str, ...]:
    """Statically scan ``tests/security`` for forbidden skip/xfail markers or calls."""
    if not security_dir.is_dir():
        raise RegressionGateError(f"Güvenlik test klasörü bulunamadı: {security_dir}")

    findings: list[str] = []
    seen_decorators: set[int] = set()
    for path in sorted(security_dir.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                for dec in node.decorator_list:
                    seen_decorators.add(id(dec))
                    dotted = _dotted_name(dec)
                    leaf = dotted.rsplit(".", 1)[-1]
                    if "mark." in dotted and leaf in _FORBIDDEN_SECURITY_MARKS:
                        findings.append(f"{path}:{node.lineno}: yasaklı güvenlik işareti '{dotted}'")
            elif isinstance(node, ast.Call) and id(node) not in seen_decorators:
                dotted = _dotted_name(node.func)
                if dotted in {"pytest.skip", "pytest.xfail"} or (
                    "mark." in dotted and dotted.rsplit(".", 1)[-1] in _FORBIDDEN_SECURITY_MARKS
                ):
                    findings.append(f"{path}:{node.lineno}: yasaklı güvenlik atlaması '{dotted}'")
    return tuple(findings)


def collect_pytest_node_ids(
    repo_root: Path,
    *,
    marker: str | None = None,
    python_exe: str | None = None,
) -> tuple[str, ...]:
    """Collect pytest node IDs under ``repo_root`` without executing tests."""
    exe = python_exe or sys.executable
    cmd = [exe, "-m", "pytest", "--collect-only", "-q", "--no-header", "-p", "no:cacheprovider"]
    if marker:
        cmd.extend(["-m", marker])
    proc = subprocess.run(  # noqa: S603
        cmd,
        cwd=str(repo_root),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=60.0,
        check=False,
    )
    if proc.returncode not in (0, 5):
        raise RegressionGateError(
            f"pytest toplama başarısız (kod={proc.returncode}): {proc.stderr.strip() or proc.stdout.strip()}"
        )
    return tuple(line.strip() for line in proc.stdout.splitlines() if "::" in line)


def evaluate_regression_inventory(
    *,
    collected_all: Sequence[str],
    collected_security: Sequence[str],
    baseline_security_ids: Sequence[str],
    skipped_security_findings: Sequence[str],
    baseline_total: int = 420,
) -> RegressionManifest:
    """Compare collected test IDs against the v1.0 historical baseline."""
    current_sec_set = set(collected_security)
    baseline_sec_set = set(baseline_security_ids)
    missing = tuple(sorted(baseline_sec_set - current_sec_set))
    added = tuple(sorted(current_sec_set - baseline_sec_set))
    skips = tuple(skipped_security_findings)
    gate_passed = (len(missing) == 0) and (len(skips) == 0) and (len(collected_all) >= baseline_total)
    return RegressionManifest(
        total_collected=len(collected_all),
        security_collected=len(collected_security),
        baseline_total=baseline_total,
        baseline_security_count=len(baseline_sec_set),
        missing_baseline_security_ids=missing,
        skipped_security_findings=skips,
        added_security_ids=added,
        gate_passed=gate_passed,
    )


def verify_regression_gate(manifest: RegressionManifest) -> None:
    """Raise ``RegressionGateError`` if any baseline security test is missing or skipped."""
    if manifest.missing_baseline_security_ids:
        sample = ", ".join(manifest.missing_baseline_security_ids[:3])
        raise RegressionGateError(
            f"Temel güvenlik testleri eksik ({len(manifest.missing_baseline_security_ids)} adet): {sample}"
        )
    if manifest.skipped_security_findings:
        raise RegressionGateError(
            f"Güvenlik testlerinde yasaklı skip/xfail bulundu: {manifest.skipped_security_findings[0]}"
        )
    if manifest.total_collected < manifest.baseline_total:
        raise RegressionGateError(
            f"Toplam test sayısı tabanın altında: {manifest.total_collected} < {manifest.baseline_total}"
        )


def build_repo_regression_inventory(repo_root: Path) -> RegressionManifest:
    """Collect live repository test IDs and verify against the v1.0 baseline."""
    baseline_ids = load_baseline_security_ids(repo_root / "docs" / "releases" / "v1-security-test-ids.txt")
    collected_all = collect_pytest_node_ids(repo_root)
    collected_sec = collect_pytest_node_ids(repo_root, marker="security")
    skips = detect_security_skips(repo_root / "tests" / "security")
    return evaluate_regression_inventory(
        collected_all=collected_all,
        collected_security=collected_sec,
        baseline_security_ids=baseline_ids,
        skipped_security_findings=skips,
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="TRSQL V2/F0.10 regression & security inventory check")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(list(argv) if argv is not None else None)

    manifest = build_repo_regression_inventory(args.root)
    if args.json:
        print(json.dumps(manifest.model_dump(mode="json"), indent=2, ensure_ascii=False))
    else:
        print(
            f"Collected={manifest.total_collected} (baseline>={manifest.baseline_total}), "
            f"Security={manifest.security_collected} (baseline={manifest.baseline_security_count}), "
            f"Missing={len(manifest.missing_baseline_security_ids)}, "
            f"Skips={len(manifest.skipped_security_findings)}"
        )
    try:
        verify_regression_gate(manifest)
    except RegressionGateError as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1
    return 0


__all__ = [
    "RegressionGateError",
    "RegressionManifest",
    "build_repo_regression_inventory",
    "collect_pytest_node_ids",
    "detect_security_skips",
    "evaluate_regression_inventory",
    "load_baseline_security_ids",
    "main",
    "verify_regression_gate",
]


if __name__ == "__main__":
    sys.exit(main())
