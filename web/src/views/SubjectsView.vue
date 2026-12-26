<template>
  <div class="page-shell">
    <div class="page-head">
      <div>
        <h1 class="page-title">分析主题</h1>
        <p class="page-desc">分析主题是 SlateBI 的核心资产容器：绑定数据源与表白名单，统一管理旗下的可复用数据集与看板</p>
      </div>
      <el-button type="primary" @click="openCreate">
        <Plus :size="15" style="margin-right: 5px;" />新建分析主题
      </el-button>
    </div>

    <div class="subject-grid" v-loading="loading">
      <div
        v-for="s in subjects"
        :key="s.id"
        class="surface-card subject-card"
        @click="enterWorkspace(s.id)"
      >
        <div class="subject-top">
          <div class="subject-head-left">
            <div class="subject-name">{{ s.name }}</div>
            <div class="subject-meta-line">
              <span class="ds-pill" :title="datasourceTooltip(s.datasource)">
                <Database :size="12" />
                <span>{{ datasourceLabel(s.datasource) }}</span>
              </span>
              <span
                v-if="extraDsCount(s) > 0"
                class="ds-pill extra"
                :title="`附加数据源：${Object.keys(s.extra_datasources || {}).map(datasourceLabel).join('、')}`"
              >
                +{{ extraDsCount(s) }} 附加源
              </span>
            </div>
          </div>
          <div class="top-actions" @click.stop>
            <el-button size="small" text @click="openEdit(s)">编辑</el-button>
            <el-button size="small" text type="danger" @click="handleDelete(s)">删除</el-button>
          </div>
        </div>

        <p class="subject-desc">{{ s.description || "暂无业务场景描述" }}</p>

        <div class="metric-strip">
          <div class="metric-box">
            <span class="metric-num">{{ s.dataset_count ?? 0 }}</span>
            <span class="metric-lbl">数据集</span>
          </div>
          <div class="metric-box">
            <span class="metric-num">{{ s.board_count ?? 0 }}</span>
            <span class="metric-lbl">看板</span>
          </div>
          <div class="metric-box">
            <span class="metric-num">{{ totalAllowedTables(s).length }}</span>
            <span class="metric-lbl">白名单表</span>
          </div>
        </div>

        <div class="allow-tags">
          <el-tag
            v-for="t in totalAllowedTables(s).slice(0, 4)"
            :key="t"
            size="small"
            type="info"
            effect="plain"
            class="mono"
          >
            {{ t }}
          </el-tag>
          <span v-if="totalAllowedTables(s).length > 4" class="more-tbl">+{{ totalAllowedTables(s).length - 4 }}</span>
          <span v-if="!totalAllowedTables(s).length" class="warn-text">未配置白名单表（Fail-Closed）</span>
        </div>

        <div class="enter-row">
          <span>进入主题工作空间管理数据集与看板</span>
          <ArrowRight :size="14" />
        </div>
      </div>
    </div>

    <el-dialog v-model="dialogVisible" :title="isEdit ? '编辑分析主题' : '新建分析主题'" width="600px">
      <el-form label-position="top">
        <el-form-item label="主题名称" required>
          <el-input v-model="form.name" placeholder="例如：经营销售分析" />
        </el-form-item>
        <el-form-item label="默认主数据源" required>
          <el-select v-model="form.datasource" style="width: 100%;" @change="onPrimaryDatasourceChange">
            <el-option v-for="ds in datasources" :key="ds.name" :label="formatDsOption(ds)" :value="ds.name" />
          </el-select>
        </el-form-item>
        <el-form-item label="主数据源允许查询表白名单（Fail-Closed 安全边界）">
          <el-select
            v-model="form.allowed_tables"
            multiple
            filterable
            allow-create
            default-first-option
            placeholder="从主数据源选择或输入物理表名"
            style="width: 100%;"
          >
            <el-option v-for="t in tablesForDatasource(form.datasource)" :key="t" :label="t" :value="t" />
          </el-select>
        </el-form-item>

        <div class="extra-ds-section">
          <div class="extra-ds-head">
            <span class="extra-ds-title">附加数据源（可选，表白名单按数据源独立隔离）</span>
            <el-button
              size="small"
              text
              type="primary"
              :disabled="availableExtraOptions('').length === 0"
              @click="addExtraDatasource"
            >
              <Plus :size="13" style="margin-right: 3px;" />添加附加数据源
            </el-button>
          </div>
          <div v-if="form.extra_rows.length" class="extra-ds-list">
            <div v-for="(row, idx) in form.extra_rows" :key="idx" class="extra-ds-row">
              <div class="extra-ds-row-top">
                <el-select
                  v-model="row.datasource"
                  placeholder="选择附加数据源"
                  style="flex: 1;"
                  @change="onExtraDatasourceChange(row)"
                >
                  <el-option
                    v-for="ds in availableExtraOptions(row.datasource)"
                    :key="ds.name"
                    :label="formatDsOption(ds)"
                    :value="ds.name"
                  />
                </el-select>
                <el-button size="small" text type="danger" @click="removeExtraDatasource(idx)">移除</el-button>
              </div>
              <el-select
                v-model="row.allowed_tables"
                multiple
                filterable
                allow-create
                default-first-option
                :disabled="!row.datasource"
                placeholder="为该附加数据源选择或输入表白名单"
                style="width: 100%; margin-top: 8px;"
              >
                <el-option v-for="t in tablesForDatasource(row.datasource)" :key="t" :label="t" :value="t" />
              </el-select>
            </div>
          </div>
        </div>

        <el-form-item label="业务描述">
          <el-input v-model="form.description" type="textarea" :rows="2" placeholder="简要说明该主题覆盖的分析场景" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="handleSave">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from "vue";
