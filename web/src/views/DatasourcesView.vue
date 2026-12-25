<template>
  <div class="page-shell">
    <div class="page-head">
      <div>
        <h1 class="page-title">数据源管理</h1>
        <p class="page-desc">统一管理数据库连接（持久化至内置 SQLite 元数据库），支持热加载、在线测通与按需浏览表结构</p>
      </div>
      <div class="head-actions">
        <el-button @click="loadDatasources">刷新</el-button>
        <el-button type="primary" @click="openCreateDrawer">
          <Plus :size="15" style="margin-right: 5px;" />新建数据源
        </el-button>
      </div>
    </div>

    <div class="ds-grid" v-loading="loading">
      <div v-for="ds in datasources" :key="ds.name" class="surface-card ds-card">
        <div class="ds-card-top">
          <div class="ds-identity">
            <div class="ds-icon" :class="ds.dialect">
              <Database :size="18" />
            </div>
            <div class="ds-title-wrap">
              <div class="ds-title-line">
                <span class="ds-name mono">{{ ds.name }}</span>
                <el-tag size="small" effect="light">{{ dialectLabel(ds.dialect) }}</el-tag>
                <el-tag v-if="ds.is_builtin" size="small" type="info" effect="plain">内置</el-tag>
              </div>
              <div class="ds-summary mono" :title="ds.summary">{{ ds.summary || "未填写连接摘要" }}</div>
            </div>
          </div>
        </div>

        <p class="ds-desc">{{ ds.description || "暂无描述信息" }}</p>

        <div v-if="testResults[ds.name]" class="test-bar" :class="testResults[ds.name].ok ? 'ok' : 'fail'">
          <template v-if="testResults[ds.name].ok">
            连通正常 · {{ testResults[ds.name].elapsed_ms }} ms（抽样 {{ testResults[ds.name].sample_table_count }} 张表）
          </template>
          <template v-else>
            连接失败：{{ testResults[ds.name].error }}
          </template>
        </div>

        <div class="ds-card-footer">
          <el-button size="small" plain type="primary" @click="openSchemaDrawer(ds)">
            <Table2 :size="13" style="margin-right: 5px;" />浏览表结构
          </el-button>
          <div class="ds-footer-right">
            <el-button
              size="small"
              text
              type="primary"
              :loading="testingName === ds.name"
              @click="runTest(ds.name)"
            >
              测试连接
            </el-button>
            <el-button size="small" text @click="openConfigDrawer(ds)">
              {{ ds.is_builtin ? "查看配置" : "编辑配置" }}
            </el-button>
            <el-button
              v-if="!ds.is_builtin"
              size="small"
              text
              type="danger"
              @click="handleDelete(ds)"
            >
              删除
            </el-button>
          </div>
        </div>
      </div>
    </div>

    <!-- Drawer 1: Create / View / Edit Datasource Config -->
    <el-drawer
      v-model="configDrawerVisible"
      :title="configDrawerTitle"
      size="500px"
      destroy-on-close
    >
      <el-alert
        v-if="configReadOnly"
        title="内置数据源由服务端环境变量托管，此处仅展示脱敏后的连接参数。"
        type="info"
        show-icon
        :closable="false"
        style="margin-bottom: 16px;"
      />

      <el-form label-position="top">
        <el-form-item label="数据源标识（唯一名称，小写字母开头）" required>
          <el-input
            v-model="dsForm.name"
            :disabled="isEditingConfig || configReadOnly"
            placeholder="例如：prod_dm8 或 analytics_ch"
          />
        </el-form-item>

        <el-form-item label="数据库类型（方言）" required>
          <el-select
            v-model="dsForm.dialect"
            :disabled="isEditingConfig || configReadOnly"
            style="width: 100%;"
          >
            <el-option label="ClickHouse HTTP（只读 HTTP 接口）" value="clickhouse" />
            <el-option label="达梦 DM8（JDBC）" value="dm8" />
            <el-option label="星环 Inceptor（LDAP / PyHive）" value="inceptor" />
            <el-option label="SQLite（本地文件 / 内存库）" value="sqlite" />
          </el-select>
        </el-form-item>

        <!-- Dynamic dialect fields -->
        <template v-if="dsForm.dialect === 'sqlite'">
          <el-form-item label="数据库文件路径（db_path）" required>
            <el-input v-model="dsForm.db_path" :disabled="configReadOnly" placeholder="例如：/data/sales.db 或 :memory:" />
          </el-form-item>
        </template>

        <template v-else-if="dsForm.dialect === 'clickhouse'">
          <el-form-item label="HTTP 接口地址（url）" required>
            <el-input v-model="dsForm.url" :disabled="configReadOnly" placeholder="例如：https://play.clickhouse.com/" />
          </el-form-item>
          <el-form-item label="默认数据库（database）">
            <el-input v-model="dsForm.database" :disabled="configReadOnly" placeholder="default" />
          </el-form-item>
          <div class="two-col">
            <el-form-item label="用户名">
              <el-input v-model="dsForm.username" :disabled="configReadOnly" placeholder="play" />
            </el-form-item>
            <el-form-item label="密码">
              <el-input
                v-model="dsForm.password"
                type="password"
                show-password
                :disabled="configReadOnly"
                :placeholder="isEditingConfig ? '留空则保持原密码不变' : '可选'"
              />
            </el-form-item>
          </div>
        </template>

        <template v-else-if="dsForm.dialect === 'dm8'">
          <div class="two-col">
            <el-form-item label="主机地址（host）" required>
              <el-input v-model="dsForm.host" :disabled="configReadOnly" placeholder="10.x.x.x" />
            </el-form-item>
            <el-form-item label="端口（port）">
              <el-input-number v-model="dsForm.port" :min="1" :max="65535" :disabled="configReadOnly" style="width: 100%;" />
            </el-form-item>
          </div>
          <el-form-item label="默认模式（schema）">
            <el-input v-model="dsForm.schema" :disabled="configReadOnly" placeholder="如 YXUSER" />
          </el-form-item>
          <div class="two-col">
            <el-form-item label="用户名" required>
              <el-input v-model="dsForm.username" :disabled="configReadOnly" />
            </el-form-item>
            <el-form-item label="密码">
              <el-input
                v-model="dsForm.password"
                type="password"
                show-password
                :disabled="configReadOnly"
                :placeholder="isEditingConfig ? '留空保持原密码' : ''"
              />
            </el-form-item>
          </div>
          <el-form-item label="JDBC 驱动 JAR 路径（jdbc_jar）" required>
            <el-input v-model="dsForm.jdbc_jar" :disabled="configReadOnly" placeholder="/path/to/DmJdbcDriver18.jar" />
          </el-form-item>
        </template>

        <template v-else-if="dsForm.dialect === 'inceptor'">
          <div class="two-col">
            <el-form-item label="主机地址（host）" required>
              <el-input v-model="dsForm.host" :disabled="configReadOnly" placeholder="10.x.x.x" />
            </el-form-item>
            <el-form-item label="端口（port）">
              <el-input-number v-model="dsForm.port" :min="1" :max="65535" :disabled="configReadOnly" style="width: 100%;" />
            </el-form-item>
          </div>
          <el-form-item label="默认库（database）">
            <el-input v-model="dsForm.database" :disabled="configReadOnly" placeholder="default" />
          </el-form-item>
          <div class="two-col">
            <el-form-item label="用户名" required>
              <el-input v-model="dsForm.username" :disabled="configReadOnly" />
            </el-form-item>
            <el-form-item label="密码">
              <el-input
                v-model="dsForm.password"
                type="password"
                show-password
                :disabled="configReadOnly"
                :placeholder="isEditingConfig ? '留空保持原密码' : ''"
              />
            </el-form-item>
          </div>
        </template>

        <el-form-item label="备注描述">
          <el-input v-model="dsForm.description" type="textarea" :rows="2" :disabled="configReadOnly" placeholder="描述该数据源用途与归属" />
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="configDrawerVisible = false">关闭</el-button>
        <el-button v-if="!configReadOnly" type="primary" :loading="savingConfig" @click="saveDatasource">
          保存并热加载
        </el-button>
      </template>
    </el-drawer>

    <!-- Drawer 2: Clean Dedicated Schema Explorer -->
    <el-drawer
      v-model="schemaDrawerVisible"
      :title="`表结构浏览器 — ${schemaDs?.name || ''}`"
      size="840px"
      destroy-on-close
    >
      <div class="schema-drawer-grid">
        <div class="schema-left">
          <el-input
            v-model="tableKeyword"
            size="small"
            clearable
            placeholder="搜索表名后回车..."
            style="margin-bottom: 10px;"
            @keyup.enter="loadTables"
            @clear="loadTables"
          />
          <div v-loading="loadingTables" class="schema-table-list">
            <button
              v-for="t in tables"
              :key="t.table"
              class="schema-table-btn"
              :class="{ active: selectedTable === t.table }"
              @click="selectTable(t.table)"
            >
              <Table2 :size="14" />
              <span class="mono">{{ t.table }}</span>
            </button>
            <el-empty v-if="!loadingTables && !tables.length" description="暂无匹配表" :image-size="48" />
          </div>
        </div>

        <div class="schema-right">
          <div class="schema-right-head">
            <span class="mono" style="font-weight: 600;">{{ selectedTable || "请选择左侧数据表" }}</span>
            <span v-if="columns.length" class="col-meta">共 {{ columns.length }} 列</span>
          </div>
          <el-table
            v-if="selectedTable"
            v-loading="loadingCols"
            :data="columns"
            size="small"
            stripe
            border
            height="calc(100vh - 180px)"
          >
            <el-table-column prop="name" label="字段名" min-width="150">
              <template #default="{ row }"><span class="mono">{{ row.name }}</span></template>
            </el-table-column>
            <el-table-column prop="type" label="数据类型" min-width="130">
              <template #default="{ row }"><el-tag size="small" type="info" effect="plain">{{ row.type }}</el-tag></template>
            </el-table-column>
            <el-table-column prop="nullable" label="可空" width="68" align="center">
              <template #default="{ row }">{{ row.nullable ? "是" : "否" }}</template>
            </el-table-column>
            <el-table-column prop="comment" label="注释" min-width="120" show-overflow-tooltip />
          </el-table>
          <el-empty v-else description="点击左侧表名查看字段" :image-size="60" />
        </div>
      </div>
    </el-drawer>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { ElMessage, ElMessageBox } from "element-plus";
