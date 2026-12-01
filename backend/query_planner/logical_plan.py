"""Bottom-up typed LogicalPlanV2 inference, validation, and v1 QueryPlan adapter (V2/F2.03)."""

from __future__ import annotations

from typing import Literal

from pydantic import Field

from backend.core import (
    AggregateNode,
    ColumnRef,
    Contract,
    FilterNode,
    FilterPredicate,
    Intent,
    JoinNode,
    LimitNode,
    ProjectNode,
    QueryPlan,
    RelationalTree,
    RelNode,
    ScanNode,
    ScopedSchemaRef,
    SortDirection,
    SortNode,
)
from backend.core.errors import ConfigError

SqlBaseType = Literal["integer", "numeric", "text", "temporal", "boolean", "unknown"]


class LogicalPlanTypeError(ConfigError):
    """Raised on missing schema reference, incompatible predicate/join types, or invalid aggregation."""


class TypedFieldSpec(Contract):
    """Inferred output column type paired with table/column lineage."""

    name: str = Field(min_length=1)
    sql_type: SqlBaseType
    source_table: str | None = None
    source_column: str | None = None


class NodeTypeSummary(Contract):
    """Bottom-up inferred output schema and row grain at a single :class:`RelNode`."""

    node_id: str = Field(min_length=1)
    output_schema: tuple[TypedFieldSpec, ...]
    grain: tuple[str, ...] = ()


class LogicalPlanV2(Contract):
    """Verified typed relational plan with lineage and grain anchored to ``scope_hash``."""

    plan_id: str = Field(min_length=1)
    scope_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    tree: RelationalTree
    node_types: tuple[NodeTypeSummary, ...]
    output_columns: tuple[TypedFieldSpec, ...]
    grain: tuple[str, ...] = ()
    lineage_tables: tuple[str, ...]
    limit: int | None = None
    sort_direction: SortDirection | None = None


def _map_sql_type(raw_type: str) -> SqlBaseType:
    dt = raw_type.strip().lower()
    if any(t in dt for t in ("bigint", "smallint", "int")):
        return "integer"
    if any(t in dt for t in ("dec", "num", "float", "double", "real", "money")):
        return "numeric"
    if any(t in dt for t in ("date", "time", "stamp")):
        return "temporal"
    if "bool" in dt or dt == "bit":
        return "boolean"
    if any(t in dt for t in ("char", "text", "str", "uuid", "enum", "clob")):
        return "text"
    return "unknown"


def _is_numeric_like(t: SqlBaseType) -> bool:
    return t in {"integer", "numeric"}


def _resolve_col(
    ref: ColumnRef,
    schema: tuple[TypedFieldSpec, ...],
) -> TypedFieldSpec:
    col_lower = ref.column.lower()
    if ref.table:
        tbl_lower = ref.table.lower()
        exact = [
            f
            for f in schema
            if f.name.lower() == col_lower
            and (
                (f.source_table and f.source_table.lower() == tbl_lower)
                or (f.source_table and f.source_table.lower().endswith(f".{tbl_lower}"))
            )
        ]
        if len(exact) == 1:
            return exact[0]
        if len(exact) > 1:
            raise LogicalPlanTypeError(f"Belirsiz sütun referansı: {ref.table}.{ref.column}")
    matches = [f for f in schema if f.name.lower() == col_lower]
    if len(matches) == 1:
        return matches[0]
    if not matches:
        label = f"{ref.table}.{ref.column}" if ref.table else ref.column
        raise LogicalPlanTypeError(f"Kapsamda bulunmayan veya bilinmeyen sütun referansı: {label}")
    raise LogicalPlanTypeError(f"Birden fazla tabloda bulunan nitelemesiz sütun: {ref.column}")


def _validate_predicate(pred: FilterPredicate, field: TypedFieldSpec) -> None:
    if pred.op in {"IS_NULL", "IS_NOT_NULL"}:
        return
    if pred.op == "IN":
        if not pred.right_values:
            raise LogicalPlanTypeError(f"IN koşulu boş değer kümesi içeremez: {field.name}")
        for val in pred.right_values:
            if _is_numeric_like(field.sql_type) and isinstance(val, str):
                raise LogicalPlanTypeError(
                    f"Tür uyumsuz karşılaştırma: sayısal '{field.name}' ile metin '{val}'"
                )
            if field.sql_type == "text" and isinstance(val, (int, float)):
                raise LogicalPlanTypeError(
                    f"Tür uyumsuz karşılaştırma: metin '{field.name}' ile sayı '{val}'"
                )
        return

    lit = pred.right_literal
    if lit is None:
        raise LogicalPlanTypeError(
            f"NULL ile '{pred.op}' karşılaştırması yasaktır; IS_NULL/IS_NOT_NULL kullanın."
        )
    if pred.op == "LIKE" and field.sql_type != "text":
        raise LogicalPlanTypeError(f"LIKE yalnızca metin alanlarında kullanılabilir: {field.name}")
    if _is_numeric_like(field.sql_type) and isinstance(lit, (bool, str)):
        raise LogicalPlanTypeError(f"Tür uyumsuz karşılaştırma: sayısal '{field.name}' ile '{lit}'")
    if field.sql_type == "text" and not isinstance(lit, str):
        raise LogicalPlanTypeError(
            f"Tür uyumsuz karşılaştırma: metin '{field.name}' ile sayısal/mantıksal '{lit}'"
        )
    if field.sql_type == "boolean" and not isinstance(lit, bool):
        raise LogicalPlanTypeError(f"Tür uyumsuz karşılaştırma: boolean '{field.name}' ile '{lit}'")


