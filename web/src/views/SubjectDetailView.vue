<template>
  <div class="page-shell">
    <!-- Top Subject Context Header -->
    <div class="breadcrumb-row">
      <button class="back-btn" @click="router.push('/console/subjects')">
        <ArrowLeft :size="15" />返回分析主题
      </button>
    </div>

    <div v-if="subject" class="surface-card context-header">
      <div class="context-left">
        <div class="context-title-line">
          <h1 class="context-title">{{ subject.name }}</h1>
          <span class="context-id mono" :title="`点击复制主题 ID：${subject.id}`" @click="copyText(subject.id, '主题 ID')">
            ID: {{ subject.id }}
          </span>
        </div>
        <p class="context-desc">{{ subject.description || "暂无业务描述" }}</p>
        <div class="relation-pills">
          <span class="rel-chip ds" :title="datasourceTooltip(subject.datasource)">
            <Database :size="13" />默认主源：<strong>{{ datasourceLabel(subject.datasource) }}</strong>
          </span>
          <span class="rel-chip">
            白名单表：
            <template v-if="subject.allowed_tables.length">
              <span v-for="t in subject.allowed_tables" :key="t" class="tbl-tag mono">{{ t }}</span>
            </template>
            <span v-else style="color: #dc2626;">空</span>
          </span>
          <template v-for="(tbls, extraDs) in (subject.extra_datasources || {})" :key="extraDs">
            <span class="rel-chip extra-ds" :title="datasourceTooltip(String(extraDs))">
              <Database :size="12" />附加源：<strong>{{ datasourceLabel(String(extraDs)) }}</strong>
              <template v-if="tbls.length">
                <span v-for="t in tbls" :key="t" class="tbl-tag mono">{{ t }}</span>
              </template>
              <span v-else style="color: #dc2626;">空</span>
            </span>
          </template>
        </div>
      </div>
    </div>

    <!-- Tabs: Datasets <-> Boards -->
    <el-tabs v-model="activeTab" class="workspace-tabs">
      <!-- Tab 1: Datasets -->
      <el-tab-pane :label="`数据集（${datasets.length}）`" name="datasets">
        <div class="ds-workbench">
          <div class="surface-card list-pane">
            <div class="list-pane-head">
              <span>可复用数据集</span>
              <el-button size="small" type="primary" plain @click="startNewDataset">
                <Plus :size="13" style="margin-right: 3px;" />新建
              </el-button>
            </div>
            <div v-loading="loadingDatasets" class="dataset-items">
              <button
                v-for="d in datasets"
                :key="d.id"
                class="dataset-btn"
                :class="{ active: !isNewDataset && dsForm.id === d.id }"
                @click="selectDataset(d)"
              >
                <div class="dataset-btn-name">{{ d.name }}</div>
                <div class="dataset-btn-meta">
                  <span class="ds-badge" :title="datasourceTooltip(d.datasource || subject?.datasource || '')">
                    {{ datasourceShort(d.datasource || subject?.datasource || "") }}
                  </span>
                  <span v-if="d.source_tables?.length" :title="`上游表：${d.source_tables.join(', ')}`">
                    {{ d.source_tables.length }} 张表
                  </span>
                  <span v-if="d.params.length">{{ d.params.length }} 个参数</span>
                </div>
                <div v-if="d.used_by_boards?.length" class="used-by-row">
                  <span v-for="b in d.used_by_boards" :key="b.id" class="used-pill">
                    用于：{{ b.name }}
                  </span>
                </div>
              </button>
              <el-empty v-if="!loadingDatasets && !datasets.length" description="暂无数据集，点击上方新建" :image-size="50" />
            </div>
          </div>

          <div class="editor-stack">
            <div class="surface-card editor-card">
              <div class="editor-meta-grid">
                <div class="field">
                  <label>数据集名称 *</label>
                  <el-input v-model="dsForm.name" placeholder="例如：月度核心指标" />
                </div>
                <div class="field">
                  <label>目标数据源</label>
                  <el-select
                    v-if="subjectDatasources.length > 1"
                    v-model="dsForm.datasource"
                    style="width: 100%;"
                  >
                    <el-option
                      :label="`${datasourceLabel(subject?.datasource || '')}（默认主源）`"
                      value=""
                    />
                    <el-option
                      v-for="extraDs in extraDatasourceNames"
                      :key="extraDs"
                      :label="`${datasourceLabel(extraDs)}（附加源）`"
                      :value="extraDs"
                    />
                  </el-select>
                  <el-input
                    v-else
                    :model-value="datasourceLabel(subject?.datasource || '')"
                    disabled
                  />
                </div>
                <div class="field">
                  <label>声明参数（可选）</label>
                  <el-select
                    v-model="dsForm.params"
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
                  <el-input v-model="dsForm.row_perm_field" clearable placeholder="如 region_code" />
                </div>
              </div>
              <div v-if="!isNewDataset && dsForm.id" class="uuid-strip">
                <span>引用主键（UUID）：<code class="mono">{{ dsForm.id }}</code></span>
                <el-button size="small" text type="primary" @click="copyText(dsForm.id, '数据集 ID')">复制 ID</el-button>
              </div>

              <div class="sql-header">
                <span class="sql-label">只读 SQL 模板（支持 <code>&#36;{p_xxx}</code>、<code>{[ ... ]}</code>、<code>/*% if %*/</code>）</span>
                <div class="sql-actions">
                  <el-button
                    v-if="!isNewDataset && dsForm.id"
                    size="small"
                    plain
                    @click="openLineage(`dataset:${dsForm.id}`, `数据集血缘 · ${dsForm.name}`)"
                  >
                    <GitBranch :size="13" style="margin-right: 4px;" />血缘
                  </el-button>
                  <el-button size="small" :loading="runningSql" @click="runTrial">
                    <Play :size="13" style="margin-right: 4px;" />试跑 SQL
                  </el-button>
                  <el-button size="small" type="primary" :loading="savingDataset" @click="saveDataset">
                    <Save :size="13" style="margin-right: 4px;" />保存数据集
                  </el-button>
                  <el-button v-if="!isNewDataset && dsForm.id" size="small" type="danger" plain @click="removeDataset">
                    删除
                  </el-button>
                </div>
              </div>

              <textarea
                v-model="dsForm.sql"
                class="sql-textarea mono"
                rows="9"
                spellcheck="false"
                placeholder="SELECT ... FROM ..."
              ></textarea>

              <div class="params-bar">
                <span class="params-label">试跑参数 (JSON)</span>
                <el-input
                  v-model="trialParamsJson"
                  size="small"
                  class="mono"
                  placeholder='例如：{"p_region": "East"}'
                  style="flex: 1;"
                />
              </div>
            </div>

            <div class="surface-card result-card">
              <div class="result-head">
                <span class="result-title">试跑结果预览</span>
                <span v-if="trialResult" class="result-meta">
                  返回 {{ trialResult.row_count }} 行 · 耗时 {{ trialResult.elapsed_ms }} ms
                </span>
              </div>
              <el-alert v-if="trialError" :title="trialError" type="error" show-icon :closable="false" style="margin-bottom: 10px;" />
              <el-table
                v-if="trialResult && trialResult.columns.length"
                :data="trialResult.rows"
                size="small"
                stripe
                border
                max-height="280"
              >
                <el-table-column
                  v-for="col in trialResult.columns"
                  :key="col"
                  :prop="col"
                  :label="col"
                  min-width="110"
                  show-overflow-tooltip
                />
              </el-table>
              <el-empty v-else-if="!trialError" description="点击「试跑 SQL」实时验证查询与 AST 守卫规则" :image-size="52" />
            </div>
          </div>
        </div>
      </el-tab-pane>

      <!-- Tab 2: Boards -->
      <el-tab-pane :label="`看板（${boards.length}）`" name="boards">
        <div v-if="boards.length" class="board-cards-grid">
          <div v-for="b in boards" :key="b.id" class="surface-card board-card">
            <div class="board-card-top">
              <div>
                <div class="board-card-name">{{ b.name }}</div>
                <div class="board-card-code mono" :title="`点击复制看板 ID：${b.id}`" @click="copyText(b.id, '看板 ID')">
                  ID: {{ b.id }}
                </div>
              </div>
              <el-tag size="small" :type="visibilityType(b.visibility)" effect="light">
                {{ visibilityLabel(b.visibility) }}
              </el-tag>
            </div>
            <p class="board-card-desc">{{ b.description || "暂无描述" }}</p>
            <div class="ref-datasets">
              <div class="ref-label">
                <span>引用的数据集（点击查看 SQL）：</span>
                <el-tag
                  v-if="b.missing_datasets?.length"
                  size="small"
                  type="danger"
                  effect="light"
                  style="margin-left: 6px;"
                >
                  缺失 {{ b.missing_datasets.length }} 个
                </el-tag>
                <el-tag
                  v-else-if="b.undeclared_datasets?.length"
                  size="small"
                  type="warning"
                  effect="light"
                  style="margin-left: 6px;"
                >
                  隐式调用 {{ b.undeclared_datasets.length }} 个
                </el-tag>
              </div>
              <div class="ref-tags">
                <button
                  v-for="dsId in (b.effective_datasets?.length ? b.effective_datasets : b.datasets)"
                  :key="dsId"
                  class="ref-ds-btn"
                  :class="{ missing: !datasetById[dsId] }"
                  :title="datasetTooltip(dsId)"
                  @click="jumpToDataset(dsId)"
                >
                  <span>{{ datasetLabel(dsId) }}</span>
                </button>
              </div>
            </div>
            <div class="board-card-footer">
              <div style="display: flex; align-items: center; gap: 6px;">
                <el-button size="small" type="primary" plain @click="previewBoard(b)">打开看板</el-button>
                <el-button
                  size="small"
                  plain
                  @click="openLineage(`board:${b.id}`, `看板血缘 · ${b.name}`)"
                >
                  <GitBranch :size="13" style="margin-right: 4px;" />血缘
                </el-button>
              </div>
              <div class="board-footer-right">
                <el-button size="small" text @click="openBoardEdit(b)">配置</el-button>
                <el-button size="small" text @click="copyBoardLink(b)">复制链接</el-button>
                <el-button size="small" text type="danger" @click="removeBoard(b)">删除</el-button>
              </div>
            </div>
          </div>
        </div>
        <div v-else class="surface-card empty-boards">
          <el-empty description="该主题下暂无看板，可通过 MCP 端点让 AI Coding Agent 基于上述数据集生成看板">
            <el-button type="primary" @click="router.push('/console/mcp')">查看 MCP 接入指引</el-button>
          </el-empty>
        </div>
      </el-tab-pane>
    </el-tabs>

    <!-- Edit Board Metadata Dialog -->
    <el-dialog v-model="boardDialogVisible" title="配置看板元数据" width="500px">
      <el-form label-position="top">
        <el-form-item label="看板名称" required>
          <el-input v-model="boardEditForm.name" />
        </el-form-item>
        <el-form-item label="描述">
          <el-input v-model="boardEditForm.description" type="textarea" :rows="2" />
        </el-form-item>
        <el-form-item label="访问可见范围">
          <el-radio-group v-model="boardEditForm.visibility">
            <el-radio-button value="owner">仅创建者</el-radio-button>
            <el-radio-button value="authenticated">全员可见</el-radio-button>
            <el-radio-button value="allowlist">指定白名单</el-radio-button>
          </el-radio-group>
        </el-form-item>
        <el-form-item v-if="boardEditForm.visibility === 'allowlist'" label="允许访问用户 ID（回车添加）">
          <el-select
            v-model="boardEditForm.allowlist"
            multiple
            filterable
            allow-create
            default-first-option
            placeholder="输入 user_id 回车"
            style="width: 100%;"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="boardDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="savingBoard" @click="saveBoardMeta">保存</el-button>
      </template>
    </el-dialog>

    <!-- Data Lineage Modal -->
    <LineageModal
      v-model="lineageVisible"
      :subject-id="subjectCode"
      :focus-node-id="lineageFocusNodeId"
      :title="lineageTitle"
      @select-dataset="jumpToDataset"
      @select-board="jumpToBoardsTab"
    />
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { ElMessage, ElMessageBox } from "element-plus";
import { ArrowLeft, Database, GitBranch, Play, Plus, Save } from "lucide-vue-next";
import {
  api,
  type BoardItem,
  type DatasetItem,
  type DatasourceItem,
  type SqlTrialResult,
  type SubjectItem,
  type VisibilityType,
} from "../api/client";
import LineageModal from "../components/LineageModal.vue";
import { showDependencyBlockedDialog } from "../utils/dependencyGuard";