import { Database, Plus, Table2 } from "lucide-vue-next";
import {
  api,
  type ColumnItem,
  type DatasourceItem,
  type DatasourceKind,
  type DatasourceTestResult,
  type TableItem,
} from "../api/client";

const loading = ref(false);
const datasources = ref<DatasourceItem[]>([]);
const testingName = ref("");
const testResults = ref<Record<string, DatasourceTestResult>>({});

// Config Drawer
const configDrawerVisible = ref(false);
const isEditingConfig = ref(false);
const configReadOnly = ref(false);
const savingConfig = ref(false);
const dsForm = ref({
  name: "",
  dialect: "clickhouse" as DatasourceKind,
  description: "",
  db_path: "",
  url: "",
  host: "",
  port: 15236,
  schema: "",
  database: "default",
  username: "",
  password: "",
  jdbc_jar: "",
});

const configDrawerTitle = computed(() => {
  if (configReadOnly.value) return `数据源配置 — ${dsForm.value.name}`;
  return isEditingConfig.value ? `编辑数据源 — ${dsForm.value.name}` : "新建数据源";
});

// Schema Drawer
const schemaDrawerVisible = ref(false);
const schemaDs = ref<DatasourceItem | null>(null);
const tableKeyword = ref("");
const loadingTables = ref(false);
const tables = ref<TableItem[]>([]);
const selectedTable = ref("");
const loadingCols = ref(false);
const columns = ref<ColumnItem[]>([]);

