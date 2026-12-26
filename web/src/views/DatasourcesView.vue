<template>
  <div class="page-shell">
    <div class="page-head">
      <div>
        <h1 class="page-title">数据源管理</h1>
        <p class="page-desc">统一管理数据库连接（持久化至内置 SQLite 元数据库），支持热加载、在线测通与表结构浏览</p>
      </div>
      <div class="head-actions">
        <el-button @click="loadDatasources">刷新</el-button>
        <el-button type="primary" @click="openCreateDialog">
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
          <el-button size="small" plain type="primary" @click="openSchemaPage(ds.name)">
            <Table2 :size="13" style="margin-right: 5px;" />表与 Schema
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
            <el-button size="small" text @click="openConfigDialog(ds)">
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

    <!-- Modal Dialog: Create / View / Edit Datasource Config -->
    <el-dialog
      v-model="configDialogVisible"
      :title="configDialogTitle"
      width="560px"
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
        <div class="two-col">
          <el-form-item label="数据源标识（唯一名称）" required>
            <el-input
              v-model="dsForm.name"
              :disabled="isEditingConfig || configReadOnly"
              placeholder="例如：prod_dm8"
            />
          </el-form-item>

          <el-form-item label="数据库类型（方言）" required>
            <el-select
              v-model="dsForm.dialect"
              :disabled="isEditingConfig || configReadOnly"
              style="width: 100%;"
            >
              <el-option label="ClickHouse HTTP" value="clickhouse" />
              <el-option label="达梦 DM8（JDBC）" value="dm8" />
              <el-option label="星环 Inceptor" value="inceptor" />
              <el-option label="SQLite（本地/内存）" value="sqlite" />
            </el-select>
          </el-form-item>
        </div>

        <!-- Dynamic dialect fields -->
        <template v-if="dsForm.dialect === 'sqlite'">
          <el-form-item label="数据库文件路径（db_path）" required>
            <el-input v-model="dsForm.db_path" :disabled="configReadOnly" placeholder="例如：/data/sales.db 或 :memory:" />
          </el-form-item>
        </template>

        <template v-else-if="dsForm.dialect === 'clickhouse'">
          <div class="two-col">
            <el-form-item label="HTTP 接口地址（url）" required>
              <el-input v-model="dsForm.url" :disabled="configReadOnly" placeholder="https://play.clickhouse.com/" />
            </el-form-item>
            <el-form-item label="默认数据库（database）">
              <el-input v-model="dsForm.database" :disabled="configReadOnly" placeholder="default" />
            </el-form-item>
          </div>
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
          <div class="two-col">
            <el-form-item label="默认模式（schema）">
              <el-input v-model="dsForm.schema" :disabled="configReadOnly" placeholder="如 YXUSER" />
            </el-form-item>
            <el-form-item label="JDBC 驱动 JAR 路径" required>
              <el-input v-model="dsForm.jdbc_jar" :disabled="configReadOnly" placeholder="/path/to/DmJdbcDriver18.jar" />
            </el-form-item>
          </div>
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
        <el-button @click="configDialogVisible = false">关闭</el-button>
        <el-button v-if="!configReadOnly" type="primary" :loading="savingConfig" @click="saveDatasource">
          保存并热加载
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { useRouter } from "vue-router";
import { ElMessage, ElMessageBox } from "element-plus";
import { Database, Plus, Table2 } from "lucide-vue-next";
import {
  api,
  type DatasourceItem,
  type DatasourceKind,
  type DatasourceTestResult,
} from "../api/client";
import { showDependencyBlockedDialog } from "../utils/dependencyGuard";

const router = useRouter();
const loading = ref(false);
const datasources = ref<DatasourceItem[]>([]);
const testingName = ref("");
const testResults = ref<Record<string, DatasourceTestResult>>({});

const configDialogVisible = ref(false);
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

const configDialogTitle = computed(() => {
  if (configReadOnly.value) return `数据源配置 — ${dsForm.value.name}`;
  return isEditingConfig.value ? `编辑数据源 — ${dsForm.value.name}` : "新建数据源";
});

function dialectLabel(d: string) {
  if (d === "clickhouse") return "ClickHouse";
  if (d === "dm8") return "达梦 DM8";
  if (d === "inceptor") return "星环 Inceptor";
  if (d === "sqlite") return "SQLite";
  return d;
}

function openSchemaPage(name: string) {
  router.push(`/console/datasources/${encodeURIComponent(name)}`);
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

function openCreateDialog() {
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
  configDialogVisible.value = true;
}

function openConfigDialog(ds: DatasourceItem) {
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
  configDialogVisible.value = true;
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
    configDialogVisible.value = false;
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
      await showDependencyBlockedDialog(err, "删除失败");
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

@media (max-width: 960px) {
  .ds-grid { grid-template-columns: 1fr; }
}
</style>
