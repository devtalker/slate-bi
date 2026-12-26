<template>
  <el-dialog
    :model-value="modelValue"
    :title="dialogTitle"
    width="960px"
    destroy-on-close
    class="lineage-dialog"
    @update:model-value="emit('update:modelValue', $event)"
  >
    <div v-loading="loading" class="lineage-body">
      <el-alert
        v-if="loadError"
        :title="loadError"
        type="error"
        show-icon
        :closable="false"
        style="margin-bottom: 12px;"
      />

      <template v-else-if="graph">
        <!-- Top summary bar -->
        <div class="summary-bar">
          <div class="summary-left">
            <span class="focus-badge">{{ kindLabel(graph.focus_node?.kind) }}</span>
            <strong class="focus-name">{{ graph.focus_node?.label }}</strong>
            <span class="focus-id mono">{{ graph.focus_node?.raw_id }}</span>
          </div>
          <div class="summary-stats">
            <span class="stat-pill">上游 <strong>{{ graph.summary.upstream_count ?? 0 }}</strong></span>
            <span class="stat-pill">下游 <strong>{{ graph.summary.downstream_count ?? 0 }}</strong></span>
            <span v-if="(graph.summary.broken_count ?? 0) > 0" class="stat-pill danger">
              断链异常 <strong>{{ graph.summary.broken_count }}</strong>
            </span>
            <span v-if="(graph.summary.warning_count ?? 0) > 0" class="stat-pill warn">
              隐式告警 <strong>{{ graph.summary.warning_count }}</strong>
            </span>
          </div>
        </div>

        <!-- 4-column Swimlane Lineage Graph -->
        <div ref="stageRef" class="lineage-stage">
          <svg
            v-if="stageSize.width > 0"
            class="edges-svg"
            :width="stageSize.width"
            :height="stageSize.height"
          >
            <defs>
              <marker id="arrow-ok" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
                <path d="M 0 1.5 L 8 5 L 0 8.5 z" fill="#94a3b8" />
              </marker>
              <marker id="arrow-active" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
                <path d="M 0 1.5 L 8 5 L 0 8.5 z" fill="#2563eb" />
              </marker>
              <marker id="arrow-warn" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
                <path d="M 0 1.5 L 8 5 L 0 8.5 z" fill="#d97706" />
              </marker>
              <marker id="arrow-broken" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
                <path d="M 0 1.5 L 8 5 L 0 8.5 z" fill="#dc2626" />
              </marker>
            </defs>
            <g v-for="(edge, idx) in renderedEdges" :key="idx">
              <path
                :d="edge.d"
                fill="none"
                :stroke="edgeStroke(edge)"
                :stroke-width="edge.highlighted ? 2.2 : 1.5"
                :stroke-dasharray="edge.status !== 'ok' ? '5 4' : undefined"
                :opacity="edge.dimmed ? 0.16 : 0.9"
                :marker-end="edgeMarker(edge)"
              />
            </g>
          </svg>

          <div class="lanes-grid">
            <div v-for="lane in lanes" :key="lane.kind" class="lane-col">
              <div class="lane-header">
                <component :is="lane.icon" :size="13" />
                <span>{{ lane.title }}</span>
                <span class="lane-count">{{ lane.nodes.length }}</span>
              </div>
              <div class="lane-nodes">
                <div
                  v-for="node in lane.nodes"
                  :key="node.id"
                  :ref="(el) => setNodeEl(node.id, el as HTMLElement | null)"
                  class="lineage-node"
                  :class="[
                    `kind-${node.kind}`,
                    {
                      focused: node.id === graph.focus_node_id,
                      highlighted: activeHighlightSet.size > 0 && activeHighlightSet.has(node.id),
                      dimmed: activeHighlightSet.size > 0 && !activeHighlightSet.has(node.id),
                      clickable: canNavigate(node),
                      'has-error': hasIssue(node, 'error'),
                      'has-warn': !hasIssue(node, 'error') && hasIssue(node, 'warning'),
                    },
                  ]"
                  @mouseenter="hoveredNodeId = node.id"
                  @mouseleave="hoveredNodeId = ''"
                  @click="onNodeClick(node)"
                >
                  <div class="node-top">
                    <span class="node-title" :title="node.label">{{ node.label }}</span>
                    <span v-if="node.id === graph.focus_node_id" class="current-tag">当前</span>
                  </div>
                  <div class="node-sub mono" :title="node.raw_id">{{ node.raw_id }}</div>
                  <div v-if="node.issues.length" class="node-issues">
                    <span
                      v-for="(iss, i) in node.issues"
                      :key="i"
                      class="issue-chip"
                      :class="iss.level"
                      :title="iss.message"
                    >
                      {{ shortIssueLabel(iss.code) }}
                    </span>
                  </div>
                </div>
                <div v-if="!lane.nodes.length" class="lane-empty">无</div>
              </div>
            </div>
          </div>
        </div>

        <!-- Issues detail panel -->
        <div v-if="allIssues.length" class="issues-panel">
          <div class="issues-title">依赖与健康诊断</div>
          <div
            v-for="(item, idx) in allIssues"
            :key="idx"
            class="issue-row"
            :class="item.level"
          >
            <span class="issue-node-tag">{{ item.nodeLabel }}</span>
            <span>{{ item.message }}</span>
          </div>
        </div>

        <div class="lineage-tip">
          悬停任意节点可高亮完整上下游链路；点击其他数据集或看板节点可直接跳转查看。
        </div>
      </template>
    </div>

    <template #footer>
      <el-button @click="emit('update:modelValue', false)">关闭</el-button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, ref, watch } from "vue";