import { useRouter } from "vue-router";
import { ElMessage, ElMessageBox } from "element-plus";
import { ArrowRight, Database, Plus } from "lucide-vue-next";
import { api, type DatasourceItem, type SubjectItem } from "../api/client";
import { showDependencyBlockedDialog } from "../utils/dependencyGuard";

const emit = defineEmits<{ (e: "refresh-nav"): void }>();
const router = useRouter();

const loading = ref(false);
const saving = ref(false);
const subjects = ref<SubjectItem[]>([]);
const datasources = ref<DatasourceItem[]>([]);
const tablesByDatasource = ref<Record<string, string[]>>({});

interface ExtraDsRow {
  datasource: string;
  allowed_tables: string[];
}

const dialogVisible = ref(false);
const isEdit = ref(false);
const form = ref({
  id: "",
  code: "",
  name: "",
  description: "",
  datasource: "demo_sqlite",
  allowed_tables: [] as string[],
  extra_rows: [] as ExtraDsRow[],
});

function extraDsCount(s: SubjectItem): number {
  return Object.keys(s.extra_datasources || {}).length;
}

function formatDsOption(ds: DatasourceItem): string {
  return ds.description ? `${ds.name} (${ds.dialect}) · ${ds.description}` : `${ds.name} (${ds.dialect})`;
}

function datasourceLabel(dsName: string): string {
  const ds = datasources.value.find((d) => d.name === dsName);
  return ds ? `${ds.name} (${ds.dialect})` : dsName;
}

function datasourceTooltip(dsName: string): string {
  const ds = datasources.value.find((d) => d.name === dsName);
  if (!ds) return dsName;
  return ds.description ? `${ds.name} (${ds.dialect}) — ${ds.description}` : `${ds.name} (${ds.dialect})`;
}

function totalAllowedTables(s: SubjectItem): string[] {
  const list = [...(s.allowed_tables || [])];
  for (const [dsName, tbls] of Object.entries(s.extra_datasources || {})) {
    for (const t of tbls) {
      list.push(`${dsName}.${t}`);
    }
  }
  return list;
}

function tablesForDatasource(dsName: string): string[] {
  return dsName ? tablesByDatasource.value[dsName] || [] : [];
}

function availableExtraOptions(currentDs: string): DatasourceItem[] {
  const used = new Set<string>([
    form.value.datasource,
    ...form.value.extra_rows.map((r) => r.datasource).filter(Boolean),
  ]);
  return datasources.value.filter((d) => d.name === currentDs || !used.has(d.name));
}

function enterWorkspace(subjectId: string) {
  router.push(`/console/subjects/${subjectId}`);
}

async function loadData() {
  loading.value = true;
  try {
    const [sRes, dRes] = await Promise.all([api.listAdminSubjects(), api.listDatasources()]);
    subjects.value = sRes.subjects;
    datasources.value = dRes.datasources;
  } catch (err) {
    ElMessage.error(err instanceof Error ? err.message : "加载主题失败");
  } finally {
    loading.value = false;
  }
}

async function loadTablesFor(dsName: string) {
  if (!dsName) return;
  try {
    const res = await api.listTables(dsName);
    tablesByDatasource.value = {
      ...tablesByDatasource.value,
      [dsName]: res.tables.map((t) => t.table),
    };
  } catch {
    tablesByDatasource.value = {
      ...tablesByDatasource.value,
      [dsName]: [],
    };
  }
}

function onPrimaryDatasourceChange() {
  form.value.extra_rows = form.value.extra_rows.filter((r) => r.datasource !== form.value.datasource);
  loadTablesFor(form.value.datasource);
}

function onExtraDatasourceChange(row: ExtraDsRow) {
  row.allowed_tables = [];
  if (row.datasource) loadTablesFor(row.datasource);
}

function addExtraDatasource() {
  const candidates = availableExtraOptions("");
  if (!candidates.length) return;
  const first = candidates[0].name;
  form.value.extra_rows.push({ datasource: first, allowed_tables: [] });
  loadTablesFor(first);
}

function removeExtraDatasource(idx: number) {
  form.value.extra_rows.splice(idx, 1);
}

function openCreate() {
  isEdit.value = false;
  form.value = {
    id: "",
    code: "",
    name: "",
    description: "",
    datasource: datasources.value[0]?.name || "demo_sqlite",
    allowed_tables: [],
    extra_rows: [],
  };
  dialogVisible.value = true;
  loadTablesFor(form.value.datasource);
}

