<template>
  <div class="page-shell">
    <div class="page-head">
      <div>
        <h1 class="page-title">数据源与 Schema 浏览器</h1>
        <p class="page-desc">检查已配置的数据源连通性，在线探查物理表与字段结构</p>
      </div>
      <el-button @click="loadDatasources">刷新列表</el-button>
    </div>

    <div class="ds-layout">
      <!-- Left: Datasources -->
      <div class="surface-card ds-list-card">
        <div class="card-subhead">数据源（{{ datasources.length }}）</div>
        <div class="ds-items">
          <div
            v-for="ds in datasources"
            :key="ds.name"
            class="ds-item"
            :class="{ active: selectedDs === ds.name }"
            @click="selectDatasource(ds.name)"
          >
            <div class="ds-item-top">
              <div class="ds-name">
                <Database :size="15" />
                <span class="mono">{{ ds.name }}</span>
              </div>
              <el-tag size="small" effect="light">{{ ds.dialect }}</el-tag>
            </div>
            <div class="ds-item-bottom">
              <span class="ds-meta">参数风格：{{ ds.placeholder_style }}</span>
              <el-button
                size="small"
                text
                type="primary"
                :loading="testingName === ds.name"
                @click.stop="runTest(ds.name)"
              >
                测试连接
              </el-button>
            </div>
            <div v-if="testResults[ds.name]" class="test-badge" :class="testResults[ds.name].ok ? 'ok' : 'fail'">
              <template v-if="testResults[ds.name].ok">
                连通正常 · {{ testResults[ds.name].elapsed_ms }} ms（抽样 {{ testResults[ds.name].sample_table_count }} 张表）
              </template>
              <template v-else>
                连接失败：{{ testResults[ds.name].error }}
              </template>
            </div>
          </div>
        </div>
      </div>

      <!-- Right: Tables & Columns -->
      <div class="surface-card schema-card">
        <div class="schema-split">
          <div class="tables-pane">
            <div class="pane-head">
              <span class="pane-title">表列表</span>
              <el-input
                v-model="tableKeyword"
                size="small"
                clearable
                placeholder="筛选表名..."
                style="width: 170px;"
                @keyup.enter="loadTables"
                @clear="loadTables"
              />
            </div>
            <div v-loading="loadingTables" class="table-list">
              <button
                v-for="t in tables"
                :key="t.table"
                class="table-row-btn"
                :class="{ active: selectedTable === t.table }"
                @click="selectTable(t.table)"
              >
                <Table2 :size="14" />
                <span class="mono">{{ t.table }}</span>
              </button>
              <el-empty v-if="!loadingTables && !tables.length" description="未找到数据表" :image-size="54" />
            </div>
          </div>

          <div class="cols-pane">
            <div class="pane-head">
              <span class="pane-title">
                字段结构
                <span v-if="selectedTable" class="mono selected-tbl">{{ selectedTable }}</span>
              </span>
              <span v-if="columns.length" class="col-count">{{ columns.length }} 列</span>
            </div>
            <el-table
              v-if="selectedTable"
              v-loading="loadingCols"
              :data="columns"
              size="small"
              stripe
              border
              height="480"
            >
              <el-table-column prop="name" label="字段名" min-width="150">
                <template #default="{ row }"><span class="mono">{{ row.name }}</span></template>
              </el-table-column>
              <el-table-column prop="type" label="数据类型" min-width="140">
                <template #default="{ row }"><el-tag size="small" type="info" effect="plain">{{ row.type }}</el-tag></template>
              </el-table-column>
              <el-table-column prop="nullable" label="可空" width="76" align="center">
                <template #default="{ row }">{{ row.nullable ? "是" : "否" }}</template>
              </el-table-column>
              <el-table-column prop="comment" label="注释" min-width="140" show-overflow-tooltip />
            </el-table>
            <el-empty v-else description="点击左侧表名查看字段结构" :image-size="68" />
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from "vue";
import { ElMessage } from "element-plus";
import { Database, Table2 } from "lucide-vue-next";
import {
  api,
  type ColumnItem,
  type DatasourceItem,
  type DatasourceTestResult,
  type TableItem,
} from "../api/client";

const datasources = ref<DatasourceItem[]>([]);
const selectedDs = ref("");
const testingName = ref("");
const testResults = ref<Record<string, DatasourceTestResult>>({});

