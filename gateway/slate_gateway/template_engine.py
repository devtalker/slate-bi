"""SQL template rendering: dynamic conditional blocks & typed parameter extraction.

Execution order (mandatory before AST parsing):
1. Render conditional comment blocks (`/*% if p_xxx %*/ ... /*% end %*/`)
   and optional bracket blocks (`{[ ... ${p_xxx} ... ]}`).
2. Strip regular SQL comments outside single-quoted string literals so doc comments
   never create phantom bind parameters while literal `'--'` or `'/*'` stays intact.
3. Extract `${p_xxx}` placeholders into ordered parameter bindings,
   replacing them in SQL with AST-safe sentinel tokens.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

COND_COMMENT_RE = re.compile(
    r"/\*%\s*if\s+([A-Za-z_][A-Za-z0-9_]*)\s*%\*/(.*?)/\*%\s*end\s*%\*/",
    re.DOTALL | re.IGNORECASE,
)
OPTIONAL_BRACKET_RE = re.compile(r"\{\[(.*?)\]\}", re.DOTALL)
# Matches '${p_xxx}' (quoted) or ${p_xxx} (bare)
PARAM_RE = re.compile(r"'?\$\{([A-Za-z_][A-Za-z0-9_]*)\}'?")
# Lexer: keep single-quoted SQL strings (with '' escapes) intact; strip -- and /* */ comments
COMMENT_OR_STRING_RE = re.compile(
    r"('(?:''|[^'])*')|(/\*[\s\S]*?\*/|--[^\n]*)"
)


class TemplateRenderError(ValueError):
    """Raised when required SQL parameters are missing or invalid."""


@dataclass(frozen=True)
class RenderedTemplate:
    sql_for_ast: str
    ordered_params: list[tuple[str, Any]]
    token_map: dict[str, Any]


def _is_present(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        return value.strip() != ""
    if isinstance(value, (list, tuple, set)):
        return len(value) > 0
    return True


def strip_sql_comments_safe(sql: str) -> str:
    """Strip `--` and `/* */` comments without touching single-quoted string literals."""
    return COMMENT_OR_STRING_RE.sub(lambda m: m.group(1) if m.group(1) is not None else " ", sql)


def render_sql_template(
    sql_template: str,
    params: dict[str, Any],
    declared_params: list[str] | None = None,
) -> RenderedTemplate:
    """Render optional SQL blocks and replace `${param}` with AST-safe sentinel tokens."""
    if not sql_template or not sql_template.strip():
        raise TemplateRenderError("SQL template is empty")

    # 1. Conditional comment blocks: /*% if p_xxx %*/ ... /*% end %*/
    def _eval_cond(match: re.Match[str]) -> str:
        name = match.group(1)
        body = match.group(2)
        return body if _is_present(params.get(name)) else " "

    sql = COND_COMMENT_RE.sub(_eval_cond, sql_template)

    # 2. Strip regular SQL comments safely (preserving string literals)
    sql = strip_sql_comments_safe(sql)

    # 3. Optional bracket blocks: {[ col = '${p_area}' ]}
    def _eval_optional(match: re.Match[str]) -> str:
        inner = match.group(1)
        inner_params = [m.group(1) for m in PARAM_RE.finditer(inner)]
        if inner_params and all(_is_present(params.get(p)) for p in inner_params):
            return inner
        return "1=1"

    sql = OPTIONAL_BRACKET_RE.sub(_eval_optional, sql)

    # 4. Extract `${param}` into ordered list + AST-safe sentinel placeholders
    declared_set = set(declared_params) if declared_params is not None else None
    ordered: list[tuple[str, Any]] = []
    token_map: dict[str, Any] = {}

    def _replace_param(match: re.Match[str]) -> str:
        key = match.group(1)
        if declared_set is not None and key not in declared_set:
            raise TemplateRenderError(f"Undeclared SQL parameter: {key}")
        if key not in params or params[key] is None:
            raise TemplateRenderError(f"Missing required SQL parameter: {key}")
        val = params[key]

        if isinstance(val, (list, tuple)):
            if not val:
                raise TemplateRenderError(f"List parameter cannot be empty: {key}")
            tokens = []
            for item in val:
                if isinstance(item, (dict, list, tuple)):
                    raise TemplateRenderError(f"Unsupported nested parameter value: {key}")
                idx = len(ordered)
                sentinel = f"__SLATE_P_{idx}__"
                ordered.append((key, item))
                token_map[sentinel] = item
                tokens.append(f"'{sentinel}'")
            return ", ".join(tokens)

        if isinstance(val, dict):
            raise TemplateRenderError(f"Unsupported dict parameter value: {key}")

        idx = len(ordered)
        sentinel = f"__SLATE_P_{idx}__"
        ordered.append((key, val))
        token_map[sentinel] = val
        return f"'{sentinel}'"

    sql_for_ast = PARAM_RE.sub(_replace_param, sql).strip()
    if sql_for_ast.endswith(";"):
        sql_for_ast = sql_for_ast[:-1].strip()

    return RenderedTemplate(
        sql_for_ast=sql_for_ast,
        ordered_params=ordered,
        token_map=token_map,
    )
