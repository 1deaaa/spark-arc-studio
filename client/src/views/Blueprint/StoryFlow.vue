<template>
  <div class="flow">
    <header>
      <strong>{{ t('studio.overview') }}</strong>
      <small>{{ books.length }} {{ t('studio.drafts') }} · {{ t('workbench.count', { count: total }) }}</small>
      <button :aria-pressed="finding" :aria-label="t('studio.flowFind')" :title="t('studio.flowFind')" @click="toggleFind"><Search :size="16"/></button>
      <button :aria-pressed="onlyForks" @click="onlyForks = !onlyForks"><GitFork :size="16"/>{{ t('studio.forks') }}</button>
      <button :aria-pressed="compact" @click="compact = !compact"><ListCollapse :size="16"/>{{ t('studio.compact') }}</button>
      <slot />
      <button :title="t('views.common.reload')" :aria-label="t('views.common.reload')" @click="refresh++"><RefreshCw :size="15"/></button>
    </header>
    <div v-if="finding" class="finder" @keydown.esc="finding=false">
      <input ref="search" type="search" v-model="query" :aria-label="t('studio.flowFind')" :placeholder="t('studio.flowFind')"/>
      <div v-if="query.trim()" role="status">
        <small v-if="results.length">{{ t('studio.flowCount',{n:results.length}) }}</small>
        <small v-else-if="!pending && !partial">{{ t('studio.flowMiss') }}</small>
        <small v-if="pending">{{ t('studio.flowPending',{n:pending}) }}</small>
        <small v-if="partial">{{ t('studio.flowPartial') }}</small>
      </div>
      <button v-for="hit in results.slice(0,limit)" :key="hit.book+'-'+hit.scene" @click="openHit(hit.book,hit.scene)">
        <small>{{ books[hit.book].name }} · {{ number(hit.scene) }}</small>
        {{ hit.name }}<span v-if="hit.path!==hit.name">↳ {{ hit.path }}</span>
      </button>
      <button v-if="results.length>limit" @click="limit+=24">{{ t('terms.show') }}</button>
    </div>
    <button v-if="previous" class="return" @click="back"><ArrowLeft :size="16"/>{{ t('studio.flowBack',{name:previous.name}) }}</button>
    <div class="spread">
      <nav :aria-label="t('workbench.files')">
        <button v-for="(book, i) in books" :key="book.path" :aria-pressed="current === i"
          :title="book.path" @click="openBook(i)">
          <em>{{ number(i) }}</em><span>{{ book.name }}</span><small>{{ book.failed ? '!' : book.scenes?.length ?? '…' }}</small>
        </button>
      </nav>
      <main ref="paper" :class="{ compact }" @scroll.passive="track">
        <p>{{ t('studio.order') }}</p>
        <section v-for="(book, i) in books" :key="book.path" :data-book="i">
          <h3><em>{{ number(i) }}</em>{{ book.name }}
            <button v-if="book.shown.length && layered" :aria-expanded="isOpen(i)" @click="toggleBook(i)">
              {{ t(isOpen(i)?'studio.flowCollapse':'studio.flowExpand',{n:book.shown.length}) }}
            </button>
            <button @click="emit('open', book.path)">{{ t('workbench.scenes') }}<ChevronRight :size="15"/></button>
          </h3>
          <small v-if="book.failed" role="alert">{{ t('studio.failed') }}</small>
          <small v-else-if="!book.scenes">{{ t('components.agentFlowBlueprint.loading') }}</small>
          <small v-else-if="!book.shown.length">{{ t(onlyForks ? 'studio.noFork' : 'workbench.empty') }}</small>
          <small v-if="book.warning">{{ t('studio.partial') }}</small>
          <div v-if="isOpen(i)" class="stream">
          <FlowInk v-if="!onlyForks && book.shown.length" :scenes="book.shown" :targets="book.index"/>
          <article v-for="scene in book.shown" :key="scene.index" :data-scene="scene.index" tabindex="-1">
            <div>
            <button class="source" @click="emit('open', book.path, scene.index, scene.name)">
              <small>{{ number(scene.index) }}
                <span v-if="scene.gated"> · {{ t('studio.gate') }}</span>
                <span v-if="scene.changes"> · {{ t('studio.after') }}</span>
              </small>
              <strong>{{ scene.name || '—' }}</strong>
              <span v-if="!compact">{{ scene.guide }}</span>
            </button>
            <details v-if="book.incoming.has(scene.index)" class="incoming">
              <summary>{{ t('studio.flowIncoming',{n:book.incoming.get(scene.index)?.length}) }}</summary>
              <button v-for="(path,n) in book.incoming.get(scene.index)" :key="n" @click="follow(i,scene,path.from)">
                {{ number(path.from) }} · {{ path.name }} {{ path.labels.join(' › ') }}
              </button>
            </details>
            </div>
            <div class="branches">
              <div v-for="(step, n) in scene.steps" :key="n" class="branch">
                <span v-if="step.labels.length">{{ step.labels.join(' › ') }}</span>
                <template v-if="step.target">
                  <button v-if="(book.index.get(step.target) ?? -1) >= 0" @click="follow(i,scene,book.index.get(step.target))">
                    <ArrowRight :size="16"/>{{ step.target }}
                  </button>
                  <small v-else>↝ {{ step.target }} · {{ t(book.index.has(step.target) ? 'views.blueprint.mobileNew.duplicateScene' : 'studio.noTarget') }}</small>
                </template>
                <small v-else>{{ step.excerpt }} {{ t(step.rejoins ? 'studio.rejoin' : 'studio.stop') }}</small>
              </div>
              <small v-if="!scene.steps.length">{{ t('studio.noJump') }}</small>
            </div>
          </article>
          </div>
        </section>
      </main>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, ref, shallowReactive, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { ArrowLeft, ArrowRight, ChevronRight, GitFork, ListCollapse, RefreshCw, Search } from '@lucide/vue';
