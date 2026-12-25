<template>
  <div class="layout-root">
    <aside class="sidebar" :class="{ collapsed }">
      <div class="brand-bar" @click="goHome">
        <div class="brand-logo">
          <Layers :size="18" />
        </div>
        <div v-if="!collapsed" class="brand-text">
          <div class="brand-name">SlateBI</div>
          <div class="brand-sub">AI-Native BI</div>
        </div>
        <button
          v-if="!collapsed"
          class="collapse-btn"
          title="收起侧边栏"
          @click.stop="collapsed = true"
        >
          <PanelLeftClose :size="15" />
        </button>
      </div>

      <div v-if="collapsed" class="expand-wrap">
        <button class="collapse-btn" title="展开侧边栏" @click="collapsed = false">
          <PanelLeftOpen :size="16" />
        </button>
      </div>

      <div class="nav-scroll">
        <!-- Portal Section -->
        <div class="nav-section">
          <div v-if="!collapsed" class="nav-section-title">
            <span>看板门户</span>
            <span class="nav-count">{{ totalBoards }}</span>
          </div>
          <template v-if="!collapsed">
            <div v-for="subj in portalSubjects" :key="subj.code" class="subject-group">
              <div class="subject-group-label" :title="subj.name">
                <FolderKanban :size="13" />
                <span>{{ subj.name }}</span>
              </div>
              <button
                v-for="b in subj.boards || []"
                :key="b.code"
                class="nav-item board-item"
                :class="{ active: isBoardActive(subj.code, b.code) }"
                @click="openBoard(subj.code, b.code)"
              >
                <LayoutDashboard :size="14" />
                <span class="nav-label">{{ b.name }}</span>
              </button>
            </div>
            <div v-if="!portalSubjects.length" class="empty-nav">暂无已发布看板</div>
          </template>
          <button
            v-else
            class="nav-item icon-only"
            :class="{ active: route.path.startsWith('/portal') }"
            title="看板门户"
            @click="router.push('/portal')"
          >
            <LayoutDashboard :size="17" />
          </button>
        </div>

        <!-- Console Section -->
        <div class="nav-section">
          <div v-if="!collapsed" class="nav-section-title">管理控制台</div>
          <button
            v-for="item in consoleItems"
            :key="item.path"
            class="nav-item"
            :class="{ active: route.path === item.path, 'icon-only': collapsed }"
            :title="item.label"
            @click="router.push(item.path)"
          >
            <component :is="item.icon" :size="16" />
            <span v-if="!collapsed" class="nav-label">{{ item.label }}</span>
          </button>
        </div>
      </div>

      <div class="sidebar-footer">
        <div v-if="!collapsed" class="user-chip">
          <div class="user-avatar">{{ userInitial }}</div>
          <div class="user-meta">
            <div class="user-name">{{ currentUser.user_id }}</div>
            <div class="user-role">{{ currentUser.role }}</div>
          </div>
          <span class="status-dot" title="Gateway Online"></span>
        </div>
        <div v-else class="user-avatar" :title="currentUser.user_id">{{ userInitial }}</div>
      </div>
    </aside>

    <main class="main-stage">
      <router-view @refresh-nav="loadSidebar" />
    </main>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, provide, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import {
  Blocks,
  Cpu,
  Database,
  FolderKanban,
  Gauge,
  Layers,
  LayoutDashboard,
  PanelLeftClose,
  PanelLeftOpen,
  Presentation,
  Table2,
} from "lucide-vue-next";
import { api, type SubjectItem, type UserInfo } from "./api/client";

const route = useRoute();
const router = useRouter();
const collapsed = ref(false);
const portalSubjects = ref<SubjectItem[]>([]);
const currentUser = ref<UserInfo>({ user_id: "dev_admin", role: "admin" });

const consoleItems = [
  { path: "/console/overview", label: "工作台概览", icon: Gauge },
  { path: "/console/datasources", label: "数据源与 Schema", icon: Database },
  { path: "/console/subjects", label: "分析主题", icon: Blocks },
  { path: "/console/datasets", label: "数据集与 SQL", icon: Table2 },
  { path: "/console/boards", label: "看板管理", icon: Presentation },
  { path: "/console/mcp", label: "MCP 接入", icon: Cpu },
];

const totalBoards = computed(() =>
  portalSubjects.value.reduce((acc, s) => acc + (s.boards?.length || 0), 0)
);

const userInitial = computed(() =>
  (currentUser.value.user_id || "S").slice(0, 1).toUpperCase()
);

function isBoardActive(subjectCode: string, boardCode: string) {
  return (
    route.path === `/portal/${subjectCode}/${boardCode}` ||
    (route.path === "/portal" &&
      portalSubjects.value[0]?.code === subjectCode &&
      portalSubjects.value[0]?.boards?.[0]?.code === boardCode)
  );
}