const emit = defineEmits<{ (e: "refresh-nav"): void }>();
const route = useRoute();
const router = useRouter();

const subjectCode = computed(() => String(route.params.code || ""));
const activeTab = ref<"datasets" | "boards">("datasets");

const subject = ref<SubjectItem | null>(null);
const datasources = ref<DatasourceItem[]>([]);
const datasets = ref<DatasetItem[]>([]);
const boards = ref<BoardItem[]>([]);
const loadingDatasets = ref(false);

const datasetById = computed<Record<string, DatasetItem>>(() => {
  const map: Record<string, DatasetItem> = {};
  for (const d of datasets.value) {
    map[d.id] = d;
  }
  return map;
});

function datasourceLabel(dsName: string): string {
  if (!dsName) return "";
  const ds = datasources.value.find((d) => d.name === dsName);
  if (!ds) return dsName;
  return ds.description ? `${ds.name} (${ds.dialect}) · ${ds.description}` : `${ds.name} (${ds.dialect})`;
}

function datasourceShort(dsName: string): string {
  if (!dsName) return "";
  const ds = datasources.value.find((d) => d.name === dsName);
  return ds ? `${ds.name} · ${ds.dialect}` : dsName;
}

function datasourceTooltip(dsName: string): string {
  if (!dsName) return "";
  const ds = datasources.value.find((d) => d.name === dsName);
  if (!ds) return dsName;
  return ds.description ? `${ds.name} (${ds.dialect}) — ${ds.description}` : `${ds.name} (${ds.dialect})`;
}

