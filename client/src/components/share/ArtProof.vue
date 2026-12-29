<template>
  <details class="proof" @toggle="toggle">
    <summary><ScanEye :size="16" />{{ t('artProof.title') }}<small v-if="textOnly"> · {{ t('artProof.plain') }}</small></summary>
    <p>{{ t('artProof.scope') }}</p>
    <label>
      <input type="checkbox" v-model="textOnly" />
      {{ t('artProof.textOnly') }}
    </label>
    <div class="row" v-if="roles && roles.length > 1">
      <select v-model="selected" :aria-label="t('artProof.role')">
        <option v-for="person in roles" :key="person.id" :value="person.id">
          {{ person.name }} · #{{ person.id }}
        </option>
      </select>
    </div>
    <slot v-if="person" :person="person" />
    <div class="row">
      <button type="button" :disabled="pending || !job" @click="check">
        {{ t(pending ? 'excerpt.loading' : 'artProof.check') }}
      </button>
    </div>
    <small v-if="failed" role="alert">{{ t('artProof.failed') }}</small>
    <section v-if="result && job" aria-live="polite">
      <strong>{{ t('handoffDesk.kinds.' + job.assetType) }} · {{ result.size }}</strong>
      <p v-for="person in result.characters" :key="person.id">
        {{ person.name }} · #{{ person.id }} · {{ t(person.hasProfile ? 'artProof.profile' : 'artProof.empty') }}
      </p>
      <p class="style">{{ result.styleText || t('artProof.noStyle') }}</p>
      <p v-if="result.references.length">{{ t('artProof.refs') }}</p>
      <ol v-if="result.references.length" :class="{sheet: thumbs.length}">
        <li v-for="(ref,i) in result.references" :key="ref.assetId">
          <img v-if="thumbs[i]" :src="'data:image/png;base64,' + thumbs[i].png" alt="" />
          <span>{{ i + 1 }} · {{ t('artProof.' + ref.role) }}</span> <small>{{ ref.assetId }}</small>
        </li>
      </ol>
      <aside v-if="result.roleChanges?.length || result.omittedReferences.length" role="status">
        <p v-for="change in result.roleChanges" :key="change.assetId">
          {{ t('artProof.changedRole', { id:change.assetId, requested:t('artProof.' + change.requested), actual:t('artProof.' + change.actual) }) }}
          <slot name="revise" :id="change.assetId" />
        </p>
        <p v-for="id in result.omittedReferences" :key="id">
          {{ t('artProof.omitted') }} · {{ id }}
          <slot name="revise" :id="id" />
        </p>
      </aside>
      <details>
        <summary>{{ t('artProof.full') }}</summary>
        <div class="prompt">{{ result.prompt }}</div>
      </details>
      <div class="delivery">
        <small v-if="outputFiles?.length">{{ t('artProof.outputs') }} · {{ outputFiles.join(' · ') }}</small>
        <small>{{ t(result.references.length ? 'artProof.privateImages' : 'artProof.privateText', { count: result.references.length }) }}</small>
        <button type="button" :disabled="pending" @click="download">
          <component :is="needsPreview ? ScanEye : Download" :size="15" />
          {{ t(pending ? 'excerpt.loading' : needsPreview ? 'artProof.sheet' : 'artProof.package') }}
        </button>
        <small v-if="packageError" role="alert">{{ t(packageError) }}</small>
      </div>
    </section>
  </details>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, ref, shallowRef, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { Download, ScanEye } from '@lucide/vue';
import { downloadBlob } from '@/utils/downloadBlob';
import { fetchArtPackage, previewArt, type ArtThumbnail, type ArtProof } from '@/services/presentationService';
import type { ArtRequest } from '@/composables/useArtBrief';

const props = defineProps<{ project: string; jobs: ArtRequest[]; roles?: {id:string;name:string}[]; outputs?: Record<string,string[]> }>();
const textOnly = defineModel<boolean>('textOnly', { required: true });
const { t } = useI18n();
const selected = ref(props.roles?.[0]?.id);
watch(() => props.roles, roles => {
  if (!roles?.some(row => row.id === selected.value)) selected.value = roles?.[0]?.id;
});
const person = computed(() => props.roles?.find(row => row.id === selected.value));
const job = computed(() => props.roles
  ? props.jobs.find(item => item.characterIds?.[0] === selected.value)
  : props.jobs[0]);
