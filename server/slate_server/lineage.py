"""Data lineage & dependency analysis for SlateBI.

Computes 4-layer DAG lineage directly from workspace assets without an external
graph store or metadata crawler:
    Datasource -> Physical Table -> Dataset -> Board

Capabilities:
- Extract physical tables from parameterized Dataset SQL via sqlglot AST
  (expanding all conditional template blocks so tables in optional branches are
  never missed).
- Scan Board HTML (`index.html`) for `slate.query()` / `batchQuery()` /
  `exportExcel()` calls in addition to `board.yaml` declarations.
- Build full subject lineage graph and focus-node subgraphs for modal display.
- Detect health issues: broken references, unauthorized tables, undeclared HTML
  references, and orphan datasets.
- Compute precise downstream dependents for fail-closed delete/edit guards.
"""

from __future__ import annotations

import re
from collections import deque
from collections.abc import Callable
from typing import TYPE_CHECKING, Any

import sqlglot

from slate_server.ast_guard import DialectRef, extract_physical_tables
from slate_server.template_engine import (
    COND_COMMENT_RE,
    OPTIONAL_BRACKET_RE,
    PARAM_RE,
    strip_sql_comments_safe,
)

if TYPE_CHECKING:
    from slate_server.store import SubjectSpec, WorkspaceStore

SCRIPT_BLOCK_RE = re.compile(r"<script\b[^>]*>(.*?)</script>", re.IGNORECASE | re.DOTALL)

# Static JS reference patterns inside board index.html <script> blocks
SLATE_CALL_RE = re.compile(
    r"\bslate\.(?:query|exportExcel)\s*\(\s*['\"]([a-z0-9][a-z0-9_-]{1,63})['\"]",
    re.IGNORECASE,
)
DATASET_ID_PROP_RE = re.compile(
    r"\bdataset_id\s*:\s*['\"]([a-z0-9][a-z0-9_-]{1,63})['\"]",
    re.IGNORECASE,
)


def _expand_sql_for_lineage(sql_template: str) -> str:
    """Expand all optional/conditional template blocks to preserve every referenced table."""
    sql = COND_COMMENT_RE.sub(lambda m: m.group(2), sql_template)
    sql = strip_sql_comments_safe(sql)
    sql = OPTIONAL_BRACKET_RE.sub(lambda m: m.group(1), sql)
    sql = PARAM_RE.sub("'__SLATE_LINEAGE__'", sql)
    return sql.strip().rstrip(";")


def extract_sql_tables(
    sql_template: str,
    *,
    dialect: DialectRef | None = None,
) -> tuple[list[str], str | None]:
    """Extract physical table names from a Dataset SQL template using sqlglot."""
    if not sql_template or not sql_template.strip():
        return [], "SQL is empty"

    expanded = _expand_sql_for_lineage(sql_template)
    if not expanded:
        return [], "SQL is empty after stripping comments"

    tree = None
    last_err: str | None = None
    for candidate_dialect in ([dialect, None] if dialect is not None else [None]):
        try:
            tree = sqlglot.parse_one(expanded, read=candidate_dialect)
            break
        except Exception as exc:
            last_err = str(exc)

    if tree is None:
        return [], last_err or "Failed to parse SQL"

    return extract_physical_tables(tree), None


def extract_board_html_datasets(html: str) -> list[str]:
    """Statically scan board HTML `<script>` blocks for referenced dataset IDs."""
    found: list[str] = []
    for script in SCRIPT_BLOCK_RE.findall(html or ""):
        for match in SLATE_CALL_RE.finditer(script):
            ds_id = match.group(1)
            if ds_id not in found:
                found.append(ds_id)
        for match in DATASET_ID_PROP_RE.finditer(script):
            ds_id = match.group(1)
            if ds_id not in found:
                found.append(ds_id)
    return found


def _table_matches_allowlist(table: str, allowlist: set[str]) -> bool:
    if "*" in allowlist:
        return True
    lowered = {t.lower() for t in allowlist}
    return table.lower() in lowered


