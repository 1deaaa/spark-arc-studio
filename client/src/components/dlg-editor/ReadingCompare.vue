<template>
  <section class="archive">
    <div class="bar">
      <button :disabled="busy" @click="save"><Archive :size="15"/>{{ t('batch.save') }}</button>
      <button :disabled="busy" @click="file?.click()"><BookOpenCheck :size="15"/>{{ t('batch.open') }}</button>
      <input hidden ref="file" type="file" accept=".json" @change="read"/>
    </div>
    <small>{{ t('batch.private') }}</small>
    <p role="alert" v-if="error">{{ t('batch.invalid') }}</p>
    <template v-if="past">
      <header><strong>{{ past.title || t('batch.old') }} · {{ past.version.slice(0,8) }}</strong>
        <button :aria-label="t('letter.back')" @click="past = undefined"><X :size="14"/></button>
      </header>
      <p>{{ past.question }}</p>
      <p v-if="past.question !== question">{{ t('batch.question') }}</p>
      <button v-if="past.version === version" @click="emit('restore',past.replies); past = undefined">{{ t('batch.merge') }}</button>
      <section v-if="routes" class="routes">
        <strong>{{ t('routeReview.heading') }}</strong>
        <small>{{ t('routeReview.counts',{added:routes.added.length,removed:routes.removed.length,changed:routes.changed.length,same:routes.unchanged}) }}</small>
        <small v-if="routes.added.length || routes.removed.length">{{ t('routeReview.renamed') }}</small>
        <details v-if="routes.added.length" open>
          <summary>{{ t('routeReview.added') }}</summary>
          <button v-for="i in routes.added" :key="i" @click="emit('locate',0,i)">
            {{ copy.branches[i].label }} <ArrowUpRight :size="15"/>
          </button>
        </details>
        <details v-if="routes.removed.length">
          <summary>{{ t('routeReview.removed') }}</summary>
          <p v-for="i in routes.removed" :key="i">{{ past.copy.branches[i].label }}</p>
        </details>
        <details v-for="change in routes.changed" :key="change.index">
          <summary>{{ copy.branches[change.index].label }} · {{ t('routeReview.'+change.kind,{n:change.turn+1}) }}</summary>
          <div class="pair">
            <section v-for="(side,i) in [change.old,change.now]" :key="i">
              <small>{{ t(i?'routeReview.now':'routeReview.old') }}</small>
              <p v-for="(text,j) in side" :key="j">{{ text }}</p>
              <p v-if="!side.length">—</p>
            </section>
          </div>
          <button @click="emit('locate',change.line,change.index)">
            {{ t('routeReview.play') }} <ArrowUpRight :size="15"/>
          </button>
        </details>
      </section>
      <div class="pair">
        <section v-for="(item,i) in [past, current]" :key="i">
          <b>{{ t(i ? 'batch.now':'batch.old') }} · {{ item.copy.pause }}</b>
          <small>{{ t('letter.inbox',{n:item.replies.length}) }}</small>
          <small v-for="(quote,j) in item.copy.lead" :key="j">{{ j+1 }} · {{ quote }}</small>
          <small v-if="item.copy.imprint">{{ t('studioTask.extras') }} · {{ item.copy.imprint }}</small>
          <p>{{ item.copy.speaker }}</p>
          <details v-for="(fork,j) in item.copy.branches" :key="j">
            <summary>{{ fork.label }} · {{ item.replies.filter(r => r.branch === j).length }}</summary>
            <p>{{ fork.lines.join('\n') }}</p>
            <small v-for="(change,k) in fork.changes" :key="k">{{ change.item }} {{ change.delta }}</small>
          </details>
        </section>
      </div>
      <label><input type="checkbox" v-model="all"/> {{ t('batch.all') }}</label>
      <p v-if="!visible.length">{{ t('batch.noText') }}</p>
      <section v-for="row in visible" :key="row.index" class="diff">
        <div class="pair">
          <p>{{ row.index+1 }} · {{ row.old || '—' }}</p>
          <p>{{ row.index+1 }} · {{ row.current || '—' }}</p>
        </div>
        <template v-if="row.old && !row.same">
          <button v-if="picking !== row.index" @click="picking = row.index">{{ t('postDesk.jump') }}</button>
          <label v-else>{{ t('batch.check') }}
            <select v-model="mapping[row.index]" @change="picking = undefined">
              <option :value="undefined">{{ t('batch.unpaired') }}</option>
              <option v-for="(line,i) in copy.lines" :key="i" :value="i">
                {{ row.candidates.includes(i) ? '✦ ' : '' }}{{ i+1 }} · {{ line.slice(0,36) }}
              </option>
            </select>
          </label>
        </template>
        <button v-if="target(row) !== undefined" @click="emit('line',target(row)!)">
          {{ t('batch.locate',{n: target(row)! + 1}) }}
        </button>
        <div v-if="row.old" class="pair">
          <section v-for="(item,i) in [past,current]" :key="i">
            <p v-for="reply in item.replies.filter(r => r.line === (i ? target(row) : row.index))" :key="reply.id">
              {{ reply.before }} → {{ reply.after || '—' }}
            </p>
          </section>
        </div>
      </section>
      <details>
        <summary>{{ t('batch.history') }} · {{ past.replies.length }}</summary>
        <article v-for="reply in past.replies" :key="reply.id">
          <small>{{ reply.question }}</small>
          <button type="button" @click="emit('revisit',reply,past)">{{ t('letter.revisit') }}</button>
          <small v-if="reply.inspection">{{ t('studioTask.'+reply.inspection) }}</small>
          <p v-if="reply.line !== null">✦ {{ past.copy.lines[reply.line] }}</p>
          <b v-if="reply.branch !== null">{{ past.copy.branches[reply.branch].label }}</b>
          <small v-if="reply.suspicion !== undefined">{{ t('letter.suspect') }} · {{ readingPath(past.copy,reply.branch)[reply.suspicion] }}</small>
          <small v-if="reply.confirmation !== undefined">{{ t('letter.certain') }} · {{ readingPath(past.copy,reply.branch)[reply.confirmation] }}</small>
          <p>{{ reply.before }} → {{ reply.after || '—' }}</p>
          <ReplyMargins :copy="past.copy" :reply="reply" readonly />
        </article>
      </details>
    </template>
  </section>
