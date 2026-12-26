import { ElMessage, ElMessageBox } from "element-plus";
import { ApiError, type DependencyRef } from "../api/client";

const KIND_LABELS: Record<string, string> = {
  datasource: "数据源",
  subject: "分析主题",
  dataset: "数据集",
  board: "看板",
};

const SOURCE_LABELS: Record<string, string> = {
  declared: "board.yaml 声明",
  html: "index.html 代码调用",
  both: "声明 + 代码调用",
};

function escapeHtml(s: string): string {
  return s
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function renderDependentRow(dep: DependencyRef): string {
  const kindLabel = KIND_LABELS[dep.kind] || dep.kind;
  const extras: string[] = [];
  if (dep.table) extras.push(`引用表 ${dep.table}`);
  if (dep.datasource && !dep.table) extras.push(`数据源 ${dep.datasource}`);
  if (dep.source && SOURCE_LABELS[dep.source]) extras.push(SOURCE_LABELS[dep.source]);
  const extraHtml = extras.length
    ? `<span style="color:#64748b;font-size:12px;margin-left:6px;">(${escapeHtml(extras.join(" · "))})</span>`
    : "";
  return `
    <li style="padding:6px 10px;border-radius:6px;background:#f8fafc;border:1px solid #e2e8f0;margin-bottom:6px;display:flex;align-items:center;justify-content:space-between;gap:8px;">
      <span>
        <span style="display:inline-block;padding:1px 6px;border-radius:4px;background:#fee2e2;color:#b91c1c;font-size:11px;font-weight:600;margin-right:6px;">${escapeHtml(kindLabel)}</span>
        <strong style="color:#0f172a;font-size:13px;">${escapeHtml(dep.name || dep.id)}</strong>
        ${extraHtml}
      </span>
      <code style="font-size:11px;color:#64748b;">${escapeHtml(dep.id)}</code>
    </li>
  `;
}

export async function showDependencyBlockedDialog(
  err: unknown,
  fallbackMessage = "操作失败"
): Promise<void> {
  if (err instanceof ApiError && err.code === "DEPENDENCY_CONFLICT") {
    const deps = err.dependents || [];
    const listHtml = deps.length
      ? `<ul style="list-style:none;padding:0;margin:12px 0 0;max-height:240px;overflow-y:auto;">${deps
          .map(renderDependentRow)
          .join("")}</ul>`
      : "";
    const body = `
      <div style="font-size:13px;line-height:1.6;color:#334155;">
        <p style="margin:0 0 6px;color:#b91c1c;font-weight:600;">该资源仍被以下下游资产依赖，已禁止操作以防止看板或查询异常：</p>
        <p style="margin:0;color:#64748b;font-size:12px;">请先解除或删除下方的依赖关系后再重试。</p>
        ${listHtml}
      </div>
    `;
    await ElMessageBox.alert(body, "存在依赖引用，无法执行", {
      type: "error",
      dangerouslyUseHTMLString: true,
      confirmButtonText: "我知道了",
      customStyle: { maxWidth: "540px" },
    });
    return;
  }
  ElMessage.error(err instanceof Error ? err.message : fallbackMessage);
}