function dialectLabel(d: string) {
  if (d === "clickhouse") return "ClickHouse";
  if (d === "dm8") return "达梦 DM8";
  if (d === "inceptor") return "星环 Inceptor";
  if (d === "sqlite") return "SQLite";
  return d;
}

async function loadDatasources() {
  loading.value = true;
  try {
    const res = await api.listDatasources();
    datasources.value = res.datasources;
  } catch (err) {
    ElMessage.error(err instanceof Error ? err.message : "加载数据源失败");
  } finally {
    loading.value = false;
  }
}

function openCreateDrawer() {
  isEditingConfig.value = false;
  configReadOnly.value = false;
  dsForm.value = {
    name: "",
    dialect: "clickhouse",
    description: "",
    db_path: "",
    url: "",
    host: "",
    port: 15236,
    schema: "",
    database: "default",
    username: "",
    password: "",
    jdbc_jar: "",
  };
  configDrawerVisible.value = true;
}

function openConfigDrawer(ds: DatasourceItem) {
  isEditingConfig.value = true;
  configReadOnly.value = ds.is_builtin;
  const c = ds.config || {};
  dsForm.value = {
    name: ds.name,
    dialect: ds.dialect,
    description: ds.description || "",
    db_path: String(c.db_path || ""),
    url: String(c.url || ""),
    host: String(c.host || ""),
    port: Number(c.port || (ds.dialect === "inceptor" ? 10000 : 15236)),
    schema: String(c.schema || ""),
    database: String(c.database || "default"),
    username: String(c.username || ""),
    password: String(c.password || ""),
    jdbc_jar: String(c.jdbc_jar || ""),
  };
  configDrawerVisible.value = true;
}

