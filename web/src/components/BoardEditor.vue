<script setup lang="ts">
import { computed, onBeforeUnmount, reactive, ref } from "vue";
import { ElMessage, ElMessageBox } from "element-plus";
import { Code2, Eye, Copy, Save, ArrowUpRight } from "lucide-vue-next";
import { EditorView, basicSetup } from "codemirror";
import { html } from "@codemirror/lang-html";
import { api, type DatasetItem, type VisibilityType } from "../api/client";
import { boardTemplate } from "../utils/boardTemplate";

const props = defineProps<{ subject: string; id?: string; preview: boolean; datasets: DatasetItem[] }>();
const emit = defineEmits(["close", "saved"]);
const form = reactive({
  name: "", code: "", description: "", visibility: "owner" as VisibilityType,
  allowlist: [] as string[], datasets: [] as string[], html: boardTemplate(props.subject),
});
const host = ref<HTMLElement>();
let editor: EditorView | undefined;
const busy = ref(false);
const error = ref("");
const original = ref("");
const dirty = computed(() => !!original.value && original.value !== JSON.stringify(form));
const showing = ref(false);
const snapshot = ref("");
const detected = ref<string[]>([]);
const related = computed(() => [...new Set([...form.datasets, ...detected.value])]);
const message = (e: unknown) => e instanceof Error ? e.message : "操作失败";

async function init() {
  busy.value = true;
  try {
    if (props.id) {
      const { board, html } = await api.getBoard(props.subject, props.id);
      const { name, code, description, visibility, allowlist, datasets } = board;
      Object.assign(form, { name, code, description, visibility, allowlist, datasets, html });
    }
    if (!host.value) return;
    original.value = JSON.stringify(form);
    editor = new EditorView({
      parent: host.value,
      doc: form.html,
      extensions: [basicSetup, html(), EditorView.lineWrapping,
        EditorView.updateListener.of(update => {
          if (update.docChanged) form.html = update.state.doc.toString();
        })],
    });
    if (props.preview) await preview();
  } catch (e) {
    error.value = message(e);
  } finally {
    busy.value = false;
  }
}
onBeforeUnmount(() => editor?.destroy());

async function preview() {
  const source = form.html;
  busy.value = true;
  error.value = "";
  try {
    detected.value = (await api.previewBoard(source)).datasets;
    snapshot.value = source;
    showing.value = true;
  } catch (e) {
    error.value = message(e);
  } finally {
    busy.value = false;
  }
}

function insert(d: DatasetItem) {
  if (!editor) return;
  const params = Object.fromEntries(d.params.map(key => [key, ""]));
  const query = `slate.query("${d.id}", ${JSON.stringify(params)}, "${props.subject}")`;
  const marker = "// 在此插入查询";
  const index = form.html.indexOf(marker);
  if (index >= 0) {
    editor.dispatch({ changes: { from: index, to: index + marker.length, insert: `render(${query});` } });
  } else {
    editor.dispatch(editor.state.replaceSelection(query));
  }
  editor.focus();
}

async function save() {
  if (!form.name.trim() || !form.html.trim()) return ElMessage.warning("请填写看板名称和 HTML 源码");
  busy.value = true;
  error.value = "";
  try {
    await api.saveBoard(props.subject, { ...form, id: props.id });
    ElMessage.success("看板已保存");
    emit("saved");
  } catch (e) {
    error.value = message(e);
  } finally {
    busy.value = false;
  }
}

async function close() {
  if (busy.value) return;
  if (dirty.value) {
    try {
      await ElMessageBox.confirm("关闭后将丢弃本次修改。", "看板尚未保存", { confirmButtonText: "丢弃修改" });
    } catch { return; }
  }
  emit("close");
}

async function copy() {
  try {
    await navigator.clipboard.writeText(form.html);
    ElMessage.success("已复制 HTML");
  } catch { ElMessage.warning("请在编辑器中手动复制") }
}
</script>