</template>
<script setup lang="ts">
import { computed, ref, shallowRef, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import {compareReadingRoutes} from '@/services/readingRoutes';
import { ArrowUpRight, Archive, BookOpenCheck, X } from '@lucide/vue';
import { compareLines, maxBatchBytes, parseBatch, serializeBatch, type ReadingBatch } from '@/services/readingBatch';
import ReplyMargins from './ReplyMargins.vue';
import { readingPath } from '@/services/readingLetter';
import { downloadBlob } from '@/utils/downloadBlob';

const props = defineProps<ReadingBatch>();
const emit = defineEmits<{ revisit:[reply:ReadingBatch['replies'][number],source:ReadingBatch]; locate:[line:number,branch:number]; line:[index:number]; restore:[replies:ReadingBatch['replies']] }>();
const { t } = useI18n();
const past = shallowRef<ReadingBatch>();
const current = props;
const routes=computed(()=>past.value && compareReadingRoutes(past.value.copy,props.copy));
const busy = ref(false);
const file = ref<HTMLInputElement>();
const error = ref(false);
const all = ref(false);
const picking = ref<number>();
const mapping = ref<Record<number, number | undefined>>({});
const rows = computed(() => compareLines(past.value?.copy.lines ?? [], props.copy.lines));
const visible = computed(() => rows.value.filter(row => all.value || !row.same));
const target = (row:typeof rows.value[number]) => row.same ? row.index : mapping.value[row.index];
watch([past, () => props.version], () => { mapping.value = {}; picking.value = undefined; all.value = false; });
async function save() {
  busy.value = true;
  error.value = false;
  try {
    const raw = serializeBatch(props);
    const snapshot = await parseBatch(raw);
    past.value = snapshot;
    downloadBlob(new Blob([raw], {type:'application/json'}), 'SparkArc-'+snapshot.version.slice(0,8)+'.batch.json');
  } catch { error.value = true; }
  finally { busy.value = false; }
}
async function read() {
  const item = file.value?.files?.[0];
  if (!item) return;
  file.value!.value = '';
  busy.value = true;
  error.value = false;
  try {
    if (item.size > maxBatchBytes) throw new Error('size');
    past.value = await parseBatch(await item.text());
  } catch { error.value = true; }
  finally { busy.value = false; }
}
</script>
<style scoped>
.archive { display:grid; gap:8px; min-width:0; grid-template-columns:minmax(0,1fr); }
.routes {padding:12px 10px;background:linear-gradient(108deg,var(--spark-revision-wash),transparent 92%);border-inline-start:2px solid var(--spark-revision-mark);overflow-wrap:anywhere}
.routes details {padding-block:7px;border-bottom:1px solid var(--spark-revision-rule)}
.routes button {display:flex;max-width:100%;white-space:normal;text-align:start}
.routes summary,.routes strong {color:var(--spark-revision-mark)}
.archive {container-type:inline-size}
@container (max-width:450px) { .archive .pair {grid-template-columns:minmax(0,1fr)} }
.bar,header { display:flex; align-items:center; gap:8px; flex-wrap:wrap; }
header { justify-content:space-between; border-top:1px solid var(--spark-revision-rule); padding-top:12px; }
.pair { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:12px; }
.pair>* { padding:6px; border-left:2px solid var(--spark-revision-rule); }
.pair>*+* { border-color:var(--spark-primary); background:linear-gradient(115deg,var(--spark-revision-wash),transparent); }
article,.diff { padding-block:8px; border-top:1px solid var(--spark-revision-rule); }
summary,button { cursor:pointer; }
button,select { display:inline-flex; gap:6px; align-items:center; padding:6px; color:var(--spark-revision-mark); background:var(--spark-revision-paper); border:1px solid var(--spark-revision-rule); border-radius:5px; font:inherit; margin:0; max-width:100%; }
select { width:100%; }
b,small { display:block; }
small,label { color:var(--spark-text-muted); font-size:13px; }
p { white-space:pre-wrap; margin:3px 0; }
</style>
