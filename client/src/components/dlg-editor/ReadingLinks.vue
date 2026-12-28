<template>
  <details class="links" @toggle="toggle">
    <summary><Link2 :size="16"/> {{ t(snapshot ? 'mailLink.name' : 'mailLink.mine') }}</summary>
    <div v-if="state" class="stack">
      <small v-if="state.disabled">{{ t('mailLink.disabled') }}</small>
      <template v-else-if="snapshot">
        <small>{{ t('mailLink.policy') }}</small>
        <small v-if="state.review">{{ t('mailLink.review') }}</small>
        <div class="buttons">
          <select v-model="days" :aria-label="t('mailLink.name')">
            <option v-for="n in [1,7,30]" :key="n" :value="n">{{ t('mailLink.days',{n}) }}</option>
          </select>
          <button :disabled="busy" @click="publish">{{ t('mailLink.issue') }}</button>
        </div>
      </template>
      <small v-if="local">{{ t('mailLink.local') }}</small>
      <small v-if="!state.links.length">{{ t('mailLink.empty') }}</small>
      <article v-for="item in state.links" :key="item.id">
        <button class="snapshot" type="button" :aria-expanded="inspecting===item.id"
          @click="inspecting=inspecting===item.id ? '' : item.id">
          <BookOpen :size="16"/><strong>{{ item.title }}</strong>
          <span>{{ t('mailLink.inspect') }}</span>
        </button>
        <small v-if="item.created">{{ t('mailLink.created') }} {{ new Date(item.created).toLocaleString(locale) }}</small>
        <ReadingSnapshot v-if="inspecting===item.id" :id="item.id" :current="snapshot" @compare="emit('compare',$event)" />
        <small>{{ t('mailLink.until') }} {{ new Date(item.expires).toLocaleString(locale) }}</small>
        <small v-if="item.revoked || item.expired">{{ t('mailLink.gone') }}</small>
        <small v-else-if="!item.reviewed && state.review">{{ t('mailLink.unreviewed') }}</small>
        <template v-else-if="!state.disabled">
          <input :aria-label="t('mailLink.name')" readonly :value="address(item.id)" @focus="($event.target as HTMLInputElement).select()"/>
        </template>
        <div class="buttons">
          <button v-if="!item.revoked && !item.expired && !state.disabled && (item.reviewed || !state.review)" @click="copy(item.id)">
            <Copy :size="14"/>{{ t(copied===item.id ? 'mailLink.copied':'mailLink.copy') }}
          </button>
          <button v-if="!item.revoked && !item.expired" :disabled="busy" @click="withdraw(item,false)">{{ t('mailLink.revoke') }}</button>
          <button :disabled="busy" @click="withdraw(item,true)">{{ t('mailLink.remove') }}</button>
        </div>
      </article>
    </div>
    <p role="status" v-if="busy || message">{{ t(busy ? 'excerpt.loading' : 'mailLink.'+message) }}</p>
  </details>
</template>
<script setup lang="ts">
import { ref } from 'vue';
import { useI18n } from 'vue-i18n';
import { Link2, Copy, BookOpen } from '@lucide/vue';
import ReadingSnapshot from './ReadingSnapshot.vue';
import type { ReadingBatch } from '@/services/readingBatch';
const emit = defineEmits<{compare:[batch:ReadingBatch]}>();
import { ownLinks, publishLink, withdrawLink, type LinkList, type LinkSnapshot, type ReadingLink } from '@/services/readingLinks';
import { getApiBaseUrl } from '@/services/apiClient';
import { isLocalTauriShell } from '@/composables/usePlatform';
const props = defineProps<{snapshot?:LinkSnapshot}>();
const { t,locale } = useI18n();
const days = ref(7);
const busy = ref(false);
const state = ref<LinkList>();
const message = ref('');
const copied = ref('');
const inspecting = ref('');
function toggle(event:Event) {
  inspecting.value = '';
  if ((event.target as HTMLDetailsElement).open) void refresh();
}
const base = isLocalTauriShell.value && getApiBaseUrl() ? getApiBaseUrl().replace(/\/+$/, '') + '/' : location.href.split(/[?#]/)[0];
const local = /^(localhost|127\.|\[::1\]|tauri\.)/.test(new URL(base).hostname);
const address = (id:string) => base+'#/read/'+encodeURIComponent(id);

async function run(action:()=>Promise<void>) {
  if (busy.value) return;
  busy.value = true;
  message.value = copied.value = '';
  try { await action(); }
  catch (e) {
    const key = e instanceof Error ? e.message : '';
    message.value = ['disabled','rejected','size','review_failed'].includes(key) ? key : 'failed';
  } finally { busy.value=false; }
}
function refresh() {
  return run(async()=>{ state.value=undefined; state.value=await ownLinks(); });
}
function publish() {
  const snapshot = props.snapshot;
  if (!snapshot || !window.confirm(t('mailLink.confirm',{title:snapshot.title,n:days.value,count:snapshot.passage.branches.length})
    + '\n' + t('letter.firstLines',{n:snapshot.passage.lines.length}) + ' · ' + snapshot.question)) return;
  return run(async()=>{
    const link = await publishLink(snapshot,days.value);
    state.value?.links.unshift(link);
    inspecting.value=link.id;
  });
}
function withdraw(item:ReadingLink, remove:boolean) {
  if (!window.confirm(t(remove?'mailLink.deleteAsk':'mailLink.revokeAsk',{title:item.title}))) return;
  return run(async()=>{
    await withdrawLink(item.id,remove);
    if (remove && state.value) state.value.links=state.value.links.filter(link=>link.id!==item.id);
    else item.revoked=true;
  });
}
async function copy(id:string) {
  try { await navigator.clipboard.writeText(address(id)); copied.value=id; }
  catch { message.value='manual'; }
}
</script>
<style scoped>
.links { min-width:0; margin:5px 0 12px; color:var(--spark-text); }
summary,button { cursor:pointer; color:var(--spark-revision-mark); }
summary svg { display:inline; vertical-align:middle; }
.stack,article { display:grid; grid-template-columns:minmax(0,1fr); gap:6px; padding-top:10px; overflow-wrap:anywhere; }
.stack { max-height:52dvh; overflow:auto; }
article { border-top:1px solid var(--spark-revision-rule); }
.snapshot { background:transparent; border:0; padding:4px 0; text-align:start; }
.snapshot strong { min-width:0; }
.snapshot span { margin-inline-start:auto; font-size:14px; }
small { color:var(--spark-text-muted); line-height:1.6; }
.buttons,button { display:flex; align-items:center; gap:6px; flex-wrap:wrap; }
button,select,input { font:inherit; min-width:0; margin:0; padding:6px 9px; border-radius:5px; border:1px solid var(--spark-revision-rule); color:inherit; background:var(--spark-revision-paper); }
button:hover { background:var(--spark-revision-wash); }
input { width:100%; font-size:14px; }
</style>
