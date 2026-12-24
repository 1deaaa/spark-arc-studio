<template>
  <button type="button" class="launch" @click="open">
    <Clapperboard :size="17" />{{ t('ideaStage.launch') }}
  </button>
  <Teleport to="body">
    <dialog ref="dialog" aria-labelledby="idea-stage-title">
      <header>
        <h2 id="idea-stage-title">{{ t('ideaStage.title') }}</h2>
        <button :aria-label="t('playtest.close')" @click="dialog?.close()"><X :size="18" /></button>
      </header>
      <div class="spread">
        <ExcerptStage :key="playback" :scenes="compiled?.scenes" />
        <section class="desk">
          <nav>
            <button v-for="(step, i) in steps" :key="step" :aria-pressed="tab === i" @click="tab = i">
              <span>0{{ i + 1 }}</span>{{ t(`ideaStage.${step}`) }}
            </button>
          </nav>
          <IdeaShelf v-if="project && seed" :key="session" :project="project" :content="content" @load="load" />
          <div v-show="tab === 0" class="page">
            <small>{{ t(sample ? 'ideaStage.sample' : 'ideaStage.seed') }}</small>
            <blockquote>{{ seed }}</blockquote>
            <label>{{ t('ideaStage.opening') }}
              <textarea v-model="novel" rows="6" maxlength="8192" />
            </label>
            <small>{{ t(project ? 'ideaShelf.hint' : 'ideaStage.local') }}</small>
            <div class="actions">
              <button :disabled="!novel.trim()" @click="download(novel, 'opening.txt')">{{ t('ideaStage.text') }}</button>
              <button class="primary" :disabled="!novel.trim()" @click="tab = 1">{{ t('ideaStage.adapt') }} <ArrowRight :size="15" /></button>
            </div>
            <OpeningChapter v-if="project && novelMode" :project="project" :text="novel"
              @committed="emit('committed', $event)" />
          </div>
          <div v-show="tab === 1" class="page">
            <label>{{ t('excerpt.speaker') }}<input v-model="speaker" :placeholder="t('excerpt.narrator')" maxlength="64" /></label>
            <label>{{ t('excerpt.dialogue') }}<textarea v-model="dialogue" rows="3" maxlength="8192" /></label>
            <small>{{ t(override == null ? 'ideaStage.linked' : 'ideaStage.independent') }}</small>
            <button v-if="override != null" @click="restore">{{ t('ideaStage.relink') }}</button>
            <label class="toggle"><input v-model="fork" type="checkbox" />{{ t('excerpt.fork') }}</label>
            <template v-if="fork">
              <div class="branch" v-for="(branch, i) in branches" :key="i">
                <b>{{ i ? 'B' : 'A' }}</b>
                <input v-model="branch.label" :placeholder="t('excerpt.choice')" :aria-label="t('excerpt.choice') + (i + 1)" maxlength="128" />
                <textarea v-model="branch.outcome" rows="2" :placeholder="t('excerpt.outcome')" :aria-label="t('excerpt.outcome') + (i + 1)" maxlength="2048" />
              </div>
            </template>
            <div class="actions">
              <button :disabled="!compiled" @click="download(compiled!.arc, 'story.arc')">{{ t('excerpt.download') }}</button>
              <button class="primary" :disabled="!compiled" @click="tab = 2">{{ t('ideaStage.game') }} <ArrowRight :size="15" /></button>
            </div>
          </div>
          <div v-show="tab === 2" class="page">
            <small>{{ t('ideaStage.package') }}</small>
            <fieldset v-if="fork">
              <legend>{{ t('ideaStage.light') }} · <code>light:main</code></legend>
              <label v-for="(branch, i) in branches" :key="i" class="toggle">
                <input type="checkbox" v-model="branch.lightMain" />{{ i ? 'B' : 'A' }} · {{ branch.label }}
              </label>
            </fieldset>
            <GamePackageExport :arc="compiled?.arc" />
          </div>
          <details>
            <summary>{{ t('ideaStage.director') }}</summary>
            <p>{{ t('ideaStage.handoff') }}</p>
            <textarea :value="brief" rows="5" readonly :aria-label="t('ideaStage.director')" />
            <button @click="prepare">{{ t('ideaStage.prepare') }}</button>
          </details>
        </section>
      </div>
    </dialog>
  </Teleport>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue';
import { useI18n } from 'vue-i18n';
import { ArrowRight, Clapperboard, X } from '@lucide/vue';
import type { IdeaContent, SavedIdea } from '@/services/ideaDrafts';
import OpeningChapter from './OpeningChapter.vue';
import IdeaShelf from './IdeaShelf.vue';
import ExcerptStage from '@/components/dlg-editor/ExcerptStage.vue';
import GamePackageExport from '@/components/dlg-editor/GamePackageExport.vue';
import { compileExcerpt, type StageBranch } from '@/services/excerptScene';
import { downloadBlob } from '@/utils/downloadBlob';

const props = defineProps<{ draft: string; project?: string; novelMode?: boolean }>();
const emit = defineEmits<{ prepare: [text: string]; committed: [project: string] }>();
const { t } = useI18n();
const steps = ['novel', 'script', 'game'] as const;
const dialog = ref<HTMLDialogElement>();
const tab = ref(0);
const sample = ref(false);
const seed = ref('');
const novel = ref('');
const speaker = ref('');
const fork = ref(false);
const branches = ref<StageBranch[]>([]);
const override = ref<string>();
const session = ref(0);
const playback = ref(0);
const content = computed<IdeaContent>(() => ({
  seed: seed.value, novel: novel.value, dialogue: override.value ?? null, speaker: speaker.value,
  fork: fork.value, branches: branches.value,
}));