import { Database, FileCode2, LayoutDashboard, Table2 } from "lucide-vue-next";
import {
  api,
  type LineageEdge,
  type LineageGraphResponse,
  type LineageNode,
} from "../api/client";

const props = defineProps<{
  modelValue: boolean;
  subjectId: string;
  focusNodeId: string;
  title?: string;
}>();

const emit = defineEmits<{
  (e: "update:modelValue", val: boolean): void;
  (e: "select-dataset", datasetId: string): void;
  (e: "select-board", boardId: string): void;
}>();

const loading = ref(false);
const loadError = ref("");
const graph = ref<LineageGraphResponse | null>(null);
const hoveredNodeId = ref("");

const stageRef = ref<HTMLElement | null>(null);
const nodeEls = new Map<string, HTMLElement>();
const stageSize = ref({ width: 0, height: 0 });
const edgeCoords = ref<
  Array<LineageEdge & { x1: number; y1: number; x2: number; y2: number }>
>([]);

let resizeObserver: ResizeObserver | null = null;

function setNodeEl(nodeId: string, el: HTMLElement | null) {
  if (el) nodeEls.set(nodeId, el);
  else nodeEls.delete(nodeId);
}

const dialogTitle = computed(() => props.title || "数据血缘与依赖分析");

const lanes = computed(() => {
  const nodes = graph.value?.nodes || [];
  return [
    { kind: "datasource", title: "数据源", icon: Database, nodes: nodes.filter((n) => n.kind === "datasource") },
    { kind: "table", title: "物理表", icon: Table2, nodes: nodes.filter((n) => n.kind === "table") },
    { kind: "dataset", title: "数据集", icon: FileCode2, nodes: nodes.filter((n) => n.kind === "dataset") },
    { kind: "board", title: "看板", icon: LayoutDashboard, nodes: nodes.filter((n) => n.kind === "board") },
  ];
});

const allIssues = computed(() => {
  const list: Array<{ nodeLabel: string; level: string; message: string }> = [];
  for (const n of graph.value?.nodes || []) {
    for (const iss of n.issues) {
      list.push({ nodeLabel: n.label, level: iss.level, message: iss.message });
    }
  }
  return list;
});

// Highlight connected upstream & downstream chain on hover
const activeHighlightSet = computed(() => {
  const target = hoveredNodeId.value;
  if (!target || !graph.value) return new Set<string>();
  const parents = new Map<string, string[]>();
  const children = new Map<string, string[]>();
  for (const e of graph.value.edges) {
    if (!children.has(e.source)) children.set(e.source, []);
    children.get(e.source)!.push(e.target);
    if (!parents.has(e.target)) parents.set(e.target, []);
    parents.get(e.target)!.push(e.source);
  }
  const visited = new Set<string>([target]);
  const walk = (map: Map<string, string[]>) => {
    const q = [target];
    while (q.length) {
      const cur = q.shift()!;
      for (const nxt of map.get(cur) || []) {
        if (!visited.has(nxt)) {
          visited.add(nxt);
          q.push(nxt);
        }
      }
    }
  };
  walk(parents);
  walk(children);
  return visited;
});

const renderedEdges = computed(() => {
  const hl = activeHighlightSet.value;
  return edgeCoords.value.map((e) => {
    const dx = Math.max(28, (e.x2 - e.x1) * 0.45);
    const d = `M ${e.x1} ${e.y1} C ${e.x1 + dx} ${e.y1}, ${e.x2 - dx} ${e.y2}, ${e.x2} ${e.y2}`;
    const highlighted = hl.size > 0 && hl.has(e.source) && hl.has(e.target);
    const dimmed = hl.size > 0 && !highlighted;
    return { ...e, d, highlighted, dimmed };
  });
});