function openEdit(s: SubjectItem) {
  isEdit.value = true;
  const extraRows: ExtraDsRow[] = Object.entries(s.extra_datasources || {}).map(([ds, tbls]) => ({
    datasource: ds,
    allowed_tables: [...tbls],
  }));
  form.value = {
    id: s.id,
    code: s.code || "",
    name: s.name,
    description: s.description || "",
    datasource: s.datasource,
    allowed_tables: [...s.allowed_tables],
    extra_rows: extraRows,
  };
  dialogVisible.value = true;
  loadTablesFor(form.value.datasource);
  for (const r of extraRows) {
    loadTablesFor(r.datasource);
  }
}

async function handleSave() {
  if (!form.value.name.trim()) {
    ElMessage.warning("请填写主题名称");
    return;
  }
  const extraMap: Record<string, string[]> = {};
  for (const r of form.value.extra_rows) {
    const ds = r.datasource.trim();
    if (!ds) continue;
    extraMap[ds] = [...r.allowed_tables];
  }
  saving.value = true;
  try {
    await api.upsertSubject({
      id: isEdit.value ? form.value.id : undefined,
      code: form.value.code.trim(),
      name: form.value.name.trim(),
      description: form.value.description.trim(),
      datasource: form.value.datasource,
      allowed_tables: form.value.allowed_tables,
      extra_datasources: extraMap,
    });
    ElMessage.success("分析主题已保存");
    dialogVisible.value = false;
    await loadData();
    emit("refresh-nav");
  } catch (err) {
    await showDependencyBlockedDialog(err, "保存失败");
  } finally {
    saving.value = false;
  }
}

async function handleDelete(s: SubjectItem) {
  try {
    await ElMessageBox.confirm(`确认删除分析主题「${s.name}」？`, "删除确认", {
      type: "warning",
      confirmButtonText: "删除",
      cancelButtonText: "取消",
    });
    await api.deleteSubject(s.id);
    ElMessage.success("主题已删除");
    await loadData();
    emit("refresh-nav");
  } catch (err) {
    if (err !== "cancel" && err !== "close") {
      await showDependencyBlockedDialog(err, "删除失败");
    }
  }
}

onMounted(loadData);
</script>

<style scoped>
.subject-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
}

.subject-card {
  padding: 20px;
  display: flex;
  flex-direction: column;
  gap: 14px;
  cursor: pointer;
  transition: all 0.16s ease;
}

.subject-card:hover {
  border-color: var(--accent);
  box-shadow: 0 4px 12px rgba(37, 99, 235, 0.08);
}

.subject-top {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
}

.subject-head-left {
  min-width: 0;
  flex: 1;
}

.subject-name {
  font-size: 16px;
  font-weight: 700;
  color: var(--text-primary);
  line-height: 1.35;
}

.subject-meta-line {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 6px;
}

.ds-pill {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 11.5px;
  padding: 2px 8px;
  border-radius: 999px;
  background: var(--accent-soft);
  color: var(--accent);
  font-weight: 500;
}

.ds-pill.extra {
  background: #f1f5f9;
  color: #475569;
}

.extra-ds-section {
  margin-bottom: 18px;
  padding: 12px;
  border-radius: 10px;
  background: var(--bg-canvas);
  border: 1px dashed var(--border-subtle);
}

.extra-ds-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.extra-ds-title {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--text-secondary);
}

.extra-ds-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin-top: 10px;
}

.extra-ds-row {
  padding: 10px;
  border-radius: 8px;
  background: #ffffff;
  border: 1px solid var(--border-subtle);
}

.extra-ds-row-top {
  display: flex;
  align-items: center;
  gap: 8px;
}

.subject-code {
  font-size: 11.5px;
  color: var(--text-muted);
}

.top-actions {
  display: flex;
  gap: 2px;
  flex-shrink: 0;
}

.subject-desc {
  margin: 0;
  font-size: 13px;
  color: var(--text-secondary);
  line-height: 1.55;
  min-height: 22px;
}

.metric-strip {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 10px;
  background: var(--bg-canvas);
  border-radius: 10px;
  padding: 10px 12px;
}

.metric-box {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
}

.metric-num {
  font-size: 18px;
  font-weight: 700;
  color: var(--text-primary);
  font-variant-numeric: tabular-nums;
}

.metric-lbl {
  font-size: 11.5px;
  color: var(--text-muted);
}

.allow-tags {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
}

.more-tbl {
  font-size: 11.5px;
  color: var(--text-muted);
}

.warn-text {
  font-size: 12px;
  color: #dc2626;
}

.enter-row {
  margin-top: auto;
  padding-top: 12px;
  border-top: 1px solid var(--border-subtle);
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 12.5px;
  font-weight: 600;
  color: var(--accent);
}

@media (max-width: 900px) {
  .subject-grid { grid-template-columns: 1fr; }
}
</style>