function openBoard(subjectCode: string, boardCode: string) {
  router.push(`/portal/${subjectCode}/${boardCode}`);
}

function goHome() {
  router.push("/console/overview");
}

async function loadSidebar() {
  try {
    const [portalRes, overviewRes] = await Promise.all([
      api.listPortalSubjects(),
      api.getOverview().catch(() => null),
    ]);
    portalSubjects.value = portalRes.subjects.filter((s) => (s.boards?.length || 0) > 0);
    if (overviewRes?.user) {
      currentUser.value = overviewRes.user;
    }
  } catch {
    // handled gracefully by individual views
  }
}

provide("portalSubjects", portalSubjects);
provide("reloadPortalSubjects", loadSidebar);

onMounted(loadSidebar);
</script>

<style scoped>
.layout-root {
  display: flex;
  height: 100vh;
  width: 100vw;
  overflow: hidden;
  background: var(--bg-canvas);
}

.sidebar {
  width: 244px;
  flex-shrink: 0;
  background: var(--bg-surface);
  border-right: 1px solid var(--border-subtle);
  display: flex;
  flex-direction: column;
  transition: width 0.2s ease;
}

.sidebar.collapsed {
  width: 64px;
}

.brand-bar {
  height: 56px;
  padding: 0 14px;
  display: flex;
  align-items: center;
  gap: 10px;
  border-bottom: 1px solid var(--border-subtle);
  cursor: pointer;
}

.brand-logo {
  width: 32px;
  height: 32px;
  border-radius: 9px;
  background: linear-gradient(135deg, #2563eb 0%, #0ea5e9 100%);
  color: #fff;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  box-shadow: 0 2px 6px rgba(37, 99, 235, 0.25);
}

.brand-text {
  flex: 1;
  min-width: 0;
}

.brand-name {
  font-size: 15px;
  font-weight: 700;
  letter-spacing: -0.02em;
  line-height: 1.2;
}

.brand-sub {
  font-size: 11px;
  color: var(--text-muted);
}

.expand-wrap {
  display: flex;
  justify-content: center;
  padding: 10px 0 4px;
}

.collapse-btn {
  width: 28px;
  height: 28px;
  border-radius: 7px;
  border: 1px solid transparent;
  background: transparent;
  color: var(--text-muted);
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
}

.collapse-btn:hover {
  background: var(--bg-subtle);
  color: var(--text-primary);
}

.nav-scroll {
  flex: 1;
  overflow-y: auto;
  padding: 12px 10px;
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.nav-section-title {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 11px;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: var(--text-muted);
  padding: 0 8px 6px;
}

.nav-count {
  background: var(--bg-subtle);
  color: var(--text-secondary);
  padding: 1px 6px;
  border-radius: 999px;
  font-size: 10.5px;
}

.subject-group {
  margin-bottom: 8px;
}

.subject-group-label {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 5px 8px 3px;
  font-size: 11.5px;
  font-weight: 600;
  color: var(--text-secondary);
}

.subject-group-label span {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.nav-item {
  width: 100%;
  display: flex;
  align-items: center;
  gap: 9px;
  padding: 8px 10px;
  margin-bottom: 2px;
  border: 0;
  border-radius: 8px;
  background: transparent;
  color: var(--text-secondary);
  font-size: 13px;
  font-weight: 500;
  cursor: pointer;
  text-align: left;
  transition: all 0.14s ease;
}

.nav-item.board-item {
  padding-left: 16px;
}

.nav-item.icon-only {
  justify-content: center;
  padding: 9px 0;
}

.nav-item:hover {
  background: var(--bg-subtle);
  color: var(--text-primary);
}

.nav-item.active {
  background: var(--accent-soft);
  color: var(--accent);
  font-weight: 600;
}

.nav-label {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.empty-nav {
  padding: 8px 10px;
  font-size: 12px;
  color: var(--text-muted);
}

.sidebar-footer {
  padding: 12px;
  border-top: 1px solid var(--border-subtle);
  display: flex;
  justify-content: center;
}

.user-chip {
  width: 100%;
  display: flex;
  align-items: center;
  gap: 9px;
}

.user-avatar {
  width: 30px;
  height: 30px;
  border-radius: 8px;
  background: #e2e8f0;
  color: #334155;
  font-weight: 700;
  font-size: 12.5px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.user-meta {
  flex: 1;
  min-width: 0;
}

.user-name {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--text-primary);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.user-role {
  font-size: 11px;
  color: var(--text-muted);
}

.status-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #10b981;
  box-shadow: 0 0 0 3px rgba(16, 185, 129, 0.16);
}

.main-stage {
  flex: 1;
  min-width: 0;
  height: 100vh;
  overflow-y: auto;
}
</style>