def find_dataset_dependents(
    store: WorkspaceStore,
    subject_id: str,
    dataset_id: str,
) -> list[dict[str, Any]]:
    """Return all boards under `subject_id` referencing `dataset_id` (YAML or HTML)."""
    dependents: list[dict[str, Any]] = []
    for board in store.list_boards(subject_id):
        in_yaml = dataset_id in board.datasets
        html_refs: list[str] = []
        try:
            _, html = store.get_board(subject_id, board.id)
            html_refs = extract_board_html_datasets(html)
        except Exception:
            html_refs = []
        in_html = dataset_id in html_refs

        if in_yaml or in_html:
            if in_yaml and in_html:
                source = "both"
            elif in_yaml:
                source = "declared"
            else:
                source = "html"
            dependents.append(
                {
                    "kind": "board",
                    "id": board.id,
                    "code": board.code,
                    "name": board.name,
                    "source": source,
                }
            )
    return dependents


def find_removed_table_dependents(
    store: WorkspaceStore,
    subject_id: str,
    new_spec: SubjectSpec,
    *,
    dialect_resolver: Callable[[str], DialectRef | None] | None = None,
) -> list[dict[str, Any]]:
    """Check if updating a Subject's allowed_tables would break any existing Dataset."""
    conflicts: list[dict[str, Any]] = []
    for ds in store.list_datasets(subject_id):
        effective_ds = ds.datasource or new_spec.datasource
        if not new_spec.has_datasource(effective_ds):
            # Already handled by datasource removal check
            continue
        allowlist = new_spec.allowed_tables_for(effective_ds)
        if "*" in allowlist:
            continue
        dialect = dialect_resolver(effective_ds) if dialect_resolver else None
        tables, _ = extract_sql_tables(ds.sql, dialect=dialect)
        for tbl in tables:
            if not _table_matches_allowlist(tbl, allowlist):
                conflicts.append(
                    {
                        "kind": "dataset",
                        "id": ds.id,
                        "code": ds.code,
                        "name": ds.name,
                        "datasource": effective_ds,
                        "table": tbl,
                    }
                )
    return conflicts


