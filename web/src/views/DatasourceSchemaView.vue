<template>
  <div class="page-shell">
    <div class="breadcrumb-row">
      <button class="back-btn" @click="router.push('/console/datasources')">
        <ArrowLeft :size="15" />返回数据源列表
      </button>
    </div>

    <div class="surface-card ds-banner">
      <div class="banner-left">
        <div class="banner-title-line">
          <Database :size="18" class="banner-icon" />
          <h1 class="banner-title mono">{{ dsName }}</h1>
          <el-tag v-if="dsDetail" size="small" effect="light">{{ dsDetail.dialect }}</el-tag>
          <el-tag v-if="dsDetail?.is_builtin" size="small" type="info" effect="plain">内置</el-tag>
        </div>
        <div class="banner-sub mono">{{ dsDetail?.summary || dsDetail?.description || "表列表与字段结构浏览器" }}</div>
      </div>
      <div class="banner-actions">
        <el-button size="small" :loading="testing" @click="runTest">测试连接</el-button>
        <el-button size="small" @click="loadTables">刷新表列表</el-button>
      </div>
    </div>

    <div class="schema-workspace">
      <!-- Left: Table List -->
      <div class="surface-card tables-pane">
        <div class="pane-head">
          <span class="pane-title">数据表（{{ tables.length }}）</span>
        </div>
        <el-input
          v-model="tableKeyword"
          size="small"
          clearable
          placeholder="输入表名关键字后回车..."
          style="margin-bottom: 10px;"
          @keyup.enter="loadTables"
          @clear="loadTables"
        />
        <div v-loading="loadingTables" class="table-list">
          <button
            v-for="t in tables"
            :key="t.table"
            class="table-btn"
            :class="{ active: selectedTable === t.table }"
            @click="selectTable(t.table)"
          >
            <Table2 :size="14" />
            <span class="mono">{{ t.table }}</span>
          </button>
          <el-empty v-if="!loadingTables && !tables.length" description="未找到匹配的数据表" :image-size="52" />
        </div>
      </div>

      <!-- Right: Columns Schema Table -->
      <div class="surface-card cols-pane">
        <div class="pane-head">
          <div class="cols-title-wrap">
            <span class="pane-title">字段结构</span>
            <span v-if="selectedTable" class="selected-table mono">{{ selectedTable }}</span>
          </div>
          <div class="cols-actions">
            <span v-if="columns.length" class="col-count">共 {{ columns.length }} 列</span>
            <el-button v-if="selectedTable" size="small" text type="primary" @click="copyTableName">
              复制表名
            </el-button>
          </div>
        </div>

        <el-table
          v-if="selectedTable"
          v-loading="loadingCols"
          :data="columns"
          size="small"
          stripe
          border
          height="540"
        >
          <el-table-column type="index" label="#" width="52" align="center" />
          <el-table-column prop="name" label="字段名" min-width="180">
            <template #default="{ row }"><span class="mono">{{ row.name }}</span></template>
          </el-table-column>
          <el-table-column prop="type" label="数据类型" min-width="160">
            <template #default="{ row }"><el-tag size="small" type="info" effect="plain">{{ row.type }}</el-tag></template>
          </el-table-column>
          <el-table-column prop="nullable" label="可空" width="76" align="center">
            <template #default="{ row }">{{ row.nullable ? "是" : "否" }}</template>
          </el-table-column>
          <el-table-column prop="comment" label="字段注释" min-width="160" show-overflow-tooltip />
        </el-table>
        <el-empty v-else description="请在左侧选择一张数据表查看字段结构" :image-size="68" />
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { ElMessage } from "element-plus";
import { ArrowLeft, Database, Table2 } from "lucide-vue-next";
import { api, type ColumnItem, type DatasourceItem, type TableItem } from "../api/client";

const route = useRoute();
const router = useRouter();
const dsName = computed(() => String(route.params.name || ""));

const dsDetail = ref<DatasourceItem | null>(null);
const testing = ref(false);
const tableKeyword = ref("");
const loadingTables = ref(false);
const tables = ref<TableItem[]>([]);
const selectedTable = ref("");
const loadingCols = ref(false);
const columns = ref<ColumnItem[]>([]);

