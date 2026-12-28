<template>
  <section class="handoff">
    <ExternalBrief />
    <details @toggle="toggle">
      <summary>{{ t('handoffDesk.configure') }}</summary>
      <section v-if="open" class="options" :aria-busy="busy">
        <p>{{ t('handoffDesk.rights') }}</p>
        <div class="row">
          <strong>{{ t('handoffDesk.'+(configured===undefined?'unknown':configured?'configured':'unconfigured')) }}</strong>
          <UiButton size="small" quaternary :disabled="busy" @click="run('status')">
            <RefreshCw :size="15" />{{ t('views.common.reload') }}
          </UiButton>
        </div>
        <p v-if="message" role="status">{{ t(message) }}</p>
        <small>{{ t('handoffDesk.secret') }}</small>
        <UiButton v-if="configured===false" :disabled="busy" @click="run('create')">{{ t('handoffDesk.create') }}</UiButton>
        <label>Streamable HTTP
          <input :value="mcpUnifiedUrl" readonly @focus="selectText" />
        </label>
        <div class="row" v-if="configured">
          <UiButton secondary :disabled="busy" @click="run('key')">{{ t('handoffDesk.copyKey') }}</UiButton>
          <UiButton secondary :disabled="busy" @click="run('json')">{{ t('handoffDesk.copyConfig') }}</UiButton>
        </div>
        <label v-if="manual">{{ t('handoffDesk.manual') }}
          <textarea :value="manual" rows="3" readonly @focus="selectText" @blur="hide" />
        </label>
        <details>
          <summary>{{ t('handoffDesk.template') }}</summary>
          <pre>{{ configuration('YOUR_API_KEY_HERE') }}</pre>
          <label>{{ t('components.mcpConnectCard.legacyControlUrlLabel') }}
            <input :value="mcpLegacyControlUrl" readonly @focus="selectText" />
          </label>
        </details>
        <div v-if="configured" class="row">
          <UiPopconfirm @positive-click="run('reset')">
            <template #trigger><UiButton size="small" :disabled="busy">{{ t('handoffDesk.rotate') }}</UiButton></template>
            {{ t('components.mcpConnectCard.confirmResetKey') }}
          </UiPopconfirm>
          <UiPopconfirm @positive-click="run('revoke')">
            <template #trigger><UiButton size="small" quaternary type="error" :disabled="busy">{{ t('handoffDesk.revoke') }}</UiButton></template>
            {{ t('handoffDesk.confirmRevoke') }}
          </UiPopconfirm>
        </div>
      </section>
    </details>
  </section>
</template>

<script setup lang="ts">
import { ref,onBeforeUnmount } from 'vue';
import { useI18n } from 'vue-i18n';
import { RefreshCw } from '@lucide/vue';
import { UiButton,UiPopconfirm } from '@/components/controls';
import { fetchWithAuth,resolveApiUrl } from '@/services/apiClient';
import ExternalBrief from './ExternalBrief.vue';

const {t}=useI18n();
const open=ref(false);
const busy=ref(false);
const message=ref('');
const configured=ref<boolean>();
const manual=ref('');
const endpoint=(path:string)=>new URL(resolveApiUrl(path),document.baseURI).href;
const mcpUnifiedUrl=endpoint('/api/mcp/');
const mcpLegacyControlUrl=endpoint('/api/mcp/control/');
let expiry:ReturnType<typeof setTimeout> | undefined;
let sequence=0;

function configuration(key:string) {
  return JSON.stringify({
    "mcpServers": {
      "spark-arc": {
        "type": "http",
        "url": mcpUnifiedUrl,
        "headers": {
          "Content-Type": "application/json",
          "Accept": "application/json, text/event-stream",
          "Authorization": key
        }
      }
    }
  },null,2);
}

function selectText(event:Event) { (event.target as HTMLInputElement).select(); }
function hide() {
  clearTimeout(expiry);
  manual.value='';
}
function close() {
  ++sequence;
  hide();
  busy.value=false;
  message.value='';
  configured.value=undefined;
}
onBeforeUnmount(close);
function toggle(event:Event) {
  open.value=(event.currentTarget as HTMLDetailsElement).open;
  if (open.value) void run('status');
  else close();
}
async function run(action:'status'|'key'|'json'|'reset'|'create'|'revoke') {
  if (busy.value) return;
  const id=++sequence;
  hide();
  message.value='';
  busy.value=true;
  try {
    const root='/api/user/mcp-key';
    const write=action==='reset'||action==='create';
    const path=write?'/reset'+(action==='create'?'?create_only=true':''):action==='status'?'/status':'';
    const res=await fetchWithAuth(root+path,{cache:'no-store',method:write?'POST':action==='revoke'?'DELETE':'GET'});
    if (!res.ok) throw new Error('request');
    const data=await res.json();
    if (id!==sequence) return;
    if (data.success!==true) throw new Error('response');
    if (action==='status'||action==='revoke') {
      if (typeof data.configured!=='boolean') throw new Error('status');
      configured.value=data.configured;
      if (action==='revoke') message.value='handoffDesk.revoked';
      return;
    }
    configured.value=typeof data.key==='string' && !!data.key;
    if (!configured.value) return;
    if (write) { message.value='handoffDesk.ready'; return; }
    const secret=action==='key'?data.key:configuration(data.key);
    try {
      await navigator.clipboard.writeText(secret);
      if (id===sequence) message.value='components.mcpConnectCard.copied';
    } catch {
      if (id===sequence) {
        manual.value=secret;
        expiry=setTimeout(hide,30000);
      }
    }
  } catch {
    if (id===sequence) {
      configured.value=undefined;
      message.value='handoffDesk.error';
    }
  } finally {
    if (id===sequence) busy.value=false;
  }
}
</script>

<style scoped>
.handoff { padding:12px 14px; min-width:0; overflow-wrap:anywhere; color:var(--spark-text); }
.options { display:grid; grid-template-columns:minmax(0,1fr); gap:10px; font-size:15px; }
details { border-top:1px dashed var(--spark-revision-rule); margin-top:12px; }
summary { cursor:pointer; padding:10px 0; color:var(--spark-revision-mark); }
.row { display:flex; gap:8px; align-items:center; flex-wrap:wrap; }
input,textarea,pre { display:block; max-width:100%; width:100%; box-sizing:border-box; padding:8px; font:13px/1.6 var(--spark-mono,monospace);
  color:inherit; border-radius:6px; border:1px solid var(--spark-revision-rule); background:var(--spark-revision-paper); }
pre { white-space:pre-wrap; overflow-wrap:anywhere; }
p { margin:0; line-height:1.7; }
small { color:var(--spark-text-muted); }
[role=status] { color:var(--spark-revision-mark); }
</style>
