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
              <span class="ds-pill">
                <Database :size="12" />
                <span class="mono">{{ s.datasource }}</span>
              </span>
              <span v-if="s.code" class="subject-code mono">{{ s.code }}</span>
              <span v-else class="subject-code mono" :title="s.id">{{ s.id.slice(0, 8) }}</span>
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
            <span class="metric-num">{{ s.allowed_tables.length }}</span>
            <span class="metric-lbl">白名单表</span>
          </div>
        </div>

        <div class="allow-tags">
          <el-tag
            v-for="t in s.allowed_tables.slice(0, 4)"
            :key="t"
            size="small"
            type="info"
            effect="plain"
            class="mono"
          >
            {{ t }}
          </el-tag>
          <span v-if="s.allowed_tables.length > 4" class="more-tbl">+{{ s.allowed_tables.length - 4 }}</span>
          <span v-if="!s.allowed_tables.length" class="warn-text">未配置白名单表（Fail-Closed）</span>
        </div>

        <div class="enter-row">
          <span>进入主题工作空间管理数据集与看板</span>
          <ArrowRight :size="14" />
        </div>
      </div>
    </div>

    <el-dialog v-model="dialogVisible" :title="isEdit ? '编辑分析主题' : '新建分析主题'" width="540px">
      <el-form label-position="top">
        <el-form-item label="主题名称" required>
          <el-input v-model="form.name" placeholder="例如：经营销售分析" />
        </el-form-item>
        <el-form-item label="绑定数据源" required>
          <el-select v-model="form.datasource" style="width: 100%;" @change="loadAvailableTables">
            <el-option v-for="ds in datasources" :key="ds.name" :label="`${ds.name} (${ds.dialect})`" :value="ds.name" />
          </el-select>
        </el-form-item>
        <el-form-item label="允许查询表白名单（Fail-Closed 安全边界）">
          <el-select
            v-model="form.allowed_tables"
            multiple
            filterable
            allow-create
            default-first-option
            placeholder="从数据源选择或输入物理表名"
            style="width: 100%;"
          >
            <el-option v-for="t in availableTables" :key="t" :label="t" :value="t" />
          </el-select>
        </el-form-item>
        <el-form-item label="语义编码（code，可选，全局唯一）">
          <el-input v-model="form.code" class="mono" placeholder="例如：sales_analytics（ID 由系统自动生成 UUID）" />
        </el-form-item>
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

const emit = defineEmits<{ (e: "refresh-nav"): void }>();
const router = useRouter();

const loading = ref(false);
const saving = ref(false);
const subjects = ref<SubjectItem[]>([]);
const datasources = ref<DatasourceItem[]>([]);
const availableTables = ref<string[]>([]);

const dialogVisible = ref(false);
const isEdit = ref(false);
const form = ref({
  id: "",
  code: "",
  name: "",
  description: "",
  datasource: "demo_sqlite",
  allowed_tables: [] as string[],
});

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

async function loadAvailableTables() {
  if (!form.value.datasource) return;
  try {
    const res = await api.listTables(form.value.datasource);
    availableTables.value = res.tables.map((t) => t.table);
  } catch {
    availableTables.value = [];
  }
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
  };
  dialogVisible.value = true;
  loadAvailableTables();
}

function openEdit(s: SubjectItem) {
  isEdit.value = true;
  form.value = {
    id: s.id,
    code: s.code || "",
    name: s.name,
    description: s.description || "",
    datasource: s.datasource,
    allowed_tables: [...s.allowed_tables],
  };
  dialogVisible.value = true;
  loadAvailableTables();
}

async function handleSave() {
  if (!form.value.name.trim()) {
    ElMessage.warning("请填写主题名称");
    return;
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
    });
    ElMessage.success("分析主题已保存");
    dialogVisible.value = false;
    await loadData();
    emit("refresh-nav");
  } catch (err) {
    ElMessage.error(err instanceof Error ? err.message : "保存失败");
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
    await api.deleteSubject(s.id, false);
    ElMessage.success("主题已删除");
    await loadData();
    emit("refresh-nav");
  } catch (err) {
    if (err !== "cancel" && err !== "close") {
      ElMessage.error(err instanceof Error ? err.message : "删除失败");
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