import FlowInk from './FlowInk.vue';
import { useSceneStore } from '@/components/stores/sceneStore';
import { fetchStoryFile } from '@/services/storyService';
import { parseArc } from '@/services/arcParser';
import { mapScenes, matchingPath, sceneLinks, type FlowScene } from './storyFlow';

type Book = { name: string; path: string; scenes?: FlowScene[]; failed?: boolean; warning?: boolean };
const props = defineProps<{ project: string; files: Array<{ name: string; path: string }> }>();
const emit = defineEmits<{ open: [path: string, index?: number, name?: string] }>();
const { t } = useI18n();
const store = useSceneStore();
const catalog = shallowReactive<Book[]>([]);
const refresh = ref(0);
const onlyForks = ref(false);
const compact = ref(true);
const paper = ref<HTMLElement>();
const current = ref(0);
const finding=ref(false);
const search=ref<HTMLInputElement>();
const query=ref('');
const limit=ref(24);
const layered=computed(()=>props.files.length>12);
const expanded=ref(new Set([0]));
const trail=ref<{book:number;scene:number;name:string}[]>([]);
const previous=computed(()=>trail.value.at(-1));
const isOpen=(i:number)=>!layered.value || expanded.value.has(i);
function toggleBook(i:number) {
  if (expanded.value.has(i)) expanded.value.delete(i);
  else expanded.value.add(i);
}
function openBook(i:number) {
  expanded.value.add(i);
  void go(i);
}
function follow(i:number,scene:FlowScene,target?:number) {
  if (target===undefined || target<0 || target===scene.index) return;
  trail.value.push({book:i,scene:scene.index,name:scene.name});
  if (trail.value.length>64) trail.value.shift();
  void go(i,target);
}
function back() {
  const row=trail.value.pop();
  if (row) void go(row.book,row.scene);
}
async function toggleFind() {
  finding.value=!finding.value;
  await nextTick();
  search.value?.focus();
}
function openHit(i:number,scene:number) {
  finding.value=false;
  void go(i,scene);
}
watch(query,()=>{limit.value=24;});
const number = (i: number) => String(i + 1).padStart(2, '0');