const outputFiles = computed(() => person.value ? props.outputs?.[person.value.id] : undefined);
const result = shallowRef<ArtProof>();
const pending = ref(false);
const failed = ref(false);
const thumbs = shallowRef<ArtThumbnail[]>([]);
const needsPreview = computed(() => !!result.value?.references.length && !thumbs.value.length);
const packageError = ref('');
let request: AbortController | undefined;

function reset() {
  request?.abort();
  request = undefined;
  result.value = undefined;
  thumbs.value = [];
  packageError.value = '';
  failed.value = pending.value = false;
}
function toggle(event: Event) {
  if (!(event.target as HTMLDetailsElement).open) reset();
}
watch([() => props.project, () => JSON.stringify([job.value, outputFiles.value])], reset, { flush: 'sync' });
onBeforeUnmount(reset);

async function download() {
  if (pending.value || !result.value || !job.value) return;
  const current = request = new AbortController();
  pending.value = true;
  packageError.value = '';
  try {
    const file = await fetchArtPackage(props.project, job.value, result.value, current.signal,
      needsPreview.value ? undefined : thumbs.value.map(row => row.digest), outputFiles.value);
    if (current.signal.aborted) return;
    if (Array.isArray(file)) thumbs.value = file;
    else if (file) {
      const name = outputFiles.value?.length
        ? outputFiles.value.map((file, i) => {
            const stem = file.replace(/\.png$/, '');
            return i ? stem.split('-').at(-1) : stem;
          }).join('-')
        : 'SparkArc';
      downloadBlob(file, name + '.art.zip');
    }
    else {
      thumbs.value = [];
      packageError.value = 'artProof.changed';
    }
  } catch {
    if (!current.signal.aborted) packageError.value = 'artProof.packageFailed';
  } finally {
    if (request === current) pending.value = false;
  }
}

async function check() {
  if (!job.value || pending.value) return;
  reset();
  const current = request = new AbortController();
  pending.value = true;
  try {
    const proof = await previewArt(props.project, job.value, current.signal);
    if (!current.signal.aborted) result.value = proof;
  } catch {
    if (!current.signal.aborted) failed.value = true;
  } finally {
    if (request === current) pending.value = false;
  }
}
</script>

<style scoped>
aside { border-inline-start:2px solid var(--spark-revision-mark); padding:.4em .7em;
  background:linear-gradient(100deg,var(--spark-revision-wash),transparent); overflow-wrap:anywhere; }
.proof { min-width:0; margin:.5rem 0; overflow-wrap:anywhere; line-height:1.65; }
summary, button { cursor:pointer; color:var(--spark-revision-mark); padding:.4rem 0; font:inherit; }
summary svg { display:inline; vertical-align:middle; margin-inline-end:.35rem; }
p { margin:.35rem 0; }
label, .row { display:flex; align-items:center; flex-wrap:wrap; gap:.55rem; }
input { accent-color:var(--spark-revision-mark); }
select { max-width:100%; font:inherit; color:inherit; background:var(--spark-revision-paper); padding:.3rem; }
section { color:var(--spark-text); padding:.6rem .8rem; border-inline-start:2px solid var(--spark-revision-rule);
  background:linear-gradient(110deg,var(--spark-revision-wash),transparent); }
button { min-height:38px; }
.row { margin-top:.35rem; }
.style,.prompt { max-height:24dvh; overflow:auto; white-space:pre-wrap; }
.style { max-height:7em; }
ol { list-style:none; margin:.5em 0; padding:0; font-size:.92em; }
li small { color:var(--spark-text-muted); }
.sheet { display:grid; grid-template-columns:repeat(auto-fit,minmax(min(100%,108px),1fr)); gap:12px; }
.sheet li { display:flex; flex-direction:column; max-width:180px; }
.sheet img { width:100%; aspect-ratio:4/3; object-fit:contain; background:var(--spark-revision-paper); margin-bottom:5px; }
.delivery { margin-block-start:.55rem; border-block-start:1px dashed var(--spark-revision-rule); padding-block-start:.55rem; }
.delivery small { display:block; }
.delivery button { display:inline-flex; gap:.45rem; align-items:center; }
button:disabled { cursor:wait; opacity:.6; }
</style>
