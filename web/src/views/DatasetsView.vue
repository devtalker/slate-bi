<template>
  <div class="page-shell">
    <div class="page-head">
      <div>
        <h1 class="page-title">数据集与 SQL 工作台</h1>
        <p class="page-desc">管理可复用 SQL 数据集（N:M 供看板调用），所有试跑与查询均强制经 sqlglot AST 守卫校验</p>
      </div>
      <div class="head-controls">
        <el-select v-model="selectedSubject" placeholder="选择分析主题" style="width: 240px;" @change="loadDatasets">
          <el-option v-for="s in subjects" :key="s.code" :label="`${s.name} (${s.code})`" :value="s.code" />
        </el-select>
        <el-button type="primary" :disabled="!selectedSubject" @click="startNew">新建数据集</el-button>
      </div>
    </div>

    <div class="ds-workbench">
      <!-- Left: Dataset list -->
      <div class="surface-card list-pane">
        <div class="pane-header">
          <span>数据集（{{ datasets.length }}）</span>
        </div>
        <div v-loading="loadingList" class="dataset-items">
          <button
            v-for="d in datasets"
            :key="d.id"
            class="dataset-btn"
            :class="{ active: !isNew && form.id === d.id }"
            @click="selectDataset(d)"
          >
            <div class="dataset-btn-name">{{ d.name }}</div>
            <div class="dataset-btn-meta mono">
              <span>{{ d.id }}</span>
              <span v-if="d.params.length">{{ d.params.length }} 参</span>
            </div>
          </button>
          <el-empty v-if="!loadingList && !datasets.length" description="该主题暂无数据集" :image-size="56" />
        </div>
      </div>

      <!-- Right: Editor + Trial Preview -->
      <div class="editor-stack">
        <div class="surface-card editor-card">
          <div class="editor-meta-grid">
            <div class="field">
              <label>数据集 ID</label>
              <el-input v-model="form.id" :disabled="!isNew" placeholder="例如：monthly_kpi" />
            </div>
            <div class="field">
              <label>数据集名称</label>
              <el-input v-model="form.name" placeholder="例如：月度核心指标" />
            </div>
            <div class="field">
              <label>声明参数（params）</label>
              <el-select
                v-model="form.params"
                multiple
                filterable
                allow-create
                default-first-option
                placeholder="输入参数名后回车，如 p_region"
                style="width: 100%;"
              />
            </div>
            <div class="field">
              <label>行级权限字段（row_perm_field，可选）</label>
              <el-input v-model="form.row_perm_field" clearable placeholder="如 region_code" />
            </div>
          </div>

          <div class="sql-header">
            <span class="sql-label">只读 SQL 模板（支持 <code>&#36;{p_xxx}</code>、<code>{[ ... ]}</code>、<code>/*% if %*/</code>）</span>
            <div class="sql-actions">
              <el-button size="small" :loading="running" @click="runTrial">
                <Play :size="13" style="margin-right: 4px;" />试跑 SQL
              </el-button>
              <el-button size="small" type="primary" :loading="saving" @click="saveDataset">
                <Save :size="13" style="margin-right: 4px;" />保存数据集
              </el-button>
              <el-button v-if="!isNew && form.id" size="small" type="danger" plain @click="removeDataset">
                删除
              </el-button>
            </div>
          </div>

          <textarea
            v-model="form.sql"
            class="sql-textarea mono"
            rows="10"
            spellcheck="false"
            placeholder="SELECT ... FROM ..."
          ></textarea>

          <div class="params-bar">
            <span class="params-label">试跑参数（JSON）</span>
            <el-input
              v-model="trialParamsJson"
              size="small"
              class="mono"
              placeholder='例如：{"p_region": "East"}'
              style="flex: 1;"
            />
          </div>
        </div>

        <!-- Trial Result -->
        <div class="surface-card result-card">
          <div class="result-head">
            <span class="result-title">试跑结果预览</span>
            <span v-if="trialResult" class="result-meta">
              返回 {{ trialResult.row_count }} 行 · 耗时 {{ trialResult.elapsed_ms }} ms
            </span>
          </div>

          <el-alert v-if="trialError" :title="trialError" type="error" show-icon :closable="false" style="margin-bottom: 12px;" />

          <el-table
            v-if="trialResult && trialResult.columns.length"
            :data="trialResult.rows"
            size="small"
            stripe
            border
            max-height="300"
          >
            <el-table-column
              v-for="col in trialResult.columns"
              :key="col"
              :prop="col"
              :label="col"
              min-width="120"
              show-overflow-tooltip
            />
          </el-table>
          <el-empty v-else-if="!trialError" description="点击「试跑 SQL」实时验证查询与 AST 守卫规则" :image-size="56" />
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from "vue";
import { ElMessage, ElMessageBox } from "element-plus";
import { Play, Save } from "lucide-vue-next";
import { api, type DatasetItem, type SqlTrialResult, type SubjectItem } from "../api/client";