function datasetLabel(dsId: string): string {
  const found = datasetById.value[dsId];
  return found ? found.name : `未找到数据集 (${dsId.slice(0, 8)})`;
}

function datasetTooltip(dsId: string): string {
  const found = datasetById.value[dsId];
  if (!found) return `数据集 ID: ${dsId}（当前主题中不存在）`;
  const dsName = found.datasource || subject.value?.datasource || "";
  return `${found.name} | 数据源: ${datasourceShort(dsName)} | ID: ${found.id}`;
}

const isNewDataset = ref(false);
const dsForm = ref({
  id: "",
  code: "",
  name: "",
  datasource: "",
  sql: "",
  params: [] as string[],
  row_perm_field: "",
});
const extraDatasourceNames = computed(() =>
  Object.keys(subject.value?.extra_datasources || {})
);
const subjectDatasources = computed(() =>
  subject.value ? [subject.value.datasource, ...extraDatasourceNames.value] : []
);
const trialParamsJson = ref("{}");
const runningSql = ref(false);
const savingDataset = ref(false);
const trialResult = ref<SqlTrialResult | null>(null);
const trialError = ref("");

const boardDialogVisible = ref(false);
const editingBoardId = ref("");
const savingBoard = ref(false);
const boardEditForm = ref({
  code: "",
  name: "",
  description: "",
  visibility: "owner" as VisibilityType,
  allowlist: [] as string[],
});

