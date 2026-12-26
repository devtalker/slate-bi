<template>
  <div class="portal-root" :class="{ fullscreen: isFullscreen }">
    <div v-if="activeBoard" class="portal-toolbar">
      <div class="toolbar-left">
        <span class="crumb-subject">{{ activeSubject?.name }}</span>
        <ChevronRight :size="14" class="crumb-sep" />
        <span class="crumb-board">{{ activeBoard.name }}</span>
        <el-tag size="small" effect="plain" type="info" round>
          {{ activeBoard.datasets?.length || 0 }} 个数据集
        </el-tag>
      </div>
      <div class="toolbar-actions">
        <el-button size="small" @click="reloadFrame">
          <RefreshCw :size="13" style="margin-right: 5px;" />刷新
        </el-button>
        <el-button size="small" @click="openNewTab">
          <ExternalLink :size="13" style="margin-right: 5px;" />新窗口
        </el-button>
        <el-button size="small" @click="isFullscreen = !isFullscreen">
          <Minimize2 v-if="isFullscreen" :size="13" style="margin-right: 5px;" />
          <Maximize2 v-else :size="13" style="margin-right: 5px;" />
          {{ isFullscreen ? "退出全屏" : "全屏" }}
        </el-button>
      </div>
    </div>

    <div v-if="frameSrc" class="frame-wrap">
      <iframe
        ref="frameEl"
        :key="frameKey"
        :src="frameSrc"
        sandbox="allow-scripts allow-same-origin allow-downloads"
        class="board-iframe"
      ></iframe>
    </div>

    <div v-else class="empty-portal">
      <el-empty description="当前还没有已发布的看板">
        <el-button type="primary" @click="router.push('/console/mcp')">查看 MCP 接入指引</el-button>
      </el-empty>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, inject, onBeforeUnmount, onMounted, ref, watch, type Ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import { ChevronRight, ExternalLink, Maximize2, Minimize2, RefreshCw } from "lucide-vue-next";
import type { SubjectItem } from "../api/client";

const route = useRoute();
const router = useRouter();
const portalSubjects = inject<Ref<SubjectItem[]>>("portalSubjects", ref([]));

const isFullscreen = ref(false);
const reloadNonce = ref(0);
const frameEl = ref<HTMLIFrameElement | null>(null);

const activeSubject = computed(() => {
  const sid = route.params.subject as string | undefined;
  if (sid) {
    return portalSubjects.value.find((s) => s.id === sid || s.code === sid) || null;
  }
  return portalSubjects.value[0] || null;
});

const activeBoard = computed(() => {
  const subj = activeSubject.value;
  if (!subj || !subj.boards?.length) return null;
  const bid = route.params.board as string | undefined;
  if (bid) {
    return subj.boards.find((b) => b.id === bid || b.code === bid) || subj.boards[0];
  }
  return subj.boards[0];
});

const frameSrc = computed(() => {
  if (!activeSubject.value || !activeBoard.value) return "";
  return `/boards/${activeSubject.value.id}/${activeBoard.value.id}/index.html`;
});

const frameKey = computed(() => `${frameSrc.value}::${reloadNonce.value}`);

function reloadFrame() {
  reloadNonce.value += 1;
}

function openNewTab() {
  if (frameSrc.value) {
    window.open(frameSrc.value, "_blank", "noopener");
  }
}

function onMessage(e: MessageEvent) {
  if (e.data && e.data.source === "slate-sdk" && e.data.type === "resize" && frameEl.value) {
    const minH = window.innerHeight - 49;
    frameEl.value.style.height = `${Math.max(Number(e.data.height || 0), minH)}px`;
  }
}

watch(frameSrc, () => {
  if (frameEl.value) {
    frameEl.value.style.height = "";
  }
});

onMounted(() => window.addEventListener("message", onMessage));
onBeforeUnmount(() => window.removeEventListener("message", onMessage));
</script>

<style scoped>
.portal-root {
  display: flex;
  flex-direction: column;
  min-height: 100%;
  background: var(--bg-canvas);
}

.portal-root.fullscreen {
  position: fixed;
  inset: 0;
  z-index: 2000;
  background: var(--bg-canvas);
  overflow-y: auto;
}

.portal-toolbar {
  height: 48px;
  padding: 0 20px;
  background: var(--bg-surface);
  border-bottom: 1px solid var(--border-subtle);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  position: sticky;
  top: 0;
  z-index: 20;
}

.toolbar-left {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}

.crumb-subject {
  font-size: 13px;
  color: var(--text-muted);
  white-space: nowrap;
}

.crumb-sep {
  color: var(--border-strong);
  flex-shrink: 0;
}

.crumb-board {
  font-size: 14px;
  font-weight: 600;
  color: var(--text-primary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.toolbar-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
}

.frame-wrap {
  flex: 1;
  width: 100%;
}

.board-iframe {
  width: 100%;
  min-height: calc(100vh - 49px);
  border: 0;
  display: block;
  background: transparent;
}

.empty-portal {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 60px 20px;
}
</style>