// 限制并发和常驻数据量，只保留路线摘要。切换作品后丢弃旧请求结果。
watch([() => props.project, () => props.files, refresh], ([project, files], _, cleanup) => {
  let cancelled = false;
  cleanup(() => { cancelled = true; });
  catalog.splice(0, catalog.length, ...files.map(({ name, path }) => ({ name, path })));
  current.value = 0;
  expanded.value=new Set([0]);
  trail.value=[];
  query.value='';
  let cursor = 0;
  async function readNext() {
    while (!cancelled && cursor < files.length) {
      const i = cursor++;
      const book = catalog[i];
      try {
        const data = await fetchStoryFile(project, book.path);
        if (cancelled) return;
        catalog[i] = { ...book, scenes: mapScenes(parseArc(data.editor_content ?? data.content)), warning: !!data.edit_issue };
      } catch {
        if (!cancelled) catalog[i] = { ...book, failed: true };
      }
    }
  }
  for (let i = 0; i < 3; i++) void readNext();
}, { immediate: true });

const activeScenes = computed(() => Array.isArray(store.scriptData) ? mapScenes(store.scriptData) : undefined);
const links=new WeakMap<FlowScene[],ReturnType<typeof sceneLinks>>();
const books = computed(() => catalog.map(book => {
  const scenes = store.currentFilePath === book.path && store._currentStoryIdentity()?.projectName===props.project && activeScenes.value ? activeScenes.value : book.scenes;
  const shown = onlyForks.value ? (scenes ?? []).filter(scene => scene.steps.some(step => step.labels.length)) : scenes ?? [];
  const data=scenes??[];
  const graph=links.get(data)??sceneLinks(data);
  links.set(data,graph);
  return { ...book, scenes, shown, ...graph };
}));
watch(activeScenes,()=>{trail.value=[];});
const pending=computed(()=>books.value.filter(b=>!b.scenes && !b.failed).length);
const partial=computed(()=>books.value.some(b=>b.failed || b.warning));
const results=computed(()=>{
  const term=query.value.trim().toLowerCase();
  if (!term || !finding.value) return [];
  return books.value.flatMap((book,i)=>(book.scenes??[]).flatMap(scene=>{
    const path=matchingPath(scene,term);
    return path===null?[]:[{book:i,scene:scene.index,name:scene.name,path}];
  }));
});
const total = computed(() => books.value.reduce((sum, book) => sum + (book.scenes?.length ?? 0), 0));
function track() {
  if (!paper.value) return;
  const top = paper.value.getBoundingClientRect().top;
  for (const section of paper.value.querySelectorAll<HTMLElement>('[data-book]')) {
    if (section.getBoundingClientRect().bottom > top + 60) {
      current.value = Number(section.dataset.book);
      break;
    }
  }
}
async function go(i: number, scene?: number) {
  expanded.value.add(i);
  if (scene !== undefined) onlyForks.value = false;
  await nextTick();
  const selector = '[data-book="' + i + '"]' + (scene === undefined ? '' : ' [data-scene="' + scene + '"]');
  const el = paper.value?.querySelector<HTMLElement>(selector);
  el?.scrollIntoView?.({ block: scene === undefined ? 'start' : 'center', inline:'nearest' });
  el?.focus({ preventScroll: true });
  current.value = i;
}
</script>