const subjects = ref<SubjectItem[]>([]);
const selectedSubject = ref("");
const datasets = ref<DatasetItem[]>([]);
const loadingList = ref(false);

const isNew = ref(false);
const form = ref({
  id: "",
  name: "",
  sql: "",
  params: [] as string[],
  row_perm_field: "",
});
const trialParamsJson = ref("{}");
const running = ref(false);
const saving = ref(false);
const trialResult = ref<SqlTrialResult | null>(null);
const trialError = ref("");

async function loadSubjects() {
  try {
    const res = await api.listAdminSubjects();
    subjects.value = res.subjects;
    if (!selectedSubject.value && res.subjects.length) {
      selectedSubject.value = res.subjects[0].code;
      await loadDatasets();
    }
  } catch (err) {
    ElMessage.error(err instanceof Error ? err.message : "加载主题失败");
  }
}

async function loadDatasets() {
  if (!selectedSubject.value) return;
  loadingList.value = true;
  trialResult.value = null;
  trialError.value = "";
  try {
    const res = await api.listDatasets(selectedSubject.value);
    datasets.value = res.datasets;
    if (res.datasets.length) {
      selectDataset(res.datasets[0]);
    } else {
      startNew();
    }
  } catch (err) {
    ElMessage.error(err instanceof Error ? err.message : "加载数据集失败");
  } finally {
    loadingList.value = false;
  }
}

function selectDataset(d: DatasetItem) {
  isNew.value = false;
  form.value = {
    id: d.id,
    name: d.name,
    sql: d.sql,
    params: [...d.params],
    row_perm_field: d.row_perm_field || "",
  };
  const defaults: Record<string, unknown> = {};
  if (selectedSubject.value === "hackernews_demo") {
    if (d.params.includes("p_start_date")) defaults.p_start_date = "2022-01-01";
    if (d.params.includes("p_end_date")) defaults.p_end_date = "2022-12-31";
    if (d.params.includes("p_no_keyword")) defaults.p_no_keyword = 1;
  }
  trialParamsJson.value = JSON.stringify(defaults);
  trialResult.value = null;
  trialError.value = "";
}

function startNew() {
  isNew.value = true;
  form.value = {
    id: "",
    name: "",
    sql: "SELECT 1 AS ok",
    params: [],
    row_perm_field: "",
  };
  trialParamsJson.value = "{}";
  trialResult.value = null;
  trialError.value = "";
}

async function runTrial() {
  if (!selectedSubject.value || !form.value.sql.trim()) {
    ElMessage.warning("请先输入 SQL");
    return;
  }
  let parsedParams: Record<string, unknown> = {};
  try {
    parsedParams = trialParamsJson.value.trim() ? JSON.parse(trialParamsJson.value) : {};
  } catch {
    trialError.value = "试跑参数必须是合法 JSON 对象";
    return;
  }
  running.value = true;
  trialError.value = "";
  try {
    trialResult.value = await api.trialSql({
      subject_code: selectedSubject.value,
      sql: form.value.sql,
      params: parsedParams,
      declared_params: form.value.params.length ? form.value.params : null,
      row_perm_field: form.value.row_perm_field.trim() || null,
      limit: 50,
    });
  } catch (err) {
    trialResult.value = null;
    trialError.value = err instanceof Error ? err.message : "SQL 试跑失败";
  } finally {
    running.value = false;
  }
}

