"""Workspace store for SlateBI's decoupled Subject -> Dataset / Board model.

Directory layout under `<workspace>/<subject_code>/`:
    subject.yaml              # Subject metadata, default datasource, allowed tables
    datasets/<id>.yaml        # Independent reusable SQL datasets (params, RLS field, export cols)
    boards/<board_code>/
        board.yaml            # Board metadata, visibility, referenced dataset_ids (NO SQL!)
        index.html            # Self-contained frontend page using slate-sdk.js
"""

from __future__ import annotations

import re
import shutil
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

from slate_server.auth import VisibilityType

SAFE_CODE_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,63}$")
SEMANTIC_CODE_RE = re.compile(r"^[a-z][a-z0-9_-]{1,63}$")
SCRIPT_BLOCK_RE = re.compile(r"<script\b[^>]*>(.*?)</script>", re.IGNORECASE | re.DOTALL)
RAW_NET_RE = re.compile(r"\b(fetch\s*\(|axios\b|XMLHttpRequest\b)", re.IGNORECASE)
PARENT_ESCAPE_RE = re.compile(r"\b(window\.parent|top\.location|parent\.document)\b", re.IGNORECASE)
POLLING_RE = re.compile(r"\bsetInterval\s*\(", re.IGNORECASE)


class AssetStoreError(ValueError):
    """Raised when subject, dataset, or board definitions are invalid or missing."""


class DependencyConflictError(AssetStoreError):
    """Raised when deleting or modifying a resource would break downstream dependents."""

    def __init__(
        self,
        message: str,
        *,
        resource: dict[str, Any] | None = None,
        dependents: list[dict[str, Any]] | None = None,
    ) -> None:
        super().__init__(message)
        self.resource = resource or {}
        self.dependents = dependents or []


class SubjectSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = ""
    code: str = ""
    name: str
    description: str = ""
    datasource: str = "default"
    allowed_tables: list[str] = Field(default_factory=list)
    extra_datasources: dict[str, list[str]] = Field(default_factory=dict)

    @model_validator(mode="before")
    @classmethod
    def _compat_id_and_code(cls, data: Any) -> Any:
        if isinstance(data, dict):
            d = dict(data)
            if not d.get("id") and d.get("code"):
                d["id"] = d["code"]
            return d
        return data

    @model_validator(mode="after")
    def _normalize_datasources(self) -> SubjectSpec:
        self.datasource = self.datasource.strip()
        self.allowed_tables = list(dict.fromkeys(t.strip() for t in self.allowed_tables if t.strip()))
        cleaned_extra: dict[str, list[str]] = {}
        for raw_ds, tables in self.extra_datasources.items():
            ds = raw_ds.strip()
            if not ds:
                raise ValueError("Extra datasource name cannot be empty")
            if ds == self.datasource:
                raise ValueError(
                    f"Extra datasource '{ds}' duplicates the subject's default datasource"
                )
            cleaned_extra[ds] = list(dict.fromkeys(t.strip() for t in tables if t.strip()))
        self.extra_datasources = cleaned_extra
        return self

    def all_datasources(self) -> list[str]:
        return [self.datasource, *self.extra_datasources.keys()]

    def has_datasource(self, ds_name: str) -> bool:
        return ds_name == self.datasource or ds_name in self.extra_datasources

    def allowed_tables_for(self, ds_name: str) -> set[str]:
        if ds_name == self.datasource:
            return set(self.allowed_tables)
        if ds_name in self.extra_datasources:
            return set(self.extra_datasources[ds_name])
        raise AssetStoreError(
            f"Datasource '{ds_name}' is not authorized for subject '{self.id or self.code}'"
        )


class DatasetSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    code: str = ""
    name: str
    datasource: str | None = None
    sql: str
    params: list[str] = Field(default_factory=list)
    row_perm_field: str | None = None
    rls_target_tables: list[str] = Field(default_factory=list)
    forbid_select_star: bool = False
    forbid_aggs: list[tuple[str, str]] = Field(default_factory=list)
    max_rows: int | None = None
    export_columns: dict[str, str] = Field(default_factory=dict)


class BoardSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = ""
    code: str = ""
    name: str
    description: str = ""
    owner_id: str = "dev_admin"
    visibility: VisibilityType = "owner"
    allowlist: list[str] = Field(default_factory=list)
    datasets: list[str] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def _compat_id_and_code(cls, data: Any) -> Any:
        if isinstance(data, dict):
            d = dict(data)
            if not d.get("id") and d.get("code"):
                d["id"] = d["code"]
            return d
        return data


def lint_board_html(html: str) -> list[str]:
    """Static gate for board HTML pages before saving or serving.

    Focused strictly on high-signal security boundaries:
    - Forbid raw fetch/axios/XMLHttpRequest (must go through slate-sdk.js)
    - Forbid parent DOM escape (window.parent / top.location / parent.document)
    - Forbid unthrottled setInterval polling inside boards
    External CDN/third-party static resources are permitted.
    """
    violations: list[str] = []

    has_raw_net = False
    has_parent_escape = False
    has_polling = False
    for script in SCRIPT_BLOCK_RE.findall(html):
        if not has_raw_net and RAW_NET_RE.search(script):
            has_raw_net = True
            violations.append("Direct fetch/axios/XMLHttpRequest is forbidden; use slate.query()")
        if not has_parent_escape and PARENT_ESCAPE_RE.search(script):
            has_parent_escape = True
            violations.append("Direct parent/top DOM access is forbidden inside sandboxed board")
        if not has_polling and POLLING_RE.search(script):
            has_polling = True
            violations.append("setInterval polling is forbidden inside sandboxed board")

    return violations


def _load_yaml(path: Path) -> dict[str, Any]:
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


