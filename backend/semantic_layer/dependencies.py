"""Metric Dependency DAG with Kahn topological sort and cycle detection (V2/F4.04)."""

from __future__ import annotations

from collections import deque
from collections.abc import Sequence

from backend.core.errors import ConfigError
from backend.semantic_layer.registry import MetricVersion


class MetricDAG:
    """Directed acyclic graph of metric dependencies ordered bottom-up."""

    def __init__(
        self,
        nodes: Sequence[str],
        dependencies_by_node: dict[str, tuple[str, ...]],
        order: tuple[str, ...],
    ) -> None:
        self._nodes = frozenset(nodes)
        self._deps = dict(dependencies_by_node)
        self._order = order

    @property
    def evaluation_order(self) -> tuple[str, ...]:
        """Return metric IDs ordered so dependencies appear before dependents."""
        return self._order

    def dependencies_of(self, metric_id: str) -> tuple[str, ...]:
        """Return transitive dependencies of ``metric_id`` in topological evaluation order."""
        if metric_id not in self._nodes:
            raise ConfigError(f"Metrik DAG içinde bulunamadı: {metric_id}")
        needed: set[str] = set()
        stack = list(self._deps.get(metric_id, ()))
        while stack:
            dep = stack.pop()
            if dep in needed:
                continue
            needed.add(dep)
            stack.extend(self._deps.get(dep, ()))
        return tuple(node for node in self._order if node in needed)


def build_metric_dag(metrics: Sequence[MetricVersion]) -> MetricDAG:
    """Build a ``MetricDAG`` using Kahn's algorithm (O(V + E)); reject cycles and missing deps."""
    by_id: dict[str, MetricVersion] = {}
    for m in metrics:
        if m.metric_id in by_id:
            raise ConfigError(f"DAG içinde tekrarlanan metrik kimliği: {m.metric_id}")
        by_id[m.metric_id] = m

    in_degree: dict[str, int] = {mid: 0 for mid in by_id}
    dependents: dict[str, list[str]] = {mid: [] for mid in by_id}
    deps_map: dict[str, tuple[str, ...]] = {}

    for mid, m in by_id.items():
        unique_deps = tuple(dict.fromkeys(m.dependencies))
        deps_map[mid] = unique_deps
        for dep in unique_deps:
            if dep == mid:
                raise ConfigError(f"Metrik kendi kendisine bağımlı olamaz (döngü): {mid}")
            if dep not in by_id:
                raise ConfigError(f"Metrik '{mid}' tanımsız bağımlılığa işaret ediyor: {dep}")
            in_degree[mid] += 1
            dependents[dep].append(mid)

    queue: deque[str] = deque(sorted(mid for mid, deg in in_degree.items() if deg == 0))
    order: list[str] = []
    while queue:
        current = queue.popleft()
        order.append(current)
        for nxt in sorted(dependents[current]):
            in_degree[nxt] -= 1
            if in_degree[nxt] == 0:
                queue.append(nxt)

    if len(order) != len(by_id):
        cycle_nodes = sorted(mid for mid, deg in in_degree.items() if deg > 0)
        raise ConfigError(f"Metrik bağımlılık grafında döngü tespit edildi: {', '.join(cycle_nodes)}")

    return MetricDAG(nodes=tuple(by_id.keys()), dependencies_by_node=deps_map, order=tuple(order))


__all__ = ["MetricDAG", "build_metric_dag"]