async function saveDatasource() {
  if (!dsForm.value.name.trim()) {
    ElMessage.warning("请填写数据源唯一标识");
    return;
  }
  const dialect = dsForm.value.dialect;
  let config: Record<string, unknown> = {};
  if (dialect === "sqlite") {
    config = { db_path: dsForm.value.db_path.trim() || ":memory:" };
  } else if (dialect === "clickhouse") {
    config = {
      url: dsForm.value.url.trim(),
      database: dsForm.value.database.trim() || "default",
      username: dsForm.value.username.trim(),
      password: dsForm.value.password,
    };
  } else if (dialect === "dm8") {
    config = {
      host: dsForm.value.host.trim(),
      port: dsForm.value.port,
      schema: dsForm.value.schema.trim(),
      username: dsForm.value.username.trim(),
      password: dsForm.value.password,
      jdbc_jar: dsForm.value.jdbc_jar.trim(),
    };
  } else if (dialect === "inceptor") {
    config = {
      host: dsForm.value.host.trim(),
      port: dsForm.value.port,
      database: dsForm.value.database.trim() || "default",
      username: dsForm.value.username.trim(),
      password: dsForm.value.password,
    };
  }

  savingConfig.value = true;
  try {
    await api.upsertDatasource({
      name: dsForm.value.name.trim(),
      dialect,
      description: dsForm.value.description.trim(),
      config,
    });
    ElMessage.success("数据源已保存并热加载");
    configDrawerVisible.value = false;
    await loadDatasources();
  } catch (err) {
    ElMessage.error(err instanceof Error ? err.message : "保存失败");
  } finally {
    savingConfig.value = false;
  }
}

async function handleDelete(ds: DatasourceItem) {
  try {
    await ElMessageBox.confirm(`确认删除数据源「${ds.name}」？`, "删除确认", {
      type: "warning",
      confirmButtonText: "删除",
      cancelButtonText: "取消",
    });
    await api.deleteDatasource(ds.name);
    ElMessage.success("数据源已删除");
    await loadDatasources();
  } catch (err) {
    if (err !== "cancel" && err !== "close") {
      ElMessage.error(err instanceof Error ? err.message : "删除失败");
    }
  }
}

async function runTest(name: string) {
  testingName.value = name;
  try {
    const res = await api.testDatasource(name);
    testResults.value[name] = res;
    if (res.ok) ElMessage.success(`${name} 连通正常（${res.elapsed_ms} ms）`);
    else ElMessage.error(`${name} 连接失败：${res.error}`);
  } catch (err) {
    ElMessage.error(err instanceof Error ? err.message : "测试连接失败");
  } finally {
    testingName.value = "";
  }
}

