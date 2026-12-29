<template>
  <details class="inventory">
    <summary><Archive :size="17"/>{{ t('backupInventory.title') }}</summary>
    <p>{{ t('backupInventory.scope') }}</p>
    <div class="actions">
      <UiButton secondary :loading="busy" @click="check">{{ t('backupInventory.check') }}</UiButton>
      <UiButton v-if="report" quaternary @click="save"><Download :size="15"/>{{ t('backupInventory.save') }}</UiButton>
    </div>
    <p v-if="failed" role="alert">{{ t('backupInventory.failed') }}</p>
    <template v-if="report">
      <p role="status">{{ t('backupInventory.checked',{time:new Date(report.checked_at).toLocaleString(locale)}) }}</p>
      <div class="compare" @dragover.prevent @drop.prevent="readLocal($event.dataTransfer?.files)">
        <input ref="picker" hidden type="file" accept=".json" @change="pick"/>
        <UiButton quaternary @click="picker?.click()">{{ t('backupInventory.compare') }}</UiButton>
        <UiButton v-if="previous" quaternary @click="clear">{{ t('backupInventory.clear') }}</UiButton>
        <small>{{ t('backupInventory.local') }}</small>
        <p v-if="invalid" role="alert">{{ t('backupInventory.invalid') }}</p>
        <template v-if="previous">
          <p role="status">{{ t('backupInventory.before',{time:new Date(previous.checked_at).toLocaleString(locale)}) }}</p>
          <p v-if="!changes.length">{{ t('backupInventory.same') }}</p>
          <ul v-else>
            <li v-for="row in changes" :key="row.name">
              <strong>{{ t('backupInventory.'+row.name) }}</strong> · {{ t('backupInventory.'+row.kind) }}
              <small v-if="row.previous && row.current">
                {{ exactStats(row.previous.files,row.previous.bytes) }} → {{ exactStats(row.current.files,row.current.bytes) }}
              </small>
            </li>
          </ul>
          <small>{{ t('backupInventory.limits') }}</small>
        </template>
      </div>
      <dl>
        <div v-for="name in databases" :key="name">
          <dt>{{ t('backupInventory.'+name) }}</dt>
          <dd :class="{attention:report[name].status!=='readable'}">
            {{ report[name].backend }} · {{ t('backupInventory.'+report[name].status) }}
          </dd>
        </div>
        <div>
          <dt>{{ t('backupInventory.key') }}</dt>
          <dd :class="{attention:report.key!=='configured'}">{{ t('backupInventory.'+report.key) }}</dd>
        </div>
        <div v-for="name in volumes" :key="name">
          <dt>{{ t('backupInventory.'+name) }}</dt>
          <dd :class="{attention:report[name].status!=='listed'}">
            <span v-if="report[name].status!=='listed'">{{ t('backupInventory.'+report[name].status) }}</span>
            <span v-if="['partial','listed'].includes(report[name].status)">{{ stats(report[name].files,report[name].bytes) }}</span>
          </dd>
        </div>
        <div v-if="report.works.index_files">
          <dt>{{ t('backupInventory.derived') }}</dt>
          <dd>{{ stats(report.works.index_files,report.works.index_bytes) }}</dd>
        </div>
      </dl>
      <p>{{ t('backupInventory.action') }}</p>
    </template>
  </details>
</template>

<script setup lang="ts">
import {computed,ref,shallowRef} from 'vue';
import {useI18n} from 'vue-i18n';
import {Archive,Download} from '@lucide/vue';
import {UiButton} from '@/components/controls';
import {fetchWithAuth} from '@/services/api';
import {downloadBlob} from '@/utils/downloadBlob';

import {compareInventory,databases,parseInventory,volumes,type Inventory} from '@/services/backupInventory';

const {t,locale}=useI18n();
const report=shallowRef<Inventory>();
const picker=ref<HTMLInputElement>();
const previous=shallowRef<Inventory>();
const invalid=ref(false);
const changes=computed(()=>previous.value && report.value ? compareInventory(previous.value,report.value) : []);
let reading=0;
function clear() {
  reading++;
  invalid.value=false;
  previous.value=undefined;
}
function pick() {
  if (!picker.value) return;
  void readLocal(picker.value.files);
  picker.value.value='';
}
async function readLocal(files?:FileList|null) {
  clear();
  const id=reading;
  try {
    if (files?.length!==1 || files[0].size>32768) throw Error();
    const item=parseInventory(JSON.parse(await files[0].text()));
    if (id===reading) previous.value=item;
  } catch {
    if (id===reading) invalid.value=true;
  }
}
const busy=ref(false);
const failed=ref(false);
function exactStats(n:number,bytes:number) {
  return t('backupInventory.stats',{n,size:bytes.toLocaleString(locale.value)+' B'});
}
function stats(n:number,bytes:number) {
  const unit=bytes>=2**30?3:bytes>=2**20?2:bytes>=1024?1:0;
  const size=(bytes/(1024**unit)).toLocaleString(locale.value,{maximumFractionDigits:2});
  return t('backupInventory.stats',{n,size:size+' '+['B','KiB','MiB','GiB'][unit]});
}
async function check() {
  if (busy.value) return;
  busy.value=true;
  report.value=undefined;
  failed.value=false;
  try {
    const response=await fetchWithAuth('/api/admin/config/backup-inventory',{cache:'no-store'});
    if (!response.ok) throw new Error();
    report.value=parseInventory(await response.json());
  } catch {
    failed.value=true;
  } finally {
    busy.value=false;
  }
}
function save() {
  if (report.value) downloadBlob(new Blob([JSON.stringify(report.value,null,2)],{type:'application/json'}),
    'SparkArc.backup-inventory.json');
}
</script>

<style scoped>
.inventory { line-height:1.65; padding:1em; border-block:1px solid var(--spark-revision-rule); }
summary { cursor:pointer; color:var(--spark-revision-mark); }
summary svg { display:inline; vertical-align:middle; margin-inline:.4em; }
.compare { background:linear-gradient(108deg,var(--spark-revision-wash),transparent); padding:.8em; }
.compare small { display:block; overflow-wrap:anywhere; }
.compare ul { padding-inline-start:1.15em; }
.compare li { margin-block:.45em; }
.actions,dl>div { display:flex; flex-wrap:wrap; gap:.4em .8em; }
dl>div { justify-content:space-between; padding:.42em 0; border-bottom:1px dashed var(--spark-revision-rule); }
dd { display:flex; flex-wrap:wrap; gap:.5em; margin:0; font-variant-numeric:tabular-nums; }
.attention { border-inline-start:2px solid currentColor; padding-inline-start:.65em; color:var(--spark-revision-mark); }
p { margin-block:.75em; }
</style>