async function saveDataset() {
  if (!selectedSubject.value) return;
  if (!form.value.id.trim() || !form.value.name.trim() || !form.value.sql.trim()) {
    ElMessage.warning("请填写数据集 ID、名称与 SQL");
    return;
  }
  saving.value = true;
  try {
    await api.upsertDataset(selectedSubject.value, {
      id: form.value.id.trim(),
      name: form.value.name.trim(),
      sql: form.value.sql,
      params: form.value.params,
      row_perm_field: form.value.row_perm_field.trim() || null,
    });
    ElMessage.success("数据集已保存");
    const savedId = form.value.id.trim();
    const res = await api.listDatasets(selectedSubject.value);
    datasets.value = res.datasets;
    const found = res.datasets.find((d) => d.id === savedId);
    if (found) selectDataset(found);
  } catch (err) {
    ElMessage.error(err instanceof Error ? err.message : "保存失败");
  } finally {
    saving.value = false;
  }
}

async function removeDataset() {
  if (!selectedSubject.value || !form.value.id) return;
  try {
    await ElMessageBox.confirm(`确认删除数据集「${form.value.name} (${form.value.id})」？`, "删除确认", {
      type: "warning",
      confirmButtonText: "删除",
      cancelButtonText: "取消",
    });
    await api.deleteDataset(selectedSubject.value, form.value.id);
    ElMessage.success("数据集已删除");
    await loadDatasets();
  } catch (err) {
    if (err !== "cancel" && err !== "close") {
      ElMessage.error(err instanceof Error ? err.message : "删除失败");
    }
  }
}

onMounted(loadSubjects);
</script>

<style scoped>
.head-controls {
  display: flex;
  align-items: center;
  gap: 10px;
}

.ds-workbench {
  display: grid;
  grid-template-columns: 270px minmax(0, 1fr);
  gap: 16px;
  align-items: start;
}

.list-pane {
  padding: 14px;
}

.pane-header {
  font-size: 13px;
  font-weight: 600;
  color: var(--text-secondary);
  margin-bottom: 10px;
}

.dataset-items {
  display: flex;
  flex-direction: column;
  gap: 6px;
  max-height: 640px;
  overflow-y: auto;
}

.dataset-btn {
  width: 100%;
  border: 1px solid transparent;
  background: transparent;
  border-radius: 9px;
  padding: 10px 11px;
  text-align: left;
  cursor: pointer;
  transition: all 0.14s ease;
}

.dataset-btn:hover {
  background: var(--bg-subtle);
}

.dataset-btn.active {
  background: var(--accent-soft);
  border-color: var(--accent-border);
}

.dataset-btn-name {
  font-size: 13px;
  font-weight: 600;
  color: var(--text-primary);
}

.dataset-btn-meta {
  display: flex;
  justify-content: space-between;
  font-size: 11.5px;
  color: var(--text-muted);
  margin-top: 3px;
}

.editor-stack {
  display: flex;
  flex-direction: column;
  gap: 16px;
  min-width: 0;
}

.editor-card,
.result-card {
  padding: 16px 18px;
}

.editor-meta-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px 14px;
  margin-bottom: 14px;
}

.field label {
  display: block;
  font-size: 12px;
  font-weight: 600;
  color: var(--text-secondary);
  margin-bottom: 5px;
}

.sql-header {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 8px;
}

.sql-label {
  font-size: 12px;
  color: var(--text-muted);
}

.sql-label code {
  background: var(--bg-subtle);
  padding: 1px 5px;
  border-radius: 4px;
  color: var(--text-primary);
}

.sql-actions {
  display: flex;
  gap: 8px;
}

.sql-textarea {
  width: 100%;
  background: #0f172a;
  color: #e2e8f0;
  border: 1px solid #1e293b;
  border-radius: 10px;
  padding: 12px 14px;
  font-size: 13px;
  line-height: 1.6;
  resize: vertical;
  outline: none;
}

.sql-textarea:focus {
  border-color: var(--accent);
  box-shadow: 0 0 0 2px rgba(37, 99, 235, 0.2);
}

.params-bar {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-top: 10px;
}

.params-label {
  font-size: 12px;
  font-weight: 600;
  color: var(--text-secondary);
  white-space: nowrap;
}

.result-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 10px;
}

.result-title {
  font-size: 14px;
  font-weight: 600;
}

.result-meta {
  font-size: 12px;
  color: #059669;
  font-weight: 500;
}

@media (max-width: 1024px) {
  .ds-workbench,
  .editor-meta-grid {
    grid-template-columns: 1fr;
  }
}
</style>
