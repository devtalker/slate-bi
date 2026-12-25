<template>
  <div class="page-shell">
    <div class="page-head">
      <div>
        <h1 class="page-title">MCP 接入指引</h1>
        <p class="page-desc">通过标准 Streamable HTTP <code>/mcp</code> 端点，让 Claude Code、Cursor 或 Codex 直接构建可复用数据集与看板</p>
      </div>
    </div>

    <div class="mcp-grid">
      <div class="surface-card mcp-card">
        <div class="card-top">
          <span class="card-title">客户端配置片段</span>
          <el-radio-group v-model="clientTab" size="small">
            <el-radio-button value="claude">Claude Code</el-radio-button>
            <el-radio-button value="cursor">Cursor</el-radio-button>
            <el-radio-button value="codex">Codex</el-radio-button>
          </el-radio-group>
        </div>

        <pre class="code-block">{{ configSnippet }}</pre>

        <div class="copy-bar">
          <span class="hint">配合仓库内的 <code>skills/slate-bi/</code> 使用效果最佳</span>
          <el-button type="primary" size="small" @click="copyConfig">
            {{ clientTab === "codex" ? "复制配置 TOML" : "复制配置 JSON" }}
          </el-button>
        </div>
      </div>

      <div class="surface-card mcp-card">
        <div class="card-top">
          <span class="card-title">内置 MCP 工具清单（7 项）</span>
          <el-tag type="success" size="small" effect="light" round>无状态 HTTP</el-tag>
        </div>

        <el-table :data="mcpTools" size="small" stripe>
          <el-table-column prop="name" label="工具名称" width="190">
            <template #default="{ row }"><span class="mono tool-name">{{ row.name }}</span></template>
          </el-table-column>
          <el-table-column prop="desc" label="能力说明" />
        </el-table>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { ElMessage } from "element-plus";
import { api } from "../api/client";

const clientTab = ref<"claude" | "cursor" | "codex">("claude");
const endpoint = ref(`${window.location.origin}/mcp`);
const tokenHint = ref("slate_dev_token_change_me");

const mcpTools = [
  { name: "list_subjects", desc: "列出所有分析主题及表白名单" },
  { name: "list_datasets", desc: "列出主题下可复用的 SQL 数据集" },
  { name: "inspect_schema", desc: "探查配置数据源的表列表与字段结构" },
  { name: "execute_readonly_sql", desc: "在主题白名单与 RLS 约束下试跑只读 SQL" },
  { name: "upsert_dataset", desc: "创建或更新可复用数据集 YAML" },
  { name: "read_board_page", desc: "读取已有看板的元数据与 HTML" },
  { name: "put_board_page", desc: "经静态安全门禁校验后发布看板页面" },
];

const configSnippet = computed(() => {
  if (clientTab.value === "codex") {
    return `[mcp_servers.slate-bi]\nurl = "${endpoint.value}"\nhttp_headers = { Authorization = "Bearer ${tokenHint.value}" }`;
  }
  return JSON.stringify(
    {
      mcpServers: {
        "slate-bi": {
          url: endpoint.value,
          headers: {
            Authorization: `Bearer ${tokenHint.value}`,
          },
        },
      },
    },
    null,
    2
  );
});

async function copyConfig() {
  await navigator.clipboard.writeText(configSnippet.value);
  ElMessage.success("已复制 MCP 配置");
}

onMounted(async () => {
  try {
    const ov = await api.getOverview();
    endpoint.value = ov.mcp.endpoint;
    tokenHint.value = ov.mcp.auth_hint;
  } catch {
    // fallback to origin
  }
});
</script>

<style scoped>
.mcp-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
  align-items: start;
}

.mcp-card {
  min-width: 0;
  padding: 18px 20px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.card-top {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.card-title {
  font-size: 15px;
  font-weight: 600;
}

.copy-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.hint {
  font-size: 12px;
  color: var(--text-muted);
}

.hint code {
  background: var(--bg-subtle);
  padding: 1px 5px;
  border-radius: 4px;
  color: var(--text-primary);
}

.tool-name {
  color: var(--accent);
  font-weight: 600;
  font-size: 12px;
}

@media (max-width: 1220px) {
  .mcp-grid { grid-template-columns: 1fr; }
}
</style>