<style scoped>
.flow { display:flex; flex-direction:column; flex:1; min-height:0; container-type:inline-size; }
.finder {max-height:34dvh;overflow:auto;padding:8px 16px;border-bottom:1px solid var(--spark-border)}
.finder input {width:100%;padding:9px;font:inherit;color:inherit;background:var(--action-paper);border:1px solid var(--action-edge);border-radius:7px}
.finder button,.return {flex-wrap:wrap;overflow-wrap:anywhere}
.finder small {margin-right:8px}
.incoming {margin-left:12px;font-size:13px}
.incoming summary {cursor:pointer;color:var(--action-ink)}
h3 {flex-wrap:wrap;overflow-wrap:anywhere}
header, h3, button, .branch { display:flex; align-items:center; gap:9px; }
header { padding:10px 18px; flex-wrap:wrap; border-bottom:1px solid var(--spark-border); }
header strong { font-size:18px; }
header button:first-of-type,h3 button { margin-left:auto; }
button { background:none; border:0; font:inherit; padding:7px; cursor:pointer; text-align:start; color:var(--spark-primary); }
button:hover, button[aria-pressed=true] { background:linear-gradient(110deg,var(--spark-primary-container),transparent); }
.spread { flex:1; min-height:0; display:grid; grid-template-columns:clamp(195px,22%,345px) minmax(0,1fr); }
nav, main { display:block; min-width:0; min-height:0; overflow:auto; overscroll-behavior:contain; padding:12px clamp(14px,2vw,38px); }
nav { border-right:1px solid var(--spark-border); background:linear-gradient(160deg,var(--spark-primary-container),transparent 310px); padding:16px 12px; }
nav button { width:100%; color:inherit; padding:13px; }
nav button[aria-pressed=true] { box-shadow:inset 2px 0 var(--spark-primary); }
nav span { overflow:hidden; white-space:nowrap; text-overflow:ellipsis; }
nav small { margin-left:auto; }
small, p, .source span { font-size:13px; color:var(--spark-text-muted); }
section { margin-bottom:25px; padding:6px 0 18px; }
h3 { font-size:20px; padding:10px 0; border-bottom:1px solid var(--spark-border); overflow-wrap:anywhere; }
h3 button { font-size:14px; flex:none; }
em { font:italic 18px Georgia,serif; color:var(--spark-primary); }
.stream { position:relative; --gutter:56px; padding-left:var(--gutter); }
article { display:grid; grid-template-columns:minmax(0,42%) minmax(0,1fr); align-items:center; margin-left:10px; border-left:1px dashed var(--spark-border); position:relative; padding:16px 0 16px 24px; gap:26px; overflow-wrap:anywhere; }
article::before { content:''; position:absolute; left:-5px; width:9px; height:9px; transform:rotate(45deg); background:var(--spark-bg); border:1px solid var(--spark-primary); }
article:focus { outline:0; background:linear-gradient(100deg,var(--spark-primary-container),transparent); }
.source { display:grid; gap:5px; padding:8px 12px; color:inherit; }
.source strong { font-weight:500; font-size:18px; }
.branch { position:relative; min-height:42px; padding:4px 0; flex-wrap:wrap; }
.branch::before { content:''; position:absolute; right:100%; top:0; height:100%; width:22px; border-left:1px solid var(--spark-primary); opacity:.45; }
.branch:first-child::before { top:50%; height:50%; border-top-left-radius:10px; }
.branch:last-child::before { height:50%; border-bottom-left-radius:10px; }
.branch:only-child::before { display:none; }
.branch::after { content:''; position:absolute; right:calc(100% + 6px); width:16px; border-top:1px solid var(--spark-primary); opacity:.45; }
.branch button { padding:4px; }
.compact article { padding-block:3px; }
.compact .source { display:flex; flex-wrap:wrap; align-items:baseline; gap:10px; }
.compact .source strong { font-size:16px; }
.compact .branch { min-height:32px; padding:0; }
.compact section { margin-bottom:8px; }
.compact .branches { font-size:14px; }
.compact .branches > small:only-child { opacity:.8; }
@container(max-width:680px) {
  .spread { display:flex; flex-direction:column; }
  nav { display:flex; flex:none; padding:4px; border:0; }
  nav button { width:auto; flex:none; max-width:210px; }
  header { padding:6px 12px; gap:4px; }
  header small { flex:1 0 60%; }
  header button:first-of-type { margin-left:0; }
  header button:last-child { margin-left:auto; }
  header button { font-size:14px; }
  header strong { font-size:15px; }
  article { grid-template-columns:1fr; padding:8px 0 8px 10px; gap:0; }
  .branches { margin-left:24px; }
  .stream { --gutter:30px; }
}
</style>
