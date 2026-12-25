<template>
  <div class="page-shell">
    <div class="page-head">
      <div>
        <h1 class="page-title">工作台概览</h1>
        <p class="page-desc">SlateBI 统一数据网关、分析主题、可复用数据集与 MCP 协同开发总览</p>
      </div>
      <div class="head-actions">
        <el-button @click="router.push('/console/datasets')">打开 SQL 工作台</el-button>
        <el-button type="primary" @click="router.push('/console/mcp')">配置 MCP 接入</el-button>
      </div>
    </div>

    <div class="stat-grid" v-loading="loading">
      <div class="surface-card stat-card" @click="router.push('/console/datasources')">
        <div class="stat-icon blue"><Database :size="18" /></div>
        <div class="stat-body">
          <div class="stat-label">已配置数据源</div>
          <div class="stat-value">{{ overview?.counts.datasources ?? 0 }}</div>
        </div>
      </div>
      <div class="surface-card stat-card" @click="router.push('/console/subjects')">
        <div class="stat-icon indigo"><Blocks :size="18" /></div>
        <div class="stat-body">
          <div class="stat-label">分析主题</div>
          <div class="stat-value">{{ overview?.counts.subjects ?? 0 }}</div>
        </div>
      </div>
      <div class="surface-card stat-card" @click="router.push('/console/datasets')">
        <div class="stat-icon teal"><Table2 :size="18" /></div>
        <div class="stat-body">
          <div class="stat-label">可复用数据集</div>
          <div class="stat-value">{{ overview?.counts.datasets ?? 0 }}</div>
        </div>
      </div>
      <div class="surface-card stat-card" @click="router.push('/console/boards')">
        <div class="stat-icon amber"><Presentation :size="18" /></div>
        <div class="stat-body">
          <div class="stat-label">已发布看板</div>
          <div class="stat-value">{{ overview?.counts.boards ?? 0 }}</div>
        </div>
      </div>
    </div>

    <div class="overview-split">
      <div class="surface-card panel">
        <div class="panel-head">
          <span class="panel-title">已发布看板</span>
          <el-button link type="primary" @click="router.push('/console/boards')">全部管理</el-button>
        </div>
        <div v-if="boards.length" class="board-cards">
          <div
            v-for="b in boards"
            :key="`${b.subject_code}/${b.code}`"
            class="board-mini-card"
            @click="router.push(`/portal/${b.subject_code}/${b.code}`)"
          >
            <div class="board-mini-top">
              <span class="board-mini-name">{{ b.name }}</span>
              <el-tag size="small" :type="visibilityType(b.visibility)" effect="light">
                {{ visibilityLabel(b.visibility) }}
              </el-tag>
            </div>
            <p class="board-mini-desc">{{ b.description || "暂无描述" }}</p>
            <div class="board-mini-meta">
              <span>{{ b.subject_name }}</span>
              <span>{{ b.datasets.length }} 个数据集</span>
            </div>
          </div>
        </div>
        <el-empty v-else description="暂无看板" :image-size="64" />
      </div>

      <div class="surface-card panel">
        <div class="panel-head">
          <span class="panel-title">MCP 端点与开发指引</span>
          <el-tag type="success" size="small" effect="light" round>Streamable HTTP</el-tag>
        </div>
        <p class="panel-desc">
          将 Claude Code、Cursor 或 Codex 连接到以下无状态 MCP 端点，即可直接探查 Schema、试跑受治理 SQL、沉淀可复用 Dataset 并发布无 SQL 看板。
        </p>
        <div class="endpoint-box">
          <span class="mono">{{ overview?.mcp.endpoint || "http://127.0.0.1:8000/mcp" }}</span>
          <el-button size="small" text type="primary" @click="copyEndpoint">复制</el-button>
        </div>
        <div class="workflow-steps">
          <div class="wf-step"><span class="wf-num">1</span>在「数据源与 Schema」确认目标表与字段</div>
          <div class="wf-step"><span class="wf-num">2</span>在「分析主题」配置表白名单（Fail-Closed）</div>
          <div class="wf-step"><span class="wf-num">3</span>通过 SQL 工作台或 AI Agent 沉淀 Dataset 并发布 Board</div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from "vue";