function load(item: SavedIdea) {
  playback.value++;
  seed.value = item.seed;
  novel.value = item.novel;
  override.value = item.dialogue ?? undefined;
  speaker.value = item.speaker;
  fork.value = item.fork;
  branches.value = item.branches.map(branch => ({ ...branch }));
  sample.value = false;
  tab.value = 0;
}

const dialogue = computed({
  get: () => override.value ?? novel.value,
  set: (value: string) => { override.value = value === novel.value ? undefined : value; },
});
const compiled = computed(() => compileExcerpt(t('excerpt.scene'), speaker.value, dialogue.value,
  fork.value ? branches.value : []));
const brief = computed(() => [
  t('ideaStage.assignment'), seed.value, t('ideaStage.opening'), novel.value,
  t('ideaStage.script'), compiled.value?.arc ?? dialogue.value,
].join('\n\n'));
let previous: string | undefined;
let prepared: string | undefined;

function open() {
  const draft = props.draft.trim();
  if (draft !== previous && draft !== prepared && (previous == null || window.confirm(t('ideaStage.replace')))) {
    session.value++;
    playback.value++;
    previous = draft;
    prepared = undefined;
    sample.value = !draft;
    seed.value = draft || t('ideaStage.example');
    novel.value = draft || t('ideaStage.prose');
    speaker.value = '';
    override.value = undefined;
    fork.value = !draft;
    branches.value = ['a', 'b'].map(key => ({
      lightMain: !draft && key === 'b',
      label: draft ? '' : t(`ideaStage.${key}`),
      outcome: draft ? '' : t(`ideaStage.${key}End`),
    }));
    tab.value = 0;
  }
  dialog.value?.showModal();
}

function restore() {
  if (window.confirm(t('ideaStage.restore'))) override.value = undefined;
}
function prepare() {
  if (props.draft.trim() && props.draft.trim() !== previous && props.draft.trim() !== prepared &&
      !window.confirm(t('ideaStage.replaceInput'))) return;
  prepared = brief.value;
  emit('prepare', prepared);
  dialog.value?.close();
}
function download(body: string, name: string) {
  downloadBlob(new Blob([body], { type: 'text/plain;charset=utf-8' }), name);
}
</script>

<style scoped>
button { cursor: pointer; display: inline-flex; align-items: center; justify-content: center; gap: 6px; font: inherit;
  color: inherit; background: transparent; border: 1px solid var(--spark-revision-rule); padding: 8px 12px; border-radius: var(--spark-radius-sm); }
.launch { border: none; padding: 6px; font-size: 13px; color: var(--spark-text); }
button:disabled { opacity: .5; cursor: default; }
button:enabled:hover, button:focus-visible { outline: 1px solid var(--spark-revision-mark); }
dialog { width: min(1040px, 95vw); padding: 0; margin: auto; border: 1px solid var(--spark-revision-rule);
  border-radius: var(--spark-radius); color: var(--spark-revision-ink); background: var(--spark-revision-paper);
  max-height: 93dvh; font: 14px/1.55 var(--spark-font); overflow: auto; overscroll-behavior: contain; }
dialog::backdrop { background: color-mix(in srgb, var(--spark-stage-bg) 68%, transparent); backdrop-filter: blur(5px); }
header, .actions, nav { display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap; }
header { padding: 12px 18px; position: sticky; top: 0; background: inherit; z-index: 2; border-bottom: 1px solid var(--spark-revision-rule); }
header button, nav button { border: none; }
h2 { font-size: 18px; margin: 0; }
.spread { display: grid; grid-template-columns: 1.1fr 1fr; }
.desk { min-width: 0; max-height: 72dvh; overflow: auto; padding: 0 clamp(16px, 3vw, 32px) 24px; box-sizing: border-box; }
fieldset { border: 1px solid var(--spark-revision-rule); border-radius: var(--spark-radius-sm); min-width: 0; margin: 0; }
fieldset label { padding-block: 5px; overflow-wrap: anywhere; }
code { font: 12px var(--spark-mono); }
nav { position: sticky; top: 0; background: var(--spark-revision-paper); z-index: 1; margin-bottom: 18px; border-bottom: 1px solid var(--spark-revision-rule); }
nav button { padding: 15px 4px; opacity: .75; border-radius: 0; }
nav button[aria-pressed=true] { box-shadow: inset 0 -2px var(--spark-revision-mark); opacity: 1; font-weight: 600; }
nav span, b { font: 12px var(--spark-mono); color: var(--spark-revision-mark); }
.page { display: grid; gap: 12px; animation: enter .24s ease-out; }
blockquote { margin: 0; font-size: 19px; overflow-wrap: anywhere; max-height: 14dvh; overflow: auto; }
label { display: grid; gap: 6px; }
.toggle { display: flex; align-items: center; }
.branch { display: grid; align-items: center; gap: 6px 10px; grid-template-columns: auto minmax(0,1fr); }
.branch textarea { grid-column: 2; }
input:not([type=checkbox]), textarea { font: inherit; font-size: 16px; color: inherit; background: transparent; padding: 9px; width: 100%;
  box-sizing: border-box; border: 1px solid var(--spark-revision-rule); border-radius: var(--spark-radius-sm); resize: vertical; }
small, details { font-size: 13px; color: var(--spark-text); }
.primary { background: var(--action-paper); color: var(--action-ink); border: 1px solid var(--action-edge); }
details { margin-top: 18px; }
summary { cursor: pointer; }
@keyframes enter { from { opacity: 0; transform: translateY(5px); } }
@media (prefers-reduced-motion: reduce) { .page { animation: none; } }
@media (max-width: 740px) {
  .spread { grid-template-columns: minmax(0,1fr); }
  .desk { max-height: none; overflow: visible; }
  nav { position: static; gap: 2px; }
}
</style>
