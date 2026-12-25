<template>
  <div class="page-shell">
    <div class="page-head">
      <div>
        <h1 class="page-title">看板管理</h1>
        <p class="page-desc">查看所有已发布看板、管理访问可见范围（仅创建者 / 全员可见 / 白名单）与引用数据集</p>
      </div>
      <el-button @click="loadBoards">刷新列表</el-button>
    </div>

    <div class="surface-card table-card">
      <el-table v-loading="loading" :data="boards" stripe style="width: 100%;">
        <el-table-column label="看板名称" min-width="145">
          <template #default="{ row }">
            <div class="board-name-cell">
              <span class="board-title">{{ row.name }}</span>
              <span class="board-code mono">{{ row.subject_code }} / {{ row.code }}</span>
            </div>
          </template>
        </el-table-column>
        <el-table-column prop="subject_name" label="所属主题" min-width="115" show-overflow-tooltip />
        <el-table-column label="可见范围" width="88">
          <template #default="{ row }">
            <el-tag size="small" :type="visibilityType(row.visibility)" effect="light">
              {{ visibilityLabel(row.visibility) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="引用数据集" min-width="135">
          <template #default="{ row }">
            <div class="ds-tags">
              <el-tag v-for="d in row.datasets" :key="d" size="small" type="info" effect="plain" class="mono">
                {{ d }}
              </el-tag>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="168">
          <template #default="{ row }">
            <div class="row-actions">
              <el-button size="small" text type="primary" @click="previewBoard(row)">查看</el-button>
              <el-button size="small" text type="primary" @click="openEdit(row)">配置</el-button>
              <el-button size="small" text @click="copyLink(row)">链接</el-button>
              <el-button size="small" text type="danger" @click="removeBoard(row)">删除</el-button>
            </div>
          </template>
        </el-table-column>
      </el-table>
    </div>

    <el-dialog v-model="dialogVisible" title="配置看板元数据" width="520px">
      <el-form label-position="top">
        <el-form-item label="看板名称" required>
          <el-input v-model="editForm.name" />
        </el-form-item>
        <el-form-item label="描述">
          <el-input v-model="editForm.description" type="textarea" :rows="2" />
        </el-form-item>
        <el-form-item label="访问可见范围">
          <el-radio-group v-model="editForm.visibility">
            <el-radio-button value="owner">仅创建者</el-radio-button>
            <el-radio-button value="authenticated">全员可见</el-radio-button>
            <el-radio-button value="allowlist">指定白名单</el-radio-button>
          </el-radio-group>
        </el-form-item>
        <el-form-item v-if="editForm.visibility === 'allowlist'" label="允许访问用户 ID（回车添加）">
          <el-select
            v-model="editForm.allowlist"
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
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="saveBoardMeta">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from "vue";
import { useRouter } from "vue-router";
import { ElMessage, ElMessageBox } from "element-plus";
import { api, type BoardItem, type VisibilityType } from "../api/client";

const emit = defineEmits<{ (e: "refresh-nav"): void }>();
const router = useRouter();

const loading = ref(false);
const saving = ref(false);
const boards = ref<BoardItem[]>([]);
const dialogVisible = ref(false);
const editingTarget = ref<{ subject_code: string; code: string } | null>(null);
const editForm = ref({
  name: "",
  description: "",
  visibility: "owner" as VisibilityType,
  allowlist: [] as string[],
});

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

async function loadBoards() {
  loading.value = true;
  try {
    const res = await api.listBoards();
    boards.value = res.boards;
  } catch (err) {
    ElMessage.error(err instanceof Error ? err.message : "加载看板列表失败");
  } finally {
    loading.value = false;
  }
}

function previewBoard(b: BoardItem) {
  router.push(`/portal/${b.subject_code}/${b.code}`);
}

async function copyLink(b: BoardItem) {
  const url = `${window.location.origin}${b.board_url || `/boards/${b.subject_code}/${b.code}/index.html`}`;
  await navigator.clipboard.writeText(url);
  ElMessage.success("已复制看板直链");
}

function openEdit(b: BoardItem) {
  editingTarget.value = { subject_code: b.subject_code || "", code: b.code };
  editForm.value = {
    name: b.name,
    description: b.description || "",
    visibility: b.visibility,
    allowlist: [...(b.allowlist || [])],
  };
  dialogVisible.value = true;
}

async function saveBoardMeta() {
  if (!editingTarget.value || !editForm.value.name.trim()) return;
  saving.value = true;
  try {
    await api.updateBoardMeta(editingTarget.value.subject_code, editingTarget.value.code, {
      name: editForm.value.name.trim(),
      description: editForm.value.description.trim(),
      visibility: editForm.value.visibility,
      allowlist: editForm.value.allowlist,
    });
    ElMessage.success("看板配置已更新");
    dialogVisible.value = false;
    await loadBoards();
    emit("refresh-nav");
  } catch (err) {
    ElMessage.error(err instanceof Error ? err.message : "保存失败");
  } finally {
    saving.value = false;
  }
}

async function removeBoard(b: BoardItem) {
  try {
    await ElMessageBox.confirm(`确认删除看板「${b.name}」？此操作会移除页面文件。`, "删除确认", {
      type: "warning",
      confirmButtonText: "删除",
      cancelButtonText: "取消",
    });
    await api.deleteBoard(b.subject_code || "", b.code);
    ElMessage.success("看板已删除");
    await loadBoards();
    emit("refresh-nav");
  } catch (err) {
    if (err !== "cancel" && err !== "close") {
      ElMessage.error(err instanceof Error ? err.message : "删除失败");
    }
  }
}

onMounted(loadBoards);
</script>

<style scoped>
.table-card {
  padding: 12px 16px;
}

.board-name-cell {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.board-title {
  font-weight: 600;
  color: var(--text-primary);
}

.board-code {
  font-size: 11.5px;
  color: var(--text-muted);
}

.ds-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
}

.row-actions {
  display: flex;
  align-items: center;
  flex-wrap: nowrap;
  gap: 0;
}

.row-actions :deep(.el-button) {
  margin-left: 0;
  padding: 4px 6px;
}
</style>
