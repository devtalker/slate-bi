<template>
  <div class="page-shell">
    <div class="page-head">
      <div>
        <h1 class="page-title">工作台概览</h1>
        <p class="page-desc">清晰掌握 SlateBI 的资产层级（数据源 → 分析主题 → 数据集 ↔ 看板）与查询审计动态</p>
      </div>
      <div class="head-actions">
        <el-button @click="router.push('/console/datasources')">管理数据源</el-button>
        <el-button type="primary" @click="router.push('/console/subjects')">进入分析主题</el-button>
      </div>
    </div>

    <!-- Architecture Flow Strip -->
    <div class="surface-card flow-card" v-loading="loading">
      <div class="flow-step" @click="router.push('/console/datasources')">
        <div class="flow-icon blue"><Database :size="18" /></div>
        <div>
          <div class="flow-label">1. 数据源</div>
          <div class="flow-num">{{ overview?.counts.datasources ?? 0 }}</div>
        </div>
      </div>
      <ArrowRight :size="18" class="flow-arrow" />
      <div class="flow-step" @click="router.push('/console/subjects')">
        <div class="flow-icon indigo"><Blocks :size="18" /></div>
        <div>
          <div class="flow-label">2. 分析主题</div>
          <div class="flow-num">{{ overview?.counts.subjects ?? 0 }}</div>
        </div>
      </div>
      <ArrowRight :size="18" class="flow-arrow" />
      <div class="flow-step" @click="router.push('/console/subjects')">
        <div class="flow-icon teal"><Table2 :size="18" /></div>
        <div>
          <div class="flow-label">3. 可复用数据集</div>
          <div class="flow-num">{{ overview?.counts.datasets ?? 0 }}</div>
        </div>
      </div>
      <ArrowRight :size="18" class="flow-arrow" />
      <div class="flow-step" @click="router.push('/portal')">
        <div class="flow-icon amber"><Presentation :size="18" /></div>
        <div>
          <div class="flow-label">4. 已发布看板</div>
          <div class="flow-num">{{ overview?.counts.boards ?? 0 }}</div>
        </div>
      </div>
    </div>

    <div class="overview-split">
      <!-- Left: Recent Audit Logs from SQLite meta_db -->
      <div class="surface-card panel">
        <div class="panel-head">
          <div>
            <span class="panel-title">近期查询审计</span>
            <el-tag size="small" type="info" effect="plain" style="margin-left: 8px;">SQLite 元数据库</el-tag>
          </div>
          <el-button link type="primary" @click="loadData">刷新</el-button>
        </div>
        <el-table v-if="auditLogs.length" :data="auditLogs" size="small" stripe>
          <el-table-column prop="action" label="动作" width="110">
            <template #default="{ row }">
              <el-tag size="small" :type="row.action === 'sql_trial' ? 'warning' : 'primary'" effect="light">
                {{ row.action === "sql_trial" ? "SQL 试跑" : "数据集查询" }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="主题 / 数据集" min-width="150" show-overflow-tooltip>
            <template #default="{ row }">
              <span class="mono">{{ row.subject_code }}{{ row.dataset_id ? ` / ${row.dataset_id}` : "" }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="row_count" label="行数" width="68" align="right" />
          <el-table-column prop="elapsed_ms" label="耗时" width="76" align="right">
            <template #default="{ row }">{{ row.elapsed_ms }} ms</template>
          </el-table-column>
          <el-table-column prop="created_at" label="时间 (UTC)" width="150" />
        </el-table>
        <el-empty v-else description="暂无查询审计记录，打开看板或试跑 SQL 后会自动落库" :image-size="56" />
      </div>

      <!-- Right: Quick Boards + MCP -->
      <div class="right-stack">
        <div class="surface-card panel">
          <div class="panel-head">
            <span class="panel-title">快速进入看板</span>
            <el-button link type="primary" @click="router.push('/console/subjects')">按主题管理</el-button>
          </div>
          <div v-if="boards.length" class="board-list">
            <div
              v-for="b in boards"
              :key="`${b.subject_id || b.subject_code}/${b.id}`"
              class="board-row"
              @click="router.push(`/portal/${b.subject_id || b.subject_code}/${b.id}`)"
            >
              <div class="board-row-main">
                <div class="board-row-name">{{ b.name }}</div>
                <div class="board-row-sub">{{ b.subject_name }} · {{ b.datasets.length }} 个数据集</div>
              </div>
              <el-tag size="small" :type="visibilityType(b.visibility)" effect="light">
                {{ visibilityLabel(b.visibility) }}
              </el-tag>
            </div>
          </div>
          <el-empty v-else description="暂无看板" :image-size="50" />
        </div>

        <div class="surface-card panel">
          <div class="panel-head">
            <span class="panel-title">MCP 端点</span>
            <el-button link type="primary" @click="router.push('/console/mcp')">完整配置</el-button>
          </div>
          <div class="endpoint-box">
            <span class="mono endpoint-url">{{ overview?.mcp.endpoint || "http://127.0.0.1:8000/mcp" }}</span>
            <el-button size="small" text type="primary" @click="copyEndpoint">复制</el-button>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from "vue";
import { useRouter } from "vue-router";
import { ElMessage } from "element-plus";
import { ArrowRight, Blocks, Database, Presentation, Table2 } from "lucide-vue-next";
import {
  api,
  type AuditLogItem,
  type BoardItem,
  type OverviewResponse,
  type VisibilityType,
} from "../api/client";

const router = useRouter();
const loading = ref(false);
const overview = ref<OverviewResponse | null>(null);
const boards = ref<BoardItem[]>([]);
const auditLogs = ref<AuditLogItem[]>([]);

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

async function loadData() {
  loading.value = true;
  try {
    const [ov, bRes, aRes] = await Promise.all([
      api.getOverview(),
      api.listBoards(),
      api.listAuditLogs(12),
    ]);
    overview.value = ov;
    boards.value = bRes.boards;
    auditLogs.value = aRes.logs;
  } catch (err) {
    ElMessage.error(err instanceof Error ? err.message : "加载概览失败");
  } finally {
    loading.value = false;
  }
}

onMounted(loadData);
</script>

<style scoped>
.head-actions {
  display: flex;
  gap: 10px;
}

.flow-card {
  padding: 16px 20px;
  margin-bottom: 18px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
}

.flow-step {
  flex: 1;
  min-width: 140px;
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 10px 12px;
  border-radius: 10px;
  cursor: pointer;
  transition: background 0.14s ease;
}

.flow-step:hover {
  background: var(--bg-canvas);
}

.flow-arrow {
  color: var(--border-strong);
  flex-shrink: 0;
}

.flow-icon {
  width: 40px;
  height: 40px;
  border-radius: 10px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.flow-icon.blue { background: #eff6ff; color: #2563eb; }
.flow-icon.indigo { background: #eef2ff; color: #4f46e5; }
.flow-icon.teal { background: #f0fdfa; color: #0d9488; }
.flow-icon.amber { background: #fffbeb; color: #d97706; }

.flow-label {
  font-size: 12px;
  color: var(--text-muted);
  white-space: nowrap;
}

.flow-num {
  font-size: 22px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
}

.overview-split {
  display: grid;
  grid-template-columns: 1.45fr 1fr;
  gap: 16px;
  align-items: start;
}

.right-stack {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.panel {
  padding: 18px 20px;
  min-width: 0;
}

.panel-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 12px;
}

.panel-title {
  font-size: 15px;
  font-weight: 600;
}

.board-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.board-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 10px 12px;
  border: 1px solid var(--border-subtle);
  border-radius: 9px;
  cursor: pointer;
  transition: all 0.14s ease;
}

.board-row:hover {
  border-color: var(--accent);
  background: var(--accent-soft);
}

.board-row-main {
  min-width: 0;
}

.board-row-name {
  font-size: 13.5px;
  font-weight: 600;
}

.board-row-sub {
  font-size: 11.5px;
  color: var(--text-muted);
  margin-top: 2px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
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
}

.endpoint-url {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

@media (max-width: 1100px) {
  .overview-split { grid-template-columns: 1fr; }
  .flow-arrow { display: none; }
}
</style>