const lineageVisible = ref(false);
const lineageFocusNodeId = ref("");
const lineageTitle = ref("");

function openLineage(nodeId: string, title: string) {
  lineageFocusNodeId.value = nodeId;
  lineageTitle.value = title;
  lineageVisible.value = true;
}

function jumpToBoardsTab() {
  activeTab.value = "boards";
}

async function copyText(text: string, label: string) {
  await navigator.clipboard.writeText(text);
  ElMessage.success(`已复制${label}`);
}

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

async function loadWorkspace() {
  if (!subjectCode.value) return;
  loadingDatasets.value = true;
  try {
    const [subjRes, dsRes, bRes, srcRes] = await Promise.all([
      api.listAdminSubjects(),
      api.listDatasets(subjectCode.value),
      api.listBoards(subjectCode.value),
      api.listDatasources(),
    ]);
    subject.value = subjRes.subjects.find((s) => s.id === subjectCode.value || s.code === subjectCode.value) || null;
    datasources.value = srcRes.datasources;
    datasets.value = dsRes.datasets;
    boards.value = bRes.boards;
    if (dsRes.datasets.length) {
      selectDataset(dsRes.datasets[0]);
    } else {
      startNewDataset();
    }
  } catch (err) {
    ElMessage.error(err instanceof Error ? err.message : "加载主题工作空间失败");
  } finally {
    loadingDatasets.value = false;
  }
}