class WorkspaceStore:
    """Filesystem-backed YAML store for MVP Subject / Dataset / Board assets."""

    def __init__(self, root: Path) -> None:
        self.root = root.resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _validate_code(code: str, label: str) -> str:
        if not SAFE_CODE_RE.match(code):
            raise AssetStoreError(
                f"Invalid {label} '{code}': must match {SAFE_CODE_RE.pattern}"
            )
        return code

    @staticmethod
    def _validate_semantic_code(code: str, label: str) -> str:
        c = code.strip()
        if c and not SEMANTIC_CODE_RE.match(c):
            raise AssetStoreError(
                f"Invalid semantic {label} '{c}': must match {SEMANTIC_CODE_RE.pattern}"
            )
        return c

    def list_subjects(self) -> list[SubjectSpec]:
        return [SubjectSpec(**_load_yaml(p)) for p in sorted(self.root.glob("*/subject.yaml"))]

    def get_subject(self, subject_id: str) -> SubjectSpec:
        self._validate_code(subject_id, "subject_id")
        path = self.root / subject_id / "subject.yaml"
        if not path.is_file():
            raise AssetStoreError(f"Subject not found: {subject_id}")
        return SubjectSpec(**_load_yaml(path))

    def upsert_subject(self, spec: SubjectSpec) -> Path:
        subject_id = spec.id or spec.code
        self._validate_code(subject_id, "subject_id")
        sem_code = self._validate_semantic_code(spec.code, "code")
        if sem_code:
            for existing in self.list_subjects():
                if existing.id != subject_id and existing.code == sem_code:
                    raise AssetStoreError(f"Subject semantic code '{sem_code}' already exists")
        normalized = spec.model_copy(update={"id": subject_id, "code": sem_code})
        s_dir = self.root / subject_id
        # If updating an existing subject, prevent removing a datasource or table still referenced by datasets
        if (s_dir / "subject.yaml").is_file():
            ds_conflicts: list[dict[str, Any]] = []
            for ds in self.list_datasets(subject_id):
                if ds.datasource and not normalized.has_datasource(ds.datasource):
                    ds_conflicts.append(
                        {
                            "kind": "dataset",
                            "id": ds.id,
                            "code": ds.code,
                            "name": ds.name,
                            "datasource": ds.datasource,
                        }
                    )
            if ds_conflicts:
                names = ", ".join(f"{c['name']}({c['id']})" for c in ds_conflicts)
                raise DependencyConflictError(
                    f"Cannot remove datasource from subject '{subject_id}': still referenced by dataset(s): {names}",
                    resource={"kind": "subject", "id": subject_id, "name": normalized.name},
                    dependents=ds_conflicts,
                )

            from slate_server.lineage import find_removed_table_dependents

            table_conflicts = find_removed_table_dependents(self, subject_id, normalized)
            if table_conflicts:
                summary = ", ".join(f"{c['table']} -> {c['name']}({c['id']})" for c in table_conflicts)
                raise DependencyConflictError(
                    f"Cannot remove table(s) from subject '{subject_id}' allowlist: still referenced by dataset SQL: {summary}",
                    resource={"kind": "subject", "id": subject_id, "name": normalized.name},
                    dependents=table_conflicts,
                )
        s_dir.mkdir(parents=True, exist_ok=True)
        path = s_dir / "subject.yaml"
        dump_data = normalized.model_dump()
        if not dump_data.get("extra_datasources"):
            dump_data.pop("extra_datasources", None)
        path.write_text(
            yaml.safe_dump(dump_data, allow_unicode=True, sort_keys=False),
            encoding="utf-8",
        )
        return path

    def delete_subject(self, subject_id: str) -> None:
        subject = self.get_subject(subject_id)
        datasets = self.list_datasets(subject_id)
        boards = self.list_boards(subject_id)
        if datasets or boards:
            dependents: list[dict[str, Any]] = [
                {"kind": "dataset", "id": d.id, "code": d.code, "name": d.name}
                for d in datasets
            ] + [
                {"kind": "board", "id": b.id, "code": b.code, "name": b.name}
                for b in boards
            ]
            raise DependencyConflictError(
                f"Cannot delete subject '{subject.name}' ({subject_id}): "
                f"still contains {len(datasets)} dataset(s) and {len(boards)} board(s). Delete them first.",
                resource={"kind": "subject", "id": subject_id, "name": subject.name},
                dependents=dependents,
            )
        shutil.rmtree(self.root / subject_id)

    def list_datasets(self, subject_id: str) -> list[DatasetSpec]:
        self.get_subject(subject_id)
        ds_dir = self.root / subject_id / "datasets"
        if not ds_dir.is_dir():
            return []
        return [DatasetSpec(**_load_yaml(p)) for p in sorted(ds_dir.glob("*.yaml"))]

    def get_dataset(self, subject_id: str, dataset_id: str) -> DatasetSpec:
        self.get_subject(subject_id)
        self._validate_code(dataset_id, "dataset_id")
        path = self.root / subject_id / "datasets" / f"{dataset_id}.yaml"
        if not path.is_file():
            raise AssetStoreError(f"Dataset not found: {subject_id}/{dataset_id}")
        return DatasetSpec(**_load_yaml(path))

    def upsert_dataset(self, subject_id: str, spec: DatasetSpec) -> Path:
        subject = self.get_subject(subject_id)
        self._validate_code(spec.id, "dataset_id")
        if spec.datasource:
            if not subject.has_datasource(spec.datasource):
                raise AssetStoreError(
                    f"Datasource '{spec.datasource}' is not authorized for subject '{subject_id}'. "
                    f"Allowed: {subject.all_datasources()}"
                )
        sem_code = self._validate_semantic_code(spec.code, "code")
        if sem_code:
            for existing in self.list_datasets(subject_id):
                if existing.id != spec.id and existing.code == sem_code:
                    raise AssetStoreError(
                        f"Dataset semantic code '{sem_code}' already exists under subject '{subject_id}'"
                    )
        effective_ds = None if spec.datasource == subject.datasource else (spec.datasource or None)
        normalized = spec.model_copy(update={"code": sem_code, "datasource": effective_ds})
        ds_dir = self.root / subject_id / "datasets"
        ds_dir.mkdir(parents=True, exist_ok=True)
        path = ds_dir / f"{spec.id}.yaml"
        path.write_text(
            yaml.safe_dump(normalized.model_dump(exclude_none=True), allow_unicode=True, sort_keys=False),
            encoding="utf-8",
        )
        return path

    def delete_dataset(self, subject_id: str, dataset_id: str) -> None:
        ds = self.get_dataset(subject_id, dataset_id)
        from slate_server.lineage import find_dataset_dependents

        dependents = find_dataset_dependents(self, subject_id, dataset_id)
        if dependents:
            board_names = ", ".join(f"{b['name']}({b['id']})" for b in dependents)
            raise DependencyConflictError(
                f"Cannot delete dataset '{ds.name}' ({dataset_id}): "
                f"still referenced by {len(dependents)} board(s): {board_names}",
                resource={"kind": "dataset", "id": dataset_id, "name": ds.name},
                dependents=dependents,
            )
        (self.root / subject_id / "datasets" / f"{dataset_id}.yaml").unlink()

    def list_boards(self, subject_id: str) -> list[BoardSpec]:
        self.get_subject(subject_id)
        boards_dir = self.root / subject_id / "boards"
        if not boards_dir.is_dir():
            return []
        return [BoardSpec(**_load_yaml(p)) for p in sorted(boards_dir.glob("*/board.yaml"))]

    def get_board(self, subject_id: str, board_id: str) -> tuple[BoardSpec, str]:
        self.get_subject(subject_id)
        self._validate_code(board_id, "board_id")
        b_dir = self.root / subject_id / "boards" / board_id
        spec_path = b_dir / "board.yaml"
        html_path = b_dir / "index.html"
        if not spec_path.is_file() or not html_path.is_file():
            raise AssetStoreError(f"Board not found: {subject_id}/{board_id}")
        return BoardSpec(**_load_yaml(spec_path)), html_path.read_text(encoding="utf-8")

    def put_board(self, subject_id: str, spec: BoardSpec, html: str) -> Path:
        self.get_subject(subject_id)
        board_id = spec.id or spec.code
        self._validate_code(board_id, "board_id")
        sem_code = self._validate_semantic_code(spec.code, "code")
        if sem_code:
            for existing in self.list_boards(subject_id):
                if existing.id != board_id and existing.code == sem_code:
                    raise AssetStoreError(
                        f"Board semantic code '{sem_code}' already exists under subject '{subject_id}'"
                    )
        violations = lint_board_html(html)
        if violations:
            raise AssetStoreError("Board HTML static check failed: " + "; ".join(violations))
        normalized = spec.model_copy(update={"id": board_id, "code": sem_code})
        b_dir = self.root / subject_id / "boards" / board_id
        b_dir.mkdir(parents=True, exist_ok=True)
        (b_dir / "board.yaml").write_text(
            yaml.safe_dump(normalized.model_dump(), allow_unicode=True, sort_keys=False),
            encoding="utf-8",
        )
        html_path = b_dir / "index.html"
        html_path.write_text(html, encoding="utf-8")
        return html_path

    def update_board_meta(
        self,
        subject_id: str,
        board_id: str,
        *,
        code: str | None = None,
        name: str | None = None,
        description: str | None = None,
        visibility: VisibilityType | None = None,
        allowlist: list[str] | None = None,
    ) -> BoardSpec:
        spec, _ = self.get_board(subject_id, board_id)
        updates: dict[str, Any] = {}
        if code is not None:
            sem_code = self._validate_semantic_code(code, "code")
            if sem_code:
                for existing in self.list_boards(subject_id):
                    if existing.id != spec.id and existing.code == sem_code:
                        raise AssetStoreError(
                            f"Board semantic code '{sem_code}' already exists under subject '{subject_id}'"
                        )
            updates["code"] = sem_code
        for k, v in {
            "name": name,
            "description": description,
            "visibility": visibility,
            "allowlist": allowlist,
        }.items():
            if v is not None:
                updates[k] = v

        updated = spec.model_copy(update=updates)
        spec_path = self.root / subject_id / "boards" / board_id / "board.yaml"
        spec_path.write_text(
            yaml.safe_dump(updated.model_dump(), allow_unicode=True, sort_keys=False),
            encoding="utf-8",
        )
        return updated

    def delete_board(self, subject_id: str, board_id: str) -> None:
        self.get_board(subject_id, board_id)
        shutil.rmtree(self.root / subject_id / "boards" / board_id)