def compile_typed_logical_plan(
    tree: RelationalTree,
    scoped: ScopedSchemaRef,
    *,
    plan_id: str = "logical-plan-v2",
) -> LogicalPlanV2:
    """Perform bottom-up type, grain, and lineage inference over ``tree`` against ``scoped``."""
    tbl_lookup = {}
    for tbl in scoped.tables:
        tbl_lookup[tbl.qualified_name.lower()] = tbl
        tbl_lookup.setdefault(tbl.table_name.lower(), tbl)

    summaries: dict[str, NodeTypeSummary] = {}
    lineage: list[str] = []
    final_limit: int | None = None
    final_sort: SortDirection | None = None

    def visit(node: RelNode) -> NodeTypeSummary:
        nonlocal final_limit, final_sort
        if node.node_id in summaries:
            return summaries[node.node_id]

        if isinstance(node, ScanNode):
            tbl = tbl_lookup.get(node.qualified_table.lower())
            if tbl is None:
                raise LogicalPlanTypeError(f"Tablo yetki kapsamı içinde bulunamadı: {node.qualified_table}")
            if tbl.qualified_name not in lineage:
                lineage.append(tbl.qualified_name)

            col_map = {c.name.lower(): c for c in tbl.columns}
            if node.columns:
                chosen_cols = []
                for req in node.columns:
                    col = col_map.get(req.lower())
                    if col is None:
                        raise LogicalPlanTypeError(
                            f"Sütun yetki kapsamı içinde bulunamadı: {tbl.qualified_name}.{req}"
                        )
                    chosen_cols.append(col)
            else:
                chosen_cols = list(tbl.columns)

            alias_label = node.alias or tbl.qualified_name
            out_fields = tuple(
                TypedFieldSpec(
                    name=c.name,
                    sql_type=_map_sql_type(c.data_type),
                    source_table=alias_label,
                    source_column=c.name,
                )
                for c in chosen_cols
            )
            pk_grain = tuple(f"{alias_label}.{c.name}" for c in chosen_cols if c.is_primary_key)
            summary = NodeTypeSummary(
                node_id=node.node_id,
                output_schema=out_fields,
                grain=pk_grain or (alias_label,),
            )

        elif isinstance(node, FilterNode):
            child_sum = visit(tree.node(node.child_id))  # type: ignore[arg-type]
            for pred in node.predicates:
                fld = _resolve_col(pred.left, child_sum.output_schema)
                _validate_predicate(pred, fld)
            summary = NodeTypeSummary(
                node_id=node.node_id,
                output_schema=child_sum.output_schema,
                grain=child_sum.grain,
            )

        elif isinstance(node, JoinNode):
            left_sum = visit(tree.node(node.left_id))  # type: ignore[arg-type]
            right_sum = visit(tree.node(node.right_id))  # type: ignore[arg-type]
            if len(node.left_on) != len(node.right_on):
                raise LogicalPlanTypeError("Join anahtar çifti sayıları eşleşmiyor.")
            for lref, rref in zip(node.left_on, node.right_on, strict=True):
                lf = _resolve_col(lref, left_sum.output_schema)
                rf = _resolve_col(rref, right_sum.output_schema)
                if lf.sql_type != rf.sql_type and not (
                    _is_numeric_like(lf.sql_type) and _is_numeric_like(rf.sql_type)
                ):
                    raise LogicalPlanTypeError(
                        f"Uyumsuz JOIN anahtar tipleri: {lf.name} ({lf.sql_type}) vs "
                        f"{rf.name} ({rf.sql_type})"
                    )
            summary = NodeTypeSummary(
                node_id=node.node_id,
                output_schema=(*left_sum.output_schema, *right_sum.output_schema),
                grain=(*left_sum.grain, *right_sum.grain),
            )

        elif isinstance(node, AggregateNode):
            child_sum = visit(tree.node(node.child_id))  # type: ignore[arg-type]
            group_fields: list[TypedFieldSpec] = []
            grain_keys: list[str] = []
            for gref in node.group_by:
                gf = _resolve_col(gref, child_sum.output_schema)
                group_fields.append(gf)
                grain_keys.append(f"{gf.source_table}.{gf.name}" if gf.source_table else gf.name)

            agg_fields: list[TypedFieldSpec] = []
            for agg in node.aggregates:
                if agg.column is None:
                    if agg.func != "COUNT":
                        raise LogicalPlanTypeError(f"{agg.func} fonksiyonu için sütun zorunludur.")
                    agg_type: SqlBaseType = "integer"
                    src_tbl = None
                    src_col = None
                else:
                    cf = _resolve_col(agg.column, child_sum.output_schema)
                    if agg.func in {"SUM", "AVG"} and not _is_numeric_like(cf.sql_type):
                        raise LogicalPlanTypeError(
                            f"{agg.func} yalnızca sayısal alanlarda kullanılabilir: {cf.name} ({cf.sql_type})"
                        )
                    agg_type = (
                        "integer"
                        if agg.func == "COUNT"
                        else ("numeric" if agg.func == "AVG" else cf.sql_type)
                    )
                    src_tbl = cf.source_table
                    src_col = cf.source_column
                agg_fields.append(
                    TypedFieldSpec(
                        name=agg.alias,
                        sql_type=agg_type,
                        source_table=src_tbl,
                        source_column=src_col,
                    )
                )
            summary = NodeTypeSummary(
                node_id=node.node_id,
                output_schema=(*group_fields, *agg_fields),
                grain=tuple(grain_keys) or ("scalar_aggregate",),
            )

        elif isinstance(node, ProjectNode):
            child_sum = visit(tree.node(node.child_id))  # type: ignore[arg-type]
            proj_fields: list[TypedFieldSpec] = []
            for cref in node.columns:
                proj_fields.append(_resolve_col(cref, child_sum.output_schema))
            for agg in node.aggregates:
                if agg.column is not None:
                    cf = _resolve_col(agg.column, child_sum.output_schema)
                    if agg.func in {"SUM", "AVG"} and not _is_numeric_like(cf.sql_type):
                        raise LogicalPlanTypeError(
                            f"{agg.func} sayısal olmayan alanda kullanılamaz: {cf.name}"
                        )
                proj_fields.append(
                    TypedFieldSpec(
                        name=agg.alias,
                        sql_type="integer" if agg.func == "COUNT" else "numeric",
                    )
                )
            summary = NodeTypeSummary(
                node_id=node.node_id,
                output_schema=tuple(proj_fields),
                grain=child_sum.grain,
            )

        elif isinstance(node, SortNode):
            child_sum = visit(tree.node(node.child_id))  # type: ignore[arg-type]
            for spec in node.order_by:
                col_ref = spec.column if isinstance(spec.column, ColumnRef) else ColumnRef(column=spec.column)
                _resolve_col(col_ref, child_sum.output_schema)
            final_sort = node.order_by[0].direction
            summary = NodeTypeSummary(
                node_id=node.node_id,
                output_schema=child_sum.output_schema,
                grain=child_sum.grain,
            )

        elif isinstance(node, LimitNode):
            child_sum = visit(tree.node(node.child_id))  # type: ignore[arg-type]
            final_limit = node.limit
            summary = NodeTypeSummary(
                node_id=node.node_id,
                output_schema=child_sum.output_schema,
                grain=child_sum.grain,
            )
        else:
            raise LogicalPlanTypeError("Desteklenmeyen ilişkisel düğüm türü.")

        summaries[node.node_id] = summary
        return summary

    root_node = tree.node(tree.root_id)
    if root_node is None:
        raise LogicalPlanTypeError("Kök düğüm bulunamadı.")
    root_summary = visit(root_node)

    return LogicalPlanV2(
        plan_id=plan_id,
        scope_hash=scoped.scope_hash,
        tree=tree,
        node_types=tuple(summaries[n.node_id] for n in tree.nodes if n.node_id in summaries),
        output_columns=root_summary.output_schema,
        grain=root_summary.grain,
        lineage_tables=tuple(lineage),
        limit=final_limit,
        sort_direction=final_sort,
    )


def to_v1_query_plan(logical: LogicalPlanV2, *, intent: Intent) -> QueryPlan:
    """Adapt a validated :class:`LogicalPlanV2` into a backwards-compatible :class:`QueryPlan`."""
    return QueryPlan(
        intent=intent,
        tables=logical.lineage_tables,
        sort=logical.sort_direction,
        limit=logical.limit,
    )


__all__ = [
    "LogicalPlanTypeError",
    "LogicalPlanV2",
    "NodeTypeSummary",
    "SqlBaseType",
    "TypedFieldSpec",
    "compile_typed_logical_plan",
    "to_v1_query_plan",
]