function selectDataset(d: DatasetItem) {
  isNewDataset.value = false;
  dsForm.value = {
    id: d.id,
    code: d.code || "",
    name: d.name,
    datasource: d.datasource && d.datasource !== subject.value?.datasource ? d.datasource : "",
    sql: d.sql,
    params: [...d.params],
    row_perm_field: d.row_perm_field || "",
  };
  const defaults: Record<string, unknown> = {};
  if (subjectCode.value === "hackernews_demo") {
    if (d.params.includes("p_start_date")) defaults.p_start_date = "2022-01-01";
    if (d.params.includes("p_end_date")) defaults.p_end_date = "2022-12-31";
    if (d.params.includes("p_no_keyword")) defaults.p_no_keyword = 1;
  }
  trialParamsJson.value = JSON.stringify(defaults);
  trialResult.value = null;
  trialError.value = "";
}

function startNewDataset() {
  isNewDataset.value = true;
  dsForm.value = {
    id: "",
    code: "",
    name: "",
    datasource: "",
    sql: "SELECT 1 AS ok",
    params: [],
    row_perm_field: "",
  };
  trialParamsJson.value = "{}";
  trialResult.value = null;
  trialError.value = "";
}

function jumpToDataset(dsId: string) {
  const found = datasets.value.find((d) => d.id === dsId);
  if (found) {
    selectDataset(found);
    activeTab.value = "datasets";
  }
}