function edgeStroke(e: { status: string; highlighted: boolean }) {
  if (e.status === "broken") return "#dc2626";
  if (e.status === "warning") return "#d97706";
  return e.highlighted ? "#2563eb" : "#94a3b8";
}

function edgeMarker(e: { status: string; highlighted: boolean }) {
  if (e.status === "broken") return "url(#arrow-broken)";
  if (e.status === "warning") return "url(#arrow-warn)";
  return e.highlighted ? "url(#arrow-active)" : "url(#arrow-ok)";
}

function kindLabel(kind?: string) {
  if (kind === "datasource") return "数据源";
  if (kind === "table") return "物理表";
  if (kind === "dataset") return "数据集";
  if (kind === "board") return "看板";
  return "资产";
}

function hasIssue(node: LineageNode, level: "error" | "warning" | "info") {
  return node.issues.some((i) => i.level === level);
}

function shortIssueLabel(code: string) {
  const map: Record<string, string> = {
    UNAUTHORIZED_TABLE: "未授权表",
    UNAUTHORIZED_DATASOURCE: "未授权源",
    MISSING_DATASET: "缺失数据集",
    UNDECLARED_DATASET: "隐式调用",
    SQL_PARSE_ERROR: "SQL 解析告警",
    ORPHAN_DATASET: "未引用",
  };
  return map[code] || code;
}

function canNavigate(node: LineageNode) {
  if (!graph.value || node.id === graph.value.focus_node_id) return false;
  if (node.kind === "dataset" && !node.meta?.missing) return true;
  if (node.kind === "board") return true;
  return false;
}

function onNodeClick(node: LineageNode) {
  if (!canNavigate(node)) return;
  if (node.kind === "dataset") {
    emit("update:modelValue", false);
    emit("select-dataset", node.raw_id);
  } else if (node.kind === "board") {
    emit("update:modelValue", false);
    emit("select-board", node.raw_id);
  }
}

function recomputeEdges() {
  const stage = stageRef.value;
  if (!stage || !graph.value) {
    edgeCoords.value = [];
    return;
  }
  const rect = stage.getBoundingClientRect();
  stageSize.value = { width: stage.scrollWidth, height: stage.scrollHeight };

  const coords: Array<LineageEdge & { x1: number; y1: number; x2: number; y2: number }> = [];
  for (const e of graph.value.edges) {
    const srcEl = nodeEls.get(e.source);
    const dstEl = nodeEls.get(e.target);
    if (!srcEl || !dstEl) continue;
    const sr = srcEl.getBoundingClientRect();
    const dr = dstEl.getBoundingClientRect();
    coords.push({
      ...e,
      x1: sr.right - rect.left + stage.scrollLeft,
      y1: sr.top - rect.top + sr.height / 2 + stage.scrollTop,
      x2: dr.left - rect.left + stage.scrollLeft - 3,
      y2: dr.top - rect.top + dr.height / 2 + stage.scrollTop,
    });
  }
  edgeCoords.value = coords;
}

async function fetchLineage() {
  if (!props.modelValue || !props.subjectId || !props.focusNodeId) return;
  loading.value = true;
  loadError.value = "";
  hoveredNodeId.value = "";
  nodeEls.clear();
  try {
    graph.value = await api.getSubjectLineage(props.subjectId, props.focusNodeId);
    await nextTick();
    // Wait one animation frame for dialog transition & layout settle
    requestAnimationFrame(() => {
      recomputeEdges();
      if (stageRef.value) {
        resizeObserver?.disconnect();
        resizeObserver = new ResizeObserver(() => recomputeEdges());
        resizeObserver.observe(stageRef.value);
      }
    });
  } catch (err) {
    graph.value = null;
    loadError.value = err instanceof Error ? err.message : "加载血缘信息失败";
  } finally {
    loading.value = false;
  }
}

watch(
  () => [props.modelValue, props.subjectId, props.focusNodeId],
  ([visible]) => {
    if (visible) fetchLineage();
    else resizeObserver?.disconnect();
  },
  { immediate: true }
);

onBeforeUnmount(() => {
  resizeObserver?.disconnect();
});
</script>

<style scoped>
.lineage-body {
  min-height: 220px;
}

.summary-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 10px 14px;
  background: var(--bg-canvas);
  border: 1px solid var(--border-subtle);
  border-radius: 10px;
  margin-bottom: 14px;
  flex-wrap: wrap;
}

.summary-left {
  display: flex;
  align-items: center;
  gap: 8px;
}

