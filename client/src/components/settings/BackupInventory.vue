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
import {ref,shallowRef} from 'vue';
import {useI18n} from 'vue-i18n';
import {Archive,Download} from '@lucide/vue';
import {UiButton} from '@/components/controls';
import {fetchWithAuth} from '@/services/api';
import {downloadBlob} from '@/utils/downloadBlob';

const databases=['platform','matchbox'] as const;
const volumes=['site','works','shares','component'] as const;
type Volume={status:'listed'|'missing'|'partial'|'unavailable';files:number;bytes:number;index_files:number;index_bytes:number};
type Inventory={
  format:'sparkarc.backup-inventory.v1'; checked_at:string; key:'configured'|'not_found'|'unavailable';
} & Record<typeof databases[number],{backend:string;status:'readable'|'inactive'|'unavailable'}>
  & Record<typeof volumes[number],Volume>;

const {t,locale}=useI18n();
const report=shallowRef<Inventory>();
const busy=ref(false);
const failed=ref(false);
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
    const data:Inventory=await response.json();
    if (data.format!=='sparkarc.backup-inventory.v1') throw new Error();
    report.value=data;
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
.actions,dl>div { display:flex; flex-wrap:wrap; gap:.4em .8em; }
dl>div { justify-content:space-between; padding:.42em 0; border-bottom:1px dashed var(--spark-revision-rule); }
dd { display:flex; flex-wrap:wrap; gap:.5em; margin:0; font-variant-numeric:tabular-nums; }
.attention { border-inline-start:2px solid currentColor; padding-inline-start:.65em; color:var(--spark-revision-mark); }
p { margin-block:.75em; }
</style>