async function runTrial() {
  if (!dsForm.value.sql.trim()) {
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
  runningSql.value = true;
  trialError.value = "";
  try {
    trialResult.value = await api.trialSql({
      subject_code: subjectCode.value,
      datasource: dsForm.value.datasource || null,
      sql: dsForm.value.sql,
      params: parsedParams,
      declared_params: dsForm.value.params.length ? dsForm.value.params : null,
      row_perm_field: dsForm.value.row_perm_field.trim() || null,
      limit: 50,
    });
  } catch (err) {
    trialResult.value = null;
    trialError.value = err instanceof Error ? err.message : "SQL 试跑失败";
  } finally {
    runningSql.value = false;
  }
}

async function saveDataset() {
  if (!dsForm.value.name.trim() || !dsForm.value.sql.trim()) {
    ElMessage.warning("请填写数据集名称与 SQL");
    return;
  }
  savingDataset.value = true;
  try {
    const res = await api.upsertDataset(subjectCode.value, {
      id: isNewDataset.value ? undefined : dsForm.value.id,
      code: dsForm.value.code.trim(),
      name: dsForm.value.name.trim(),
      datasource: dsForm.value.datasource || null,
      sql: dsForm.value.sql,
      params: dsForm.value.params,
      row_perm_field: dsForm.value.row_perm_field.trim() || null,
    });
    ElMessage.success("数据集已保存");
    const listRes = await api.listDatasets(subjectCode.value);
    datasets.value = listRes.datasets;
    const found = listRes.datasets.find((d) => d.id === res.dataset.id);
    if (found) selectDataset(found);
  } catch (err) {
    ElMessage.error(err instanceof Error ? err.message : "保存失败");
  } finally {
    savingDataset.value = false;
  }
}

async function removeDataset() {
  if (!dsForm.value.id) return;
  try {
    await ElMessageBox.confirm(`确认删除数据集「${dsForm.value.name}」？`, "删除确认", {
      type: "warning",
      confirmButtonText: "删除",
      cancelButtonText: "取消",
    });
    await api.deleteDataset(subjectCode.value, dsForm.value.id);
    ElMessage.success("数据集已删除");
    await loadWorkspace();
  } catch (err) {
    if (err !== "cancel" && err !== "close") {
      await showDependencyBlockedDialog(err, "删除失败");
    }
  }
}

function previewBoard(b: BoardItem) {
  router.push(`/portal/${subjectCode.value}/${b.id}`);
}

async function copyBoardLink(b: BoardItem) {
  const url = `${window.location.origin}/boards/${subjectCode.value}/${b.id}/index.html`;
  await navigator.clipboard.writeText(url);
  ElMessage.success("已复制看板直链");
}

function openBoardEdit(b: BoardItem) {
  editingBoardId.value = b.id;
  boardEditForm.value = {
    code: b.code || "",
    name: b.name,
    description: b.description || "",
    visibility: b.visibility,
    allowlist: [...(b.allowlist || [])],
  };
  boardDialogVisible.value = true;
}

async function saveBoardMeta() {
  if (!editingBoardId.value || !boardEditForm.value.name.trim()) return;
  savingBoard.value = true;
  try {
    await api.updateBoardMeta(subjectCode.value, editingBoardId.value, {
      code: boardEditForm.value.code.trim(),
      name: boardEditForm.value.name.trim(),
      description: boardEditForm.value.description.trim(),
      visibility: boardEditForm.value.visibility,
      allowlist: boardEditForm.value.allowlist,
    });
    ElMessage.success("看板配置已更新");
    boardDialogVisible.value = false;
    await loadWorkspace();
    emit("refresh-nav");
  } catch (err) {
    ElMessage.error(err instanceof Error ? err.message : "保存失败");
  } finally {
    savingBoard.value = false;
  }
}

async function removeBoard(b: BoardItem) {
  try {
    await ElMessageBox.confirm(`确认删除看板「${b.name}」？`, "删除确认", {
      type: "warning",
      confirmButtonText: "删除",
      cancelButtonText: "取消",
    });
    await api.deleteBoard(subjectCode.value, b.id);
    ElMessage.success("看板已删除");
    await loadWorkspace();
    emit("refresh-nav");
  } catch (err) {
    if (err !== "cancel" && err !== "close") {
      ElMessage.error(err instanceof Error ? err.message : "删除失败");
    }
  }
}

watch(subjectCode, loadWorkspace);
onMounted(loadWorkspace);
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

.context-header {
  padding: 18px 20px;
  margin-bottom: 16px;
}

.context-title-line {
  display: flex;
  align-items: center;
  gap: 10px;
}

.context-title {
  margin: 0;
  font-size: 18px;
  font-weight: 700;
}

.context-code {
  font-size: 12px;
  color: var(--accent);
  background: var(--accent-soft);
  padding: 2px 8px;
  border-radius: 6px;
}

.context-id {
  font-size: 11.5px;
  color: var(--text-muted);
  background: var(--bg-subtle);
  padding: 2px 8px;
  border-radius: 6px;
  cursor: pointer;
}

.uuid-strip {
  display: flex;
  align-items: center;
  justify-content: space-between;
  background: var(--bg-canvas);
  border: 1px solid var(--border-subtle);
  border-radius: 8px;
  padding: 5px 10px;
  margin-bottom: 12px;
  font-size: 12px;
  color: var(--text-secondary);
}

.context-desc {
  margin: 6px 0 12px;
  font-size: 13px;
  color: var(--text-secondary);
}

.relation-pills {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 12px;
  font-size: 12.5px;
  color: var(--text-secondary);
}

.rel-chip {
  display: inline-flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
}

.rel-chip.ds {
  color: var(--accent);
}

.rel-chip.extra-ds {
  padding: 2px 8px;
  border-radius: 6px;
  background: var(--bg-canvas);
  border: 1px solid var(--border-subtle);
  color: var(--text-secondary);
}

.ds-badge {
  background: var(--accent-soft);
  color: var(--accent);
  padding: 0 5px;
  border-radius: 4px;
  font-size: 10.5px;
}

.tbl-tag {
  background: var(--bg-subtle);
  color: var(--text-primary);
  padding: 1px 7px;
  border-radius: 5px;
  font-size: 11.5px;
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

.list-pane-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 13px;
  font-weight: 600;
  color: var(--text-secondary);
  margin-bottom: 10px;
}

.dataset-items {
  display: flex;
  flex-direction: column;
  gap: 6px;
  max-height: 620px;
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

.dataset-btn:hover { background: var(--bg-subtle); }
.dataset-btn.active { background: var(--accent-soft); border-color: var(--accent-border); }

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

.used-by-row {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  margin-top: 6px;
}

.used-pill {
  font-size: 10.5px;
  padding: 1px 6px;
  border-radius: 4px;
  background: #ecfdf5;
  color: #047857;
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

.result-title { font-size: 14px; font-weight: 600; }
.result-meta { font-size: 12px; color: #059669; font-weight: 500; }

/* Boards Tab */
.board-cards-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
}

.board-card {
  padding: 18px 20px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.board-card-top {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
}

.board-card-name { font-size: 15px; font-weight: 700; }
.board-card-code { font-size: 12px; color: var(--text-muted); margin-top: 2px; }
.board-card-desc { margin: 0; font-size: 13px; color: var(--text-secondary); line-height: 1.55; }

.ref-label { font-size: 12px; color: var(--text-muted); margin-bottom: 6px; }
.ref-tags { display: flex; flex-wrap: wrap; gap: 6px; }

.ref-ds-btn {
  border: 1px solid var(--border-subtle);
  background: var(--bg-canvas);
  color: var(--text-primary);
  font-size: 11.5px;
  padding: 3px 8px;
  border-radius: 6px;
  cursor: pointer;
}

.ref-ds-btn:hover {
  border-color: var(--accent);
  color: var(--accent);
  background: var(--accent-soft);
}

.ref-ds-btn.missing {
  color: #b45309;
  background: #fef3c7;
  border-color: #fde68a;
}

.board-card-code {
  cursor: pointer;
}

.board-card-footer {
  margin-top: auto;
  padding-top: 12px;
  border-top: 1px solid var(--border-subtle);
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.board-footer-right { display: flex; gap: 2px; }
.empty-boards { padding: 40px 20px; }

@media (max-width: 1024px) {
  .ds-workbench,
  .editor-meta-grid,
  .board-cards-grid {
    grid-template-columns: 1fr;
  }
}
</style>