async function loadPage() {
  if (!dsName.value) return;
  try {
    dsDetail.value = await api.getDatasource(dsName.value);
  } catch (err) {
    ElMessage.error(err instanceof Error ? err.message : "加载数据源详情失败");
  }
  await loadTables();
}

async function loadTables() {
  if (!dsName.value) return;
  loadingTables.value = true;
  try {
    const res = await api.listTables(dsName.value, tableKeyword.value);
    tables.value = res.tables;
    if (res.tables.length) {
      await selectTable(res.tables[0].table);
    } else {
      selectedTable.value = "";
      columns.value = [];
    }
  } catch (err) {
    tables.value = [];
    ElMessage.error(err instanceof Error ? err.message : "加载表列表失败");
  } finally {
    loadingTables.value = false;
  }
}

async function selectTable(table: string) {
  selectedTable.value = table;
  loadingCols.value = true;
  try {
    const res = await api.describeTable(dsName.value, table);
    columns.value = res.columns;
  } catch (err) {
    columns.value = [];
    ElMessage.error(err instanceof Error ? err.message : "读取字段结构失败");
  } finally {
    loadingCols.value = false;
  }
}

async function runTest() {
  testing.value = true;
  try {
    const res = await api.testDatasource(dsName.value);
    if (res.ok) ElMessage.success(`${dsName.value} 连通正常（${res.elapsed_ms} ms）`);
    else ElMessage.error(`连接失败：${res.error}`);
  } catch (err) {
    ElMessage.error(err instanceof Error ? err.message : "测试连接失败");
  } finally {
    testing.value = false;
  }
}

async function copyTableName() {
  if (!selectedTable.value) return;
  await navigator.clipboard.writeText(selectedTable.value);
  ElMessage.success(`已复制表名 ${selectedTable.value}`);
}

watch(dsName, loadPage);
onMounted(loadPage);
</script>

<style scoped>
.breadcrumb-row {
  margin-bottom: 12px;
}

.back-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  border: 0;
  background: transparent;
  color: var(--text-secondary);
  font-size: 13px;
  font-weight: 500;
  cursor: pointer;
  padding: 4px 0;
}

.back-btn:hover { color: var(--accent); }

.ds-banner {
  padding: 16px 20px;
  margin-bottom: 16px;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.banner-title-line {
  display: flex;
  align-items: center;
  gap: 9px;
}

.banner-icon { color: var(--accent); }
.banner-title { margin: 0; font-size: 18px; font-weight: 700; }
.banner-sub { margin-top: 5px; font-size: 12.5px; color: var(--text-muted); }
.banner-actions { display: flex; gap: 8px; }

.schema-workspace {
  display: grid;
  grid-template-columns: 280px minmax(0, 1fr);
  gap: 16px;
  align-items: start;
}

.tables-pane,
.cols-pane {
  padding: 16px;
  min-width: 0;
}

.pane-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 12px;
}

.pane-title {
  font-size: 14px;
  font-weight: 600;
}

.cols-title-wrap {
  display: flex;
  align-items: center;
  gap: 10px;
}

.selected-table {
  font-size: 12.5px;
  background: var(--accent-soft);
  color: var(--accent);
  padding: 2px 9px;
  border-radius: 6px;
  font-weight: 600;
}

.cols-actions {
  display: flex;
  align-items: center;
  gap: 8px;
}

.col-count {
  font-size: 12px;
  color: var(--text-muted);
}

.table-list {
  height: 500px;
  overflow-y: auto;
  border: 1px solid var(--border-subtle);
  border-radius: 8px;
  padding: 6px;
}

.table-btn {
  width: 100%;
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 10px;
  border: 0;
  border-radius: 7px;
  background: transparent;
  color: var(--text-secondary);
  font-size: 12.5px;
  cursor: pointer;
  text-align: left;
}

.table-btn:hover { background: var(--bg-subtle); color: var(--text-primary); }
.table-btn.active { background: var(--accent-soft); color: var(--accent); font-weight: 600; }

@media (max-width: 960px) {
  .schema-workspace { grid-template-columns: 1fr; }
}
</style>
