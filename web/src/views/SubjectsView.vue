<template>
  <div class="page-shell">
    <div class="page-head">
      <div>
        <h1 class="page-title">分析主题（Subject）</h1>
        <p class="page-desc">每个分析主题绑定一个默认数据源和物理表白名单（Fail-Closed 安全边界）</p>
      </div>
      <el-button type="primary" @click="openCreate">新建分析主题</el-button>
    </div>

    <div class="subject-grid" v-loading="loading">
      <div v-for="s in subjects" :key="s.code" class="surface-card subject-card">
        <div class="subject-top">
          <div>
            <div class="subject-name">{{ s.name }}</div>
            <div class="subject-code mono">{{ s.code }}</div>
          </div>
          <el-tag size="small" effect="light">{{ s.datasource }}</el-tag>
        </div>

        <p class="subject-desc">{{ s.description || "暂无描述" }}</p>

        <div class="allow-section">
          <div class="allow-label">允许查询表白名单（{{ s.allowed_tables.length }}）</div>
          <div class="allow-tags">
            <el-tag
              v-for="t in s.allowed_tables"
              :key="t"
              size="small"
              type="info"
              effect="plain"
              class="mono"
            >
              {{ t }}
            </el-tag>
            <span v-if="!s.allowed_tables.length" class="warn-text">空（Fail-Closed 拒绝查询）</span>
          </div>
        </div>

        <div class="subject-footer">
          <div class="counts">
            <span>{{ s.dataset_count ?? 0 }} 个数据集</span>
            <span>·</span>
            <span>{{ s.board_count ?? 0 }} 个看板</span>
          </div>
          <div class="actions">
            <el-button size="small" text type="primary" @click="openEdit(s)">编辑</el-button>
            <el-button size="small" text type="danger" @click="handleDelete(s)">删除</el-button>
          </div>
        </div>
      </div>
    </div>

    <el-dialog v-model="dialogVisible" :title="isEdit ? '编辑分析主题' : '新建分析主题'" width="560px">
      <el-form label-position="top">
        <el-form-item label="主题编码（code，小写字母开头）" required>
          <el-input v-model="form.code" :disabled="isEdit" placeholder="例如：sales_analytics" />
        </el-form-item>
        <el-form-item label="主题名称" required>
          <el-input v-model="form.name" placeholder="例如：经营销售分析" />
        </el-form-item>
        <el-form-item label="默认数据源" required>
          <el-select v-model="form.datasource" style="width: 100%;" @change="loadAvailableTables">
            <el-option v-for="ds in datasources" :key="ds.name" :label="`${ds.name} (${ds.dialect})`" :value="ds.name" />
          </el-select>
        </el-form-item>
        <el-form-item label="允许查询表白名单（allowed_tables）">
          <el-select
            v-model="form.allowed_tables"
            multiple
            filterable
            allow-create
            default-first-option
            placeholder="选择或输入允许该主题查询的物理表"
            style="width: 100%;"
          >
            <el-option v-for="t in availableTables" :key="t" :label="t" :value="t" />
          </el-select>
        </el-form-item>
        <el-form-item label="描述">
          <el-input v-model="form.description" type="textarea" :rows="2" placeholder="简要说明该主题覆盖的业务场景" />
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
import { ElMessage, ElMessageBox } from "element-plus";
import { api, type DatasourceItem, type SubjectItem } from "../api/client";

const emit = defineEmits<{ (e: "refresh-nav"): void }>();

const loading = ref(false);
const saving = ref(false);
const subjects = ref<SubjectItem[]>([]);
const datasources = ref<DatasourceItem[]>([]);
const availableTables = ref<string[]>([]);

const dialogVisible = ref(false);
const isEdit = ref(false);
const form = ref({
  code: "",
  name: "",
  description: "",
  datasource: "demo_sqlite",
  allowed_tables: [] as string[],
});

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
    code: s.code,
    name: s.name,
    description: s.description || "",
    datasource: s.datasource,
    allowed_tables: [...s.allowed_tables],
  };
  dialogVisible.value = true;
  loadAvailableTables();
}

async function handleSave() {
  if (!form.value.code.trim() || !form.value.name.trim()) {
    ElMessage.warning("请填写主题编码与名称");
    return;
  }
  saving.value = true;
  try {
    await api.upsertSubject({
      code: form.value.code.trim(),
      name: form.value.name.trim(),
      description: form.value.description.trim(),
      datasource: form.value.datasource,
      allowed_tables: form.value.allowed_tables,
    });
    ElMessage.success("主题已保存");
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
    await ElMessageBox.confirm(`确认删除分析主题「${s.name} (${s.code})」？`, "删除确认", {
      type: "warning",
      confirmButtonText: "删除",
      cancelButtonText: "取消",
    });
    await api.deleteSubject(s.code, false);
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
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 16px;
}

.subject-card {
  padding: 18px 20px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.subject-top {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
}

.subject-name {
  font-size: 15px;
  font-weight: 600;
}

.subject-code {
  font-size: 12px;
  color: var(--text-muted);
  margin-top: 2px;
}

.subject-desc {
  margin: 0;
  font-size: 12.5px;
  color: var(--text-secondary);
  line-height: 1.55;
  min-height: 38px;
}

.allow-label {
  font-size: 11.5px;
  color: var(--text-muted);
  margin-bottom: 6px;
}

.allow-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.warn-text {
  font-size: 12px;
  color: #dc2626;
}

.subject-footer {
  margin-top: auto;
  padding-top: 10px;
  border-top: 1px solid var(--border-subtle);
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.counts {
  display: flex;
  gap: 6px;
  font-size: 12px;
  color: var(--text-muted);
}

.actions {
  display: flex;
  gap: 4px;
}

@media (max-width: 1120px) {
  .subject-grid { grid-template-columns: repeat(2, 1fr); }
}

@media (max-width: 720px) {
  .subject-grid { grid-template-columns: 1fr; }
}
</style>