.focus-badge {
  font-size: 11px;
  font-weight: 600;
  padding: 2px 8px;
  border-radius: 999px;
  background: var(--accent-soft);
  color: var(--accent);
}

.focus-name {
  font-size: 14px;
  color: var(--text-primary);
}

.focus-id {
  font-size: 11.5px;
  color: var(--text-muted);
}

.summary-stats {
  display: flex;
  align-items: center;
  gap: 8px;
}

.stat-pill {
  font-size: 12px;
  color: var(--text-secondary);
  background: var(--bg-surface);
  border: 1px solid var(--border-subtle);
  padding: 2px 9px;
  border-radius: 999px;
}

.stat-pill.danger {
  background: #fef2f2;
  border-color: #fecaca;
  color: #b91c1c;
}

.stat-pill.warn {
  background: #fffbeb;
  border-color: #fde68a;
  color: #b45309;
}

.lineage-stage {
  position: relative;
  border: 1px solid var(--border-subtle);
  border-radius: 12px;
  background: linear-gradient(180deg, #fafbfc 0%, #f8fafc 100%);
  padding: 16px;
  overflow-x: auto;
}

.edges-svg {
  position: absolute;
  top: 0;
  left: 0;
  pointer-events: none;
  z-index: 1;
}

.lanes-grid {
  position: relative;
  z-index: 2;
  display: grid;
  grid-template-columns: repeat(4, minmax(180px, 1fr));
  gap: 36px;
}

.lane-col {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.lane-header {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  font-weight: 600;
  color: var(--text-secondary);
  padding: 0 4px 6px;
  border-bottom: 1px dashed var(--border-subtle);
}

.lane-count {
  margin-left: auto;
  font-size: 11px;
  padding: 0 6px;
  border-radius: 999px;
  background: var(--bg-subtle);
  color: var(--text-muted);
}

.lane-nodes {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.lineage-node {
  background: #fff;
  border: 1px solid var(--border-subtle);
  border-radius: 9px;
  padding: 9px 11px;
  box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
  transition: all 0.15s ease;
}

.lineage-node.clickable {
  cursor: pointer;
}

.lineage-node.clickable:hover {
  border-color: var(--accent);
  box-shadow: 0 4px 10px rgba(37, 99, 235, 0.1);
}

.lineage-node.focused {
  border-color: var(--accent);
  background: #eff6ff;
  box-shadow: 0 0 0 2px rgba(37, 99, 235, 0.16);
}

.lineage-node.highlighted {
  border-color: var(--accent);
}

.lineage-node.dimmed {
  opacity: 0.24;
}

.lineage-node.has-error {
  border-color: #f87171;
  background: #fef2f2;
}

.lineage-node.has-warn {
  border-color: #fbbf24;
  background: #fffbeb;
}

.node-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
}

.node-title {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--text-primary);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.current-tag {
  flex-shrink: 0;
  font-size: 10px;
  font-weight: 600;
  padding: 1px 5px;
  border-radius: 4px;
  background: var(--accent);
  color: #fff;
}

.node-sub {
  margin-top: 3px;
  font-size: 11px;
  color: var(--text-muted);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.node-issues {
  margin-top: 6px;
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}

.issue-chip {
  font-size: 10px;
  padding: 1px 5px;
  border-radius: 4px;
  font-weight: 500;
}

.issue-chip.error {
  background: #fee2e2;
  color: #b91c1c;
}

.issue-chip.warning {
  background: #fef3c7;
  color: #b45309;
}

.issue-chip.info {
  background: #f1f5f9;
  color: #475569;
}

.lane-empty {
  font-size: 12px;
  color: var(--text-muted);
  text-align: center;
  padding: 14px 0;
  border: 1px dashed var(--border-subtle);
  border-radius: 8px;
}

.issues-panel {
  margin-top: 12px;
  padding: 10px 12px;
  border-radius: 9px;
  background: #fff;
  border: 1px solid var(--border-subtle);
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.issues-title {
  font-size: 12px;
  font-weight: 600;
  color: var(--text-secondary);
}

.issue-row {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 12px;
  padding: 5px 8px;
  border-radius: 6px;
}

.issue-row.error {
  background: #fef2f2;
  color: #b91c1c;
}

.issue-row.warning {
  background: #fffbeb;
  color: #b45309;
}

.issue-row.info {
  background: #f8fafc;
  color: #475569;
}

.issue-node-tag {
  font-weight: 600;
  flex-shrink: 0;
}

.lineage-tip {
  margin-top: 10px;
  font-size: 12px;
  color: var(--text-muted);
}
</style>