async function openSchemaDrawer(ds: DatasourceItem) {
  schemaDs.value = ds;
  tableKeyword.value = "";
  tables.value = [];
  selectedTable.value = "";
  columns.value = [];
  schemaDrawerVisible.value = true;
  await loadTables();
}

async function loadTables() {
  if (!schemaDs.value) return;
  loadingTables.value = true;
  try {
    const res = await api.listTables(schemaDs.value.name, tableKeyword.value);
    tables.value = res.tables;
    if (res.tables.length) {
      await selectTable(res.tables[0].table);
    } else {
      selectedTable.value = "";
      columns.value = [];
    }
  } catch (err) {
    ElMessage.error(err instanceof Error ? err.message : "加载表列表失败");
  } finally {
    loadingTables.value = false;
  }
}

async function selectTable(table: string) {
  if (!schemaDs.value) return;
  selectedTable.value = table;
  loadingCols.value = true;
  try {
    const res = await api.describeTable(schemaDs.value.name, table);
    columns.value = res.columns;
  } catch (err) {
    columns.value = [];
    ElMessage.error(err instanceof Error ? err.message : "读取字段失败");
  } finally {
    loadingCols.value = false;
  }
}

onMounted(loadDatasources);
</script>

<style scoped>
.head-actions {
  display: flex;
  gap: 10px;
}

.ds-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
}

.ds-card {
  padding: 18px 20px;
  display: flex;
  flex-direction: column;
  gap: 12px;
  transition: border-color 0.15s ease;
}

.ds-card:hover {
  border-color: var(--border-strong);
}

.ds-identity {
  display: flex;
  align-items: flex-start;
  gap: 12px;
}

.ds-icon {
  width: 40px;
  height: 40px;
  border-radius: 10px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  background: #eff6ff;
  color: #2563eb;
}

.ds-icon.clickhouse { background: #fff7ed; color: #ea580c; }
.ds-icon.dm8 { background: #eef2ff; color: #4f46e5; }
.ds-icon.inceptor { background: #f0fdfa; color: #0d9488; }

.ds-title-wrap {
  flex: 1;
  min-width: 0;
}

.ds-title-line {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}

.ds-name {
  font-size: 15px;
  font-weight: 700;
}

.ds-summary {
  margin-top: 4px;
  font-size: 12px;
  color: var(--text-muted);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.ds-desc {
  margin: 0;
  font-size: 13px;
  color: var(--text-secondary);
  line-height: 1.55;
  min-height: 22px;
}

.test-bar {
  font-size: 12px;
  padding: 7px 10px;
  border-radius: 8px;
}

.test-bar.ok { background: #ecfdf5; color: #047857; }
.test-bar.fail { background: #fef2f2; color: #b91c1c; }

.ds-card-footer {
  margin-top: auto;
  padding-top: 12px;
  border-top: 1px solid var(--border-subtle);
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.ds-footer-right {
  display: flex;
  align-items: center;
  gap: 2px;
}

.two-col {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
}

.schema-drawer-grid {
  display: grid;
  grid-template-columns: 240px minmax(0, 1fr);
  gap: 16px;
  height: calc(100vh - 110px);
}

.schema-left {
  display: flex;
  flex-direction: column;
  min-height: 0;
}

.schema-table-list {
  flex: 1;
  overflow-y: auto;
  border: 1px solid var(--border-subtle);
  border-radius: 8px;
  padding: 6px;
}

.schema-table-btn {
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

.schema-table-btn:hover { background: var(--bg-subtle); color: var(--text-primary); }
.schema-table-btn.active { background: var(--accent-soft); color: var(--accent); font-weight: 600; }

.schema-right {
  min-width: 0;
}

.schema-right-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 10px;
  font-size: 13.5px;
}

.col-meta {
  font-size: 12px;
  color: var(--text-muted);
}

@media (max-width: 960px) {
  .ds-grid { grid-template-columns: 1fr; }
}
</style>