<template>
  <el-dialog :model-value="true" width="94vw" top="4vh" append-to-body :close-on-click-modal="false"
    :before-close="close" @opened="init">
    <template #header>
      <div class="bar">
        <strong>{{ id ? form.name || '编辑看板' : '新建看板' }}</strong>
        <span v-if="dirty">未保存</span>
        <div class="push"></div>
        <el-button v-if="id" @click="$router.push('/portal/' + subject + '/' + id)" :disabled="dirty || busy">
          打开看板 <ArrowUpRight :size="15"/>
        </el-button>
        <el-button type="primary" :disabled="busy || !original" @click="save"><Save :size="15"/>保存看板</el-button>
      </div>
    </template>
    <el-alert v-if="error" type="error" :title="error" @close="error = ''"/>
    <div v-loading="busy" class="studio">
      <main>
        <div class="bar tools">
          <el-button-group>
            <el-button :type="!showing ? 'primary' : 'default'" @click="showing = false"><Code2 :size="16"/>源码</el-button>
            <el-button :type="showing ? 'primary' : 'default'" :disabled="!original" @click="preview"><Eye :size="16"/>预览</el-button>
          </el-button-group>
          <span>{{ showing ? '当前草稿' : 'index.html' }}</span>
          <el-button class="push" text @click="copy"><Copy :size="14"/>复制源码</el-button>
        </div>
        <div v-show="!showing" ref="host" class="source"></div>
        <iframe v-if="showing" title="看板预览" sandbox="allow-scripts allow-same-origin allow-downloads" :srcdoc="snapshot"></iframe>
      </main>
      <aside>
        <h3>看板设置</h3>
        <el-form label-position="top" :disabled="!original">
          <el-form-item label="看板名称" required><el-input v-model="form.name" placeholder="例如 月度销售概览"/></el-form-item>
          <el-form-item label="业务编码"><el-input v-model="form.code" placeholder="可选，如 sales_monthly"/></el-form-item>
          <el-form-item label="描述"><el-input v-model="form.description" type="textarea" :rows="2"/></el-form-item>
          <el-form-item label="可见范围">
            <el-select v-model="form.visibility">
              <el-option value="owner" label="仅创建者"/><el-option value="authenticated" label="已登录用户"/>
              <el-option value="allowlist" label="指定用户"/>
            </el-select>
          </el-form-item>
          <el-form-item v-if="form.visibility === 'allowlist'" label="允许访问的用户 ID">
            <el-select v-model="form.allowlist" multiple filterable allow-create default-first-option placeholder="输入 ID 后回车"/>
          </el-form-item>
          <h3>使用的数据集</h3>
          <el-select v-model="form.datasets" multiple filterable placeholder="声明依赖的数据集">
            <el-option v-for="d in datasets" :key="d.id" :label="d.name" :value="d.id"/>
          </el-select>
          <p>保存时自动补充源码中识别出的引用。动态调用请手动声明。</p>
          <template v-if="showing">
            <div v-for="key in related" :key="key" class="row">{{ datasets.find(d => d.id === key)?.name || key }}</div>
          </template>
          <template v-else>
            <h3>插入查询</h3>
            <p>首次插入会填充模板，之后在光标处插入。请按需填写参数。</p>
            <div v-for="d in datasets" :key="d.id" class="row" :title="d.id">
              {{ d.name }}<el-button link type="primary" @click="insert(d)">插入</el-button>
            </div>
            <p v-if="!datasets.length">当前主题暂无数据集</p>
          </template>
        </el-form>
      </aside>
    </div>
  </el-dialog>
</template>

<style scoped>
.studio { display:grid; grid-template-columns:minmax(0,1fr) 300px; gap:16px; height:77vh; color:#202238 }
.bar,.row { display:flex; align-items:center; gap:10px }
.bar { margin-right:30px }
.bar strong { font-size:18px; overflow:hidden; white-space:nowrap; text-overflow:ellipsis }
.bar span,p { color:#697187; font-size:12px; line-height:1.6 }
.push { margin-left:auto }
.tools { margin:0; padding:10px 14px; border-bottom:1px solid #e7e9f1 }
main,aside { border:1px solid #e7e9f1; border-radius:12px; overflow:hidden; background:white }
main { display:flex; flex-direction:column }
.source,iframe { flex:1; min-height:0; width:100%; border:0; overflow:hidden }
.source :deep(.cm-editor) { height:100%; font:13px/1.65 var(--font-mono) }
.source :deep(.cm-scroller) { overflow:auto }
aside { padding:18px; overflow:auto }
h3 { font-size:15px; margin:0 0 16px }
.row { padding:10px 0; justify-content:space-between; border-top:1px solid #eee; overflow-wrap:anywhere }
.bar :deep(svg) { margin-right:5px }
@media(max-width:800px) {
  .studio { grid-template-columns:1fr; grid-template-rows:55vh auto; overflow:auto }
  aside { overflow:visible }
  .bar { flex-wrap:wrap; gap:4px }
}
</style>