const tableKeyword = ref("");
const loadingTables = ref(false);
const tables = ref<TableItem[]>([]);
const selectedTable = ref("");
const loadingCols = ref(false);
const columns = ref<ColumnItem[]>([]);

async function loadDatasources() {
  try {
    const res = await api.listDatasources();
    datasources.value = res.datasources;
    if (!selectedDs.value && res.datasources.length) {
      await selectDatasource(res.datasources[0].name);
    }
  } catch (err) {
    ElMessage.error(err instanceof Error ? err.message : "加载数据源失败");
  }
}

async function selectDatasource(name: string) {
  selectedDs.value = name;
  selectedTable.value = "";
  columns.value = [];
  await loadTables();
}

async function loadTables() {
  if (!selectedDs.value) return;
  loadingTables.value = true;
  try {
    const res = await api.listTables(selectedDs.value, tableKeyword.value);
    tables.value = res.tables;
    if (res.tables.length && !selectedTable.value) {
      await selectTable(res.tables[0].table);
    }
  } catch (err) {
    tables.value = [];
    ElMessage.error(err instanceof Error ? err.message : "读取表列表失败");
  } finally {
    loadingTables.value = false;
  }
}

async function selectTable(table: string) {
  selectedTable.value = table;
  loadingCols.value = true;
  try {
    const res = await api.describeTable(selectedDs.value, table);
    columns.value = res.columns;
  } catch (err) {
    columns.value = [];
    ElMessage.error(err instanceof Error ? err.message : "读取字段结构失败");
  } finally {
    loadingCols.value = false;
  }
}

async function runTest(name: string) {
  testingName.value = name;
  try {
    const res = await api.testDatasource(name);
    testResults.value[name] = res;
    if (res.ok) ElMessage.success(`${name} 连接正常（${res.elapsed_ms} ms）`);
    else ElMessage.error(`${name} 连接失败：${res.error}`);
  } catch (err) {
    ElMessage.error(err instanceof Error ? err.message : "测试连接失败");
  } finally {
    testingName.value = "";
  }
}

onMounted(loadDatasources);
</script>

<style scoped>
.ds-layout {
  display: grid;
  grid-template-columns: 310px minmax(0, 1fr);
  gap: 16px;
  align-items: start;
}

.ds-list-card {
  padding: 16px;
}

.card-subhead {
  font-size: 13px;
  font-weight: 600;
  color: var(--text-secondary);
  margin-bottom: 12px;
}

.ds-items {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.ds-item {
  border: 1px solid var(--border-subtle);
  border-radius: 10px;
  padding: 12px;
  cursor: pointer;
  transition: all 0.15s ease;
}

.ds-item:hover {
  border-color: var(--border-strong);
}

.ds-item.active {
  border-color: var(--accent);
  background: var(--accent-soft);
}

.ds-item-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.ds-name {
  display: flex;
  align-items: center;
  gap: 7px;
  font-size: 13.5px;
  font-weight: 600;
}

.ds-item-bottom {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: 8px;
}

.ds-meta {
  font-size: 11.5px;
  color: var(--text-muted);
}

.test-badge {
  margin-top: 8px;
  font-size: 11.5px;
  padding: 6px 8px;
  border-radius: 6px;
}

.test-badge.ok {
  background: #ecfdf5;
  color: #047857;
}

.test-badge.fail {
  background: #fef2f2;
  color: #b91c1c;
}

.schema-card {
  padding: 16px;
}

.schema-split {
  display: grid;
  grid-template-columns: 260px minmax(0, 1fr);
  gap: 16px;
}

.pane-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 12px;
}

.pane-title {
  font-size: 13.5px;
  font-weight: 600;
  display: flex;
  align-items: center;
  gap: 8px;
}

.selected-tbl {
  font-size: 12px;
  color: var(--accent);
  background: var(--accent-soft);
  padding: 2px 8px;
  border-radius: 6px;
}

.col-count {
  font-size: 12px;
  color: var(--text-muted);
}

.table-list {
  height: 480px;
  overflow-y: auto;
  border: 1px solid var(--border-subtle);
  border-radius: 8px;
  padding: 6px;
}

.table-row-btn {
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

.table-row-btn:hover {
  background: var(--bg-subtle);
  color: var(--text-primary);
}

.table-row-btn.active {
  background: var(--accent-soft);
  color: var(--accent);
  font-weight: 600;
}

@media (max-width: 1080px) {
  .ds-layout,
  .schema-split {
    grid-template-columns: 1fr;
  }
}
</style>
