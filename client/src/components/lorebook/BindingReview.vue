<template>
  <section class="review" :aria-busy="busy">
    <header>
      <div>
        <strong>{{ label('title') }}</strong>
        <p>{{ label('lead') }}</p>
      </div>
      <input ref="picker" hidden type="file" accept=".json,application/json" @change="preview" />
      <UiButton size="small" secondary :disabled="busy" @click="picker?.click()">
        <template #icon><Upload :size="16" /></template>
        {{ label('importUnityManifest') }}
      </UiButton>
    </header>
    <p v-if="error" role="alert">{{ label(error) }}</p>
    <p v-if="applied" role="status">{{ label('importedManifest',{count:applied}) }}</p>
    <template v-if="review">
      <div class="scope">
        <p>{{ label('scope',{count:review.scanned}) }}</p>
        <p v-if="review.skipped" role="alert">{{ label('skipped',{count:review.skipped}) }}</p>
        <p v-if="!review.rows.length">{{ label('unchanged') }}</p>
        <p v-else>{{ label('preserve') }}</p>
      </div>
      <div class="items">
        <article v-for="row in review.rows" :key="row.name" :class="{picked:selected.includes(row.name)}">
          <label>
            <input v-if="row.selectable" v-model="selected" :disabled="busy" type="checkbox" :value="row.name" />
            <LockKeyhole v-else :size="15" />
            <b>{{ row.name }}</b>
            <small :class="{warning:row.reasons.includes('duplicate')}">
              {{ row.reasons.map(key => label(key)).join(' · ') }}
            </small>
          </label>
          <p v-if="review.references[row.name]?.length" class="refs">
            <BookOpen :size="15" /> {{ review.references[row.name][0].scene }}
            {{ label('locations',{count:review.references[row.name].length}) }}
          </p>
          <details>
            <summary>{{ label('compare') }}</summary>
            <div v-for="side in (['before','after'] as const)" :key="side">
              <template v-if="row[side].length">
                <small>{{ label(side) }}</small>
                <div v-for="(action,i) in row[side]" :key="i">
                  <code>{{ signature(action) }}</code>
                  <p v-if="action.act_type || action.act_description">{{ [action.act_type,action.act_description].filter(Boolean).join(' · ') }}</p>
                  <code v-if="Object.keys(action.act_args).length">{{ JSON.stringify(action.act_args) }}</code>
                </div>
              </template>
            </div>
            <p v-for="(ref,i) in review.references[row.name]" :key="i">
              {{ ref.file }} · {{ ref.scene }} · {{ label('line',{line:ref.line}) }}
            </p>
          </details>
        </article>
      </div>
      <footer>
        <UiButton quaternary :disabled="busy" @click="reset">{{ t('common.cancel') }}</UiButton>
        <UiButton v-if="review.rows.some(row=>row.selectable)" type="primary" :disabled="busy || !selected.length" @click="apply">
          {{ label('apply',{count:selected.length}) }}
        </UiButton>
      </footer>
    </template>
  </section>
</template>

<script setup lang="ts">
import { ref, shallowRef, watch, onBeforeUnmount } from 'vue';
import { useI18n } from 'vue-i18n';
import { BookOpen, LockKeyhole, Upload } from '@lucide/vue';
import { UiButton } from '@/components/controls';
import { applyActionManifest, reviewActionManifest, type BindingTarget, type BindingReview } from '@/services/storyService';
import { useActionBindingStore } from '@/components/stores/actionBindingStore';

const props = defineProps<{project:string}>();
const emit = defineEmits<{ reviewing:[open:boolean] }>();
const store = useActionBindingStore();
const { t } = useI18n();
const label = (key:string, params:Record<string,number>={}) => t('components.bindingEditor.'+key, params);
const picker = ref<HTMLInputElement>();
const review = shallowRef<BindingReview>();
const selected = ref<string[]>([]);
const applied = ref(0);
const error = ref('');
const busy = ref(false);
let manifest:unknown;
let sequence = 0;

function signature(action:BindingTarget) {
  const args = action.parameters.map(p => [p.type,p.name].filter(Boolean).join(' ') +
    (p.optional ? ' = ' + JSON.stringify(p.default_value) : ''));
  return [action.handler_type,action.func_name].filter(Boolean).join('.') + '(' + args.join(', ') + ')';
}
function reset() {
  ++sequence;
  error.value = '';
  selected.value = [];
  review.value = undefined;
  manifest = undefined;
  busy.value = false;
  applied.value = 0;
  emit('reviewing',false);
}
watch(() => props.project, reset, {flush:'sync'});
onBeforeUnmount(() => { ++sequence; });

async function preview(event:Event) {
  const input = event.target as HTMLInputElement;
  const file = input.files?.[0];
  input.value = '';
  if (!file || busy.value) return;
  reset();
  const id = sequence;
  busy.value = true;
  try {
    const parsed = JSON.parse(await file.text());
    if (id !== sequence) return;
    const result = await reviewActionManifest(props.project,parsed);
    if (id !== sequence) return;
    manifest = parsed;
    review.value = result;
    selected.value = result.rows.filter(row=>row.selectable && row.reasons.includes('added')).map(row=>row.name);
    emit('reviewing',true);
  } catch {
    if (id === sequence) error.value = 'invalid';
  } finally {
    if (id === sequence) busy.value = false;
  }
}
async function apply() {
  if (busy.value || !review.value || !selected.value.length) return;
  const id = sequence;
  const project = props.project;
  busy.value = true;
  try {
    const result = await applyActionManifest(project,manifest,review.value.revision,selected.value);
    store.acceptImport(project,result.bindings);
    if (id !== sequence) return;
    reset();
    applied.value = result.applied;
  } catch (e) {
    if (id !== sequence) return;
    if (e instanceof Error && e.message === 'stale') {
      reset();
      error.value = 'stale';
      await store.load(project,true).catch(()=>{ if (project === props.project) error.value = 'loadError'; });
    } else error.value = 'saveError';
  } finally {
    if (id === sequence) busy.value = false;
  }
}
</script>

<style scoped>
.review { color:var(--spark-text); overflow-wrap:anywhere; padding:12px 2px; }
header,footer,label,.refs { display:flex; flex-wrap:wrap; align-items:center; gap:8px; }
header { justify-content:space-between; }
header div { flex:1 1 230px; }
strong { font-size:1.12em; }
p { margin:4px 0; line-height:1.65; }
header p,small,.scope { color:var(--spark-text-muted); }
[role=status],.refs,summary { color:var(--spark-primary); }
[role=alert],.warning { color:var(--spark-revision-cut); }
.scope { margin-top:12px; }
.items { max-height:48dvh; overflow:auto; overscroll-behavior:contain; }
article { border-top:1px dashed var(--spark-revision-rule); padding:10px; }
.picked { background:linear-gradient(100deg,color-mix(in oklab,var(--spark-primary) 9%,transparent),transparent 90%); }
label { min-height:32px; }
label:has(input),summary,input { cursor:pointer; }
input { width:18px; height:18px; accent-color:var(--spark-primary); margin:0; }
details { padding:5px 0; }
details small,code { display:block; margin:6px 0; }
code { font-size:.9em; white-space:pre-wrap; }
footer { justify-content:flex-end; border-top:1px solid var(--spark-revision-rule); padding-top:10px; }
@media(prefers-reduced-motion:no-preference) {
  .scope,details[open] > div { animation:ink .25s ease-out; }
  @keyframes ink { from {opacity:0; transform:translateY(4px)} }
}
</style>