import { useRouter } from "vue-router";
import { ElMessage } from "element-plus";
import { Blocks, Database, Presentation, Table2 } from "lucide-vue-next";
import { api, type BoardItem, type OverviewResponse, type VisibilityType } from "../api/client";

const router = useRouter();
const loading = ref(false);
const overview = ref<OverviewResponse | null>(null);
const boards = ref<BoardItem[]>([]);

function visibilityLabel(v: VisibilityType) {
  if (v === "authenticated") return "全员可见";
  if (v === "allowlist") return "白名单";
  return "仅创建者";
}

function visibilityType(v: VisibilityType) {
  if (v === "authenticated") return "success";
  if (v === "allowlist") return "warning";
  return "info";
}

async function copyEndpoint() {
  const text = overview.value?.mcp.endpoint || `${window.location.origin}/mcp`;
  await navigator.clipboard.writeText(text);
  ElMessage.success("已复制 MCP 端点地址");
}

onMounted(async () => {
  loading.value = true;
  try {
    const [ov, bRes] = await Promise.all([api.getOverview(), api.listBoards()]);
    overview.value = ov;
    boards.value = bRes.boards;
  } catch (err) {
    ElMessage.error(err instanceof Error ? err.message : "加载概览失败");
  } finally {
    loading.value = false;
  }
});
</script>

<style scoped>
.head-actions {
  display: flex;
  gap: 10px;
}

.stat-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 14px;
  margin-bottom: 20px;
}

.stat-card {
  padding: 18px 20px;
  display: flex;
  align-items: center;
  gap: 14px;
  cursor: pointer;
  transition: transform 0.15s ease, border-color 0.15s ease;
}

.stat-card:hover {
  transform: translateY(-1px);
  border-color: var(--accent-border);
}

.stat-icon {
  width: 42px;
  height: 42px;
  border-radius: 10px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.stat-icon.blue { background: #eff6ff; color: #2563eb; }
.stat-icon.indigo { background: #eef2ff; color: #4f46e5; }
.stat-icon.teal { background: #f0fdfa; color: #0d9488; }
.stat-icon.amber { background: #fffbeb; color: #d97706; }

.stat-label {
  font-size: 12.5px;
  color: var(--text-muted);
  white-space: nowrap;
}

.stat-value {
  font-size: 26px;
  font-weight: 700;
  line-height: 1.25;
  margin-top: 2px;
  font-variant-numeric: tabular-nums;
}

.overview-split {
  display: grid;
  grid-template-columns: 1.45fr 1fr;
  gap: 16px;
}

.panel {
  padding: 18px 20px;
}

.panel-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 14px;
}

.panel-title {
  font-size: 15px;
  font-weight: 600;
}

.panel-desc {
  margin: 0 0 14px;
  font-size: 13px;
  color: var(--text-secondary);
  line-height: 1.6;
}

.board-cards {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}

.board-mini-card {
  border: 1px solid var(--border-subtle);
  border-radius: 10px;
  padding: 14px;
  cursor: pointer;
  transition: all 0.15s ease;
  background: #fcfdff;
}

.board-mini-card:hover {
  border-color: var(--accent);
  background: var(--accent-soft);
}

.board-mini-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.board-mini-name {
  font-size: 14px;
  font-weight: 600;
  color: var(--text-primary);
}

.board-mini-desc {
  margin: 8px 0 10px;
  font-size: 12px;
  color: var(--text-muted);
  line-height: 1.5;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.board-mini-meta {
  display: flex;
  justify-content: space-between;
  gap: 8px;
  font-size: 11.5px;
  color: var(--text-secondary);
}

.board-mini-meta span:first-child {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.board-mini-meta span:last-child {
  white-space: nowrap;
  flex-shrink: 0;
}

.endpoint-box {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  background: var(--bg-subtle);
  border: 1px solid var(--border-subtle);
  border-radius: 8px;
  padding: 8px 12px;
  font-size: 12.5px;
  margin-bottom: 16px;
}

.workflow-steps {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.wf-step {
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: 13px;
  color: var(--text-secondary);
}

.wf-num {
  width: 22px;
  height: 22px;
  border-radius: 6px;
  background: var(--accent-soft);
  color: var(--accent);
  font-size: 12px;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

@media (max-width: 1200px) {
  .stat-grid { grid-template-columns: repeat(2, 1fr); }
  .overview-split { grid-template-columns: 1fr; }
}
</style>