def build_subject_lineage(
    store: WorkspaceStore,
    subject_id: str,
    *,
    dialect_resolver: Callable[[str], DialectRef | None] | None = None,
) -> dict[str, Any]:
    """Build the 4-layer lineage DAG for a subject: Datasource -> Table -> Dataset -> Board."""
    subject = store.get_subject(subject_id)
    datasets = store.list_datasets(subject_id)
    boards = store.list_boards(subject_id)

    nodes: dict[str, dict[str, Any]] = {}
    edges: list[dict[str, Any]] = []
    edge_keys: set[tuple[str, str, str]] = set()

    def add_node(
        node_id: str,
        *,
        kind: str,
        label: str,
        raw_id: str,
        code: str = "",
        meta: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        if node_id not in nodes:
            nodes[node_id] = {
                "id": node_id,
                "kind": kind,
                "raw_id": raw_id,
                "code": code,
                "label": label,
                "meta": meta or {},
                "issues": [],
            }
        return nodes[node_id]

    def add_edge(
        source: str,
        target: str,
        *,
        kind: str,
        status: str = "ok",
        label: str = "",
    ) -> None:
        key = (source, target, kind)
        if key in edge_keys:
            return
        edge_keys.add(key)
        edges.append(
            {
                "source": source,
                "target": target,
                "kind": kind,
                "status": status,
                "label": label,
            }
        )

    # 1. Datasources & allowed tables
    for ds_name in subject.all_datasources():
        ds_node_id = f"datasource:{ds_name}"
        add_node(
            ds_node_id,
            kind="datasource",
            raw_id=ds_name,
            label=ds_name,
            meta={"is_default": ds_name == subject.datasource},
        )
        for tbl in sorted(subject.allowed_tables_for(ds_name)):
            if tbl == "*":
                continue
            tbl_node_id = f"table:{ds_name}::{tbl.lower()}"
            add_node(
                tbl_node_id,
                kind="table",
                raw_id=tbl,
                label=tbl,
                meta={"datasource": ds_name, "authorized": True},
            )
            add_edge(ds_node_id, tbl_node_id, kind="contains")

    # 2. Datasets & SQL table extraction
    dataset_ids = {d.id for d in datasets}
    dataset_board_usage: dict[str, list[str]] = {d.id: [] for d in datasets}

    for ds in datasets:
        effective_ds = ds.datasource or subject.datasource
        ds_node_id = f"datasource:{effective_ds}"
        if ds_node_id not in nodes:
            node = add_node(
                ds_node_id,
                kind="datasource",
                raw_id=effective_ds,
                label=effective_ds,
                meta={"is_default": False, "authorized": False},
            )
            node["issues"].append(
                {"level": "error", "code": "UNAUTHORIZED_DATASOURCE", "message": f"数据源 {effective_ds} 未在主题中授权"}
            )

        dataset_node_id = f"dataset:{ds.id}"
        dialect = dialect_resolver(effective_ds) if dialect_resolver else None
        tables, parse_err = extract_sql_tables(ds.sql, dialect=dialect)
        dataset_node = add_node(
            dataset_node_id,
            kind="dataset",
            raw_id=ds.id,
            code=ds.code,
            label=ds.name,
            meta={
                "datasource": effective_ds,
                "tables": tables,
                "params": ds.params,
                "row_perm_field": ds.row_perm_field,
            },
        )

        if parse_err:
            dataset_node["issues"].append(
                {"level": "warning", "code": "SQL_PARSE_ERROR", "message": f"SQL 解析异常：{parse_err}"}
            )

        allowlist = subject.allowed_tables_for(effective_ds) if subject.has_datasource(effective_ds) else set()
        if not tables:
            # Constant / expression query directly against datasource
            add_edge(ds_node_id, dataset_node_id, kind="reads", label="SQL")
        else:
            for tbl in tables:
                authorized = _table_matches_allowlist(tbl, allowlist)
                tbl_node_id = f"table:{effective_ds}::{tbl.lower()}"
                tbl_node = add_node(
                    tbl_node_id,
                    kind="table",
                    raw_id=tbl,
                    label=tbl,
                    meta={"datasource": effective_ds, "authorized": authorized},
                )
                add_edge(ds_node_id, tbl_node_id, kind="contains")
                if not authorized:
                    msg = f"表 {tbl} 不在数据源 {effective_ds} 的主题白名单中"
                    tbl_node["issues"].append({"level": "error", "code": "UNAUTHORIZED_TABLE", "message": msg})
                    dataset_node["issues"].append({"level": "error", "code": "UNAUTHORIZED_TABLE", "message": msg})
                    add_edge(tbl_node_id, dataset_node_id, kind="reads", status="broken", label="未授权")
                else:
                    add_edge(tbl_node_id, dataset_node_id, kind="reads")

    # 3. Boards & YAML/HTML dataset references
    for board in boards:
        board_node_id = f"board:{board.id}"
        try:
            _, html = store.get_board(subject_id, board.id)
            html_refs = extract_board_html_datasets(html)
        except Exception:
            html_refs = []

        declared_set = set(board.datasets)
        html_set = set(html_refs)
        all_refs = list(dict.fromkeys([*board.datasets, *html_refs]))
        undeclared = [d for d in html_refs if d not in declared_set]
        missing = [d for d in all_refs if d not in dataset_ids]

        board_node = add_node(
            board_node_id,
            kind="board",
            raw_id=board.id,
            code=board.code,
            label=board.name,
            meta={
                "visibility": board.visibility,
                "declared_datasets": board.datasets,
                "html_datasets": html_refs,
                "undeclared_datasets": undeclared,
                "missing_datasets": missing,
            },
        )

        for ref_id in all_refs:
            ref_node_id = f"dataset:{ref_id}"
            in_yaml = ref_id in declared_set
            in_html = ref_id in html_set
            if ref_id not in dataset_ids:
                missing_node = add_node(
                    ref_node_id,
                    kind="dataset",
                    raw_id=ref_id,
                    label=f"{ref_id}（已缺失）",
                    meta={"missing": True},
                )
                msg = f"看板引用了不存在的数据集 {ref_id}"
                missing_node["issues"].append({"level": "error", "code": "MISSING_DATASET", "message": msg})
                board_node["issues"].append({"level": "error", "code": "MISSING_DATASET", "message": msg})
                add_edge(ref_node_id, board_node_id, kind="feeds", status="broken", label="缺失")
            else:
                dataset_board_usage[ref_id].append(board.id)
                if in_html and not in_yaml:
                    msg = f"index.html 调用了数据集 {ref_id}，但未在 board.yaml 中声明"
                    board_node["issues"].append({"level": "warning", "code": "UNDECLARED_DATASET", "message": msg})
                    add_edge(ref_node_id, board_node_id, kind="feeds", status="warning", label="隐式调用")
                else:
                    add_edge(ref_node_id, board_node_id, kind="feeds")

    # 4. Mark orphan datasets
    orphan_count = 0
    for ds in datasets:
        if not dataset_board_usage.get(ds.id):
            orphan_count += 1
            nodes[f"dataset:{ds.id}"]["issues"].append(
                {"level": "info", "code": "ORPHAN_DATASET", "message": "暂未被任何看板引用"}
            )

    # Deduplicate issues per node
    for node in nodes.values():
        seen: set[tuple[str, str]] = set()
        deduped = []
        for iss in node["issues"]:
            key = (iss["code"], iss["message"])
            if key not in seen:
                seen.add(key)
                deduped.append(iss)
        node["issues"] = deduped

    node_list = list(nodes.values())
    broken_count = sum(1 for n in node_list if any(i["level"] == "error" for i in n["issues"]))
    warning_count = sum(1 for n in node_list if any(i["level"] == "warning" for i in n["issues"]))

    return {
        "subject_id": subject.id,
        "subject_name": subject.name,
        "nodes": node_list,
        "edges": edges,
        "summary": {
            "datasource_count": sum(1 for n in node_list if n["kind"] == "datasource"),
            "table_count": sum(1 for n in node_list if n["kind"] == "table"),
            "dataset_count": sum(1 for n in node_list if n["kind"] == "dataset" and not n["meta"].get("missing")),
            "board_count": sum(1 for n in node_list if n["kind"] == "board"),
            "broken_count": broken_count,
            "warning_count": warning_count,
            "orphan_dataset_count": orphan_count,
        },
    }


def slice_node_lineage(graph: dict[str, Any], node_id: str) -> dict[str, Any]:
    """Slice a subject lineage graph to only upstream ancestors & downstream descendants of `node_id`."""
    node_map = {n["id"]: n for n in graph["nodes"]}
    if node_id not in node_map:
        raise ValueError(f"Lineage node not found: {node_id}")

    parents: dict[str, list[str]] = {}
    children: dict[str, list[str]] = {}
    for e in graph["edges"]:
        children.setdefault(e["source"], []).append(e["target"])
        parents.setdefault(e["target"], []).append(e["source"])

    upstream_ids: set[str] = set()
    q: deque[str] = deque([node_id])
    while q:
        cur = q.popleft()
        for p in parents.get(cur, []):
            if p not in upstream_ids:
                upstream_ids.add(p)
                q.append(p)

    downstream_ids: set[str] = set()
    q = deque([node_id])
    while q:
        cur = q.popleft()
        for c in children.get(cur, []):
            if c not in downstream_ids:
                downstream_ids.add(c)
                q.append(c)

    keep_ids = {node_id} | upstream_ids | downstream_ids
    sub_nodes = [n for n in graph["nodes"] if n["id"] in keep_ids]
    sub_edges = [e for e in graph["edges"] if e["source"] in keep_ids and e["target"] in keep_ids]

    return {
        "subject_id": graph["subject_id"],
        "subject_name": graph["subject_name"],
        "focus_node_id": node_id,
        "focus_node": node_map[node_id],
        "nodes": sub_nodes,
        "edges": sub_edges,
        "upstream": [node_map[nid] for nid in upstream_ids if nid in node_map],
        "downstream": [node_map[nid] for nid in downstream_ids if nid in node_map],
        "summary": {
            "upstream_count": len(upstream_ids),
            "downstream_count": len(downstream_ids),
            "broken_count": sum(1 for n in sub_nodes if any(i["level"] == "error" for i in n["issues"])),
            "warning_count": sum(1 for n in sub_nodes if any(i["level"] == "warning" for i in n["issues"])),
        },
    }
