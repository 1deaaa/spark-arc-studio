<template>
  <div class="playtest" @click.stop>
    <button class="pin" :class="{ recording }" :aria-label="title" :title="title" @click="open">
      <MessageSquarePlus :size="19" />
    </button>
    <dialog ref="dialog" aria-labelledby="report-title" @close="clear">
      <header>
        <h2 id="report-title">{{ t('playtest.title') }}</h2>
        <button :aria-label="t('playtest.close')" @click="dialog?.close()"><X :size="18" /></button>
      </header>
      <nav v-if="snapshot.owner">
        <button :aria-pressed="!importing" @click="importing = false">{{ t('playtest.create') }}</button>
        <button :aria-pressed="importing" @click="importing = true">{{ t('playtest.import') }}</button>
      </nav>
      <button v-if="importing && card" class="replace" @click="raw = ''">{{ t('choiceTrail.replace') }}</button>
      <label v-if="importing && !card" class="paste">{{ t('playtest.paste') }}
        <textarea v-model="raw" rows="3" maxlength="16384" spellcheck="false" />
      </label>
      <p v-if="importing && raw && !card" role="alert">{{ t(parsed === 'mismatch' ? 'playtest.mismatch' : 'playtest.invalid') }}</p>
      <article v-if="view">
        <small>{{ view.scene }} <code>{{ snapshot.snapshot.slice(0, 10) }}</code></small>
        <div v-if="view.choices.length" class="path">{{ view.choices.join(' → ') }}</div>
        <blockquote>{{ view.quote }}</blockquote>
      </article>
      <template v-if="!importing && view">
        <div class="kinds">
          <button v-for="value in issueKinds" :key="value" :aria-pressed="kind === value" @click="kind = value">
            {{ t(`playtest.${value}`) }}
          </button>
        </div>
        <label>{{ t('playtest.note') }}
          <textarea v-model="note" maxlength="600" rows="3" />
        </label>
        <details v-if="!recording && capture && !note.trim()" class="record">
          <summary>{{ t('choiceTrail.begin') }}</summary>
          <p>{{ t('choiceTrail.memory') }}</p>
          <button @click="begin">{{ t('choiceTrail.start') }}</button>
        </details>
        <div v-if="recording" class="record">
          <small>{{ t('choiceTrail.active') }}</small>
          <button @click="discard">{{ t('choiceTrail.clear') }}</button>
        </div>
        <label class="attach" v-if="trail">
          <input v-model="include" type="checkbox" />
          {{ t('choiceTrail.attach', { n: trail.steps.length }) }}
        </label>
        <button v-if="layout" class="layout" :aria-pressed="attachLayout" @click="attachLayout=!attachLayout">
          {{ t(attachLayout ? 'playtest.layoutOn':'playtest.layoutOff', {format:t('imageTrial.'+layout.format),scale:layout.scale}) }}
        </button>
        <p v-if="attachLayout">{{ t('playtest.layoutScope') }}</p>
        <p v-if="include || !attachLayout">{{ t(include ? 'choiceTrail.scope' : 'playtest.privacy') }}</p>
        <PlaytestTrail v-if="include && history" :stories="stories" :history="history" :can-jump="false" />
        <p v-else-if="include" role="alert">{{ t('choiceTrail.invalid') }}</p>
        <details :open="manual">
          <summary>{{ t('playtest.contents') }}</summary>
          <textarea :aria-label="t('playtest.contents')" readonly :value="encoded" rows="4" @focus="selectAll" />
        </details>
        <button class="primary" :disabled="!encoded" @click="copy"><Copy :size="16" />{{ t('playtest.copy') }}</button>
        <p v-if="copied || manual" role="status">{{ t(copied ? 'playtest.copied' : 'playtest.manual') }}</p>
      </template>
      <template v-else-if="card">
        <strong>{{ t(`playtest.${card.kind}`) }}</strong>
        <p class="note">{{ card.note }}</p>
        <details>
          <summary>{{ t('playtest.toDesk') }}</summary>
          <p>{{ t('playtest.toDeskHint') }}</p>
          <label v-if="turns.length">{{ t('playtest.locatorTarget') }}
            <select v-model="turn" style="max-width:100%">
              <option :value="-1">{{ t('playtest.reportedLine') }}</option>
              <option v-for="step in turns" :key="step.index" :value="step.index">
                {{ step.index + 1 }} · {{ step.choice }}
              </option>
            </select>
          </label>
          <CopyLocator :value="locator" />
        </details>
        <p>{{ t('playtest.resume') }}</p>
        <PlaytestTrail v-if="card.history" :stories="stories" :history="card.history" can-jump @jump="jump" />
        <button v-if="card.layout" class="primary" @click="goToCard(true)">
          {{ t('playtest.layoutJump',{format:t('imageTrial.'+card.layout.format),scale:card.layout.scale}) }}
        </button>
        <button class="primary" @click="goToCard(false)"><LocateFixed :size="16" />{{ t('playtest.jump') }}</button>
      </template>
      <p v-else-if="!importing" role="alert">{{ t('playtest.invalid') }}</p>
      <RevisitCase v-if="importing && snapshot.owner && (!raw || card?.history)" :snapshot="snapshot"
        :stories="stories" :raw="raw" :layout="card?.layout" @jump="jump" />
    </dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { Copy, LocateFixed, MessageSquarePlus, X } from '@lucide/vue';
import type { StoryScene } from '@/utils/scriptProgress';
import RevisitCase from './RevisitCase.vue';
import { encodeLocator } from '@/services/playtestLocator';
import CopyLocator from './CopyLocator.vue';
import PlaytestTrail from './PlaytestTrail.vue';
import { jumpFromHistory, replayTrail, type ChoiceTrail, describePoint, encodeCard, issueKinds, readCard, type IssueKind, type PlaytestPoint, type PlaytestJump, type PlaytestLayout, type PlaytestSnapshot } from '@/services/playtestCard';

const props = defineProps<{ snapshot: PlaytestSnapshot; scale?:number; stories: StoryScene[]; point: PlaytestPoint; recording?: boolean; capture?: () => ChoiceTrail | undefined }>();
const emit = defineEmits<{ jump: [point: PlaytestJump, layout?:PlaytestLayout]; record: [active: boolean] }>();
const { t } = useI18n();
const dialog = ref<HTMLDialogElement>();
const importing = ref(false);
const raw = ref('');
const note = ref('');
const kind = ref<IssueKind>('typo');
const manual = ref(false);
const copied = ref(false);
const captured = ref<PlaytestPoint>();
const trail = ref<ChoiceTrail>();
const include = ref(false);
const layout = ref<PlaytestLayout>();
const attachLayout = ref(false);
const history = computed(() => include.value && captured.value && trail.value
  ? replayTrail(props.stories, trail.value, captured.value) : null);
const parsed = computed(() => importing.value && props.snapshot.owner && raw.value
  ? readCard(raw.value, props.snapshot.snapshot, props.stories) : null);
const card = computed(() => parsed.value === 'mismatch' ? null : parsed.value);
const view = computed(() => importing.value ? card.value : captured.value && describePoint(props.stories, captured.value));
const encoded = computed(() => captured.value && view.value && !importing.value && (!include.value || history.value)
  ? encodeCard(props.snapshot.snapshot, captured.value, kind.value, note.value, view.value.quote,
    include.value ? trail.value : undefined,attachLayout.value ? layout.value : undefined) : '');
const turn = ref(-1);
watch(card, () => { turn.value = -1; });
const turns = computed(() => card.value?.history?.flatMap((step, index) =>
  step.via === undefined ? [] : [{ index, choice: step.choice || '#' + (step.via + 1) }]) ?? []);
const locator = computed(() => card.value ? encodeLocator(props.stories, card.value, turn.value) : '');
watch(encoded, () => { copied.value = manual.value = false; });

const title = computed(() => t(props.recording ? 'choiceTrail.active' : 'playtest.title'));
function begin() {
  emit('record', true);
  dialog.value?.close();
}

function discard() {
  include.value = false;
  trail.value = undefined;
  emit('record', false);
}

function open() {
  captured.value = props.point;
  layout.value = props.scale ? {format:window.innerWidth >= window.innerHeight ? 'wide':'portrait',scale:props.scale} : undefined;
  trail.value = props.capture?.();
  dialog.value?.showModal();
}
function clear() {
  raw.value = note.value = '';
  importing.value = false;
  captured.value = undefined;
  attachLayout.value = false;
  layout.value = undefined;
  trail.value = undefined;
  include.value = false;
  kind.value = 'typo';
}
function goToCard(withLayout:boolean) {
  const entry=card.value;
  if (!entry) return;
  jump(entry.history ? jumpFromHistory(entry.history,entry.history.length-1) : entry.point, withLayout ? entry.layout : undefined);
}
function jump(point: PlaytestJump, preview?:PlaytestLayout) {
  if (!importing.value || !props.snapshot.owner || !describePoint(props.stories, point)) return;
  dialog.value?.close();
  if (preview) emit('jump',point,preview);
  else emit('jump', point);
}
function selectAll(event: FocusEvent) {
  (event.target as HTMLTextAreaElement).select();
}
async function copy() {
  const text = encoded.value;
  if (!text) return;
  try {
    await navigator.clipboard.writeText(text);
    if (encoded.value === text) copied.value = true;
  } catch {
    if (encoded.value === text) manual.value = true;
  }
}
</script>

<style scoped>
.playtest {
  --rule: color-mix(in srgb, var(--text-color) 18%, transparent);
  --muted: color-mix(in srgb, var(--text-color) 77%, var(--bg-color));
  --paper: color-mix(in srgb, var(--bg-color) 93%, var(--accent-color));
  position: absolute; top: calc(16px + var(--sat, 0px)); right: 16px; z-index: 110; pointer-events: auto;
}
button { display: inline-flex; align-items: center; justify-content: center; gap: 7px; padding: 9px 12px;
  color: inherit; background: transparent; border: none; cursor: pointer; font: inherit; }
.record { margin-top: 8px; padding: 8px 0; color: var(--muted); }
div.record { display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; }
.record button, .replace { color: var(--accent-secondary); text-decoration: underline; text-underline-offset: 4px; }
.pin.recording::after {
  content: ''; width: 9px; height: 9px; border-radius: 50%;
  position: absolute; top: 1px; right: 1px; background: var(--accent-secondary); outline: 2px solid var(--paper);
}
.layout { display:flex; margin:5px 0; padding-inline:0; color:var(--muted); text-align:start; }
.layout[aria-pressed=true] { color:var(--accent-secondary); box-shadow:inset 0 -1px currentColor; }
.attach { display: flex; align-items: center; gap: 10px; padding: 8px 0; cursor: pointer; }
.attach input { accent-color: var(--accent-color); }
button:disabled { opacity: .45; cursor: default; }
dialog:has(.case[open]) .paste { display: none; }
button:hover { color: var(--text-color); }
button:focus-visible, summary:focus-visible, textarea:focus-visible { outline: 2px solid var(--accent-color); outline-offset: 2px; }
.pin { background: var(--dialogue-bg); color: var(--text-color); border: 1px solid var(--rule);
  border-radius: 50%; width: 44px; height: 44px; padding: 0; }
dialog { margin: auto; box-sizing: border-box; width: min(460px, 94vw); max-height: 88dvh; padding: clamp(18px, 4vw, 26px);
  text-align: left; color: var(--text-color); border: 1px solid var(--rule); border-radius: var(--spark-radius); overflow-wrap: anywhere;
  background: var(--paper); box-shadow: var(--spark-shadow-lg); font: 14px/1.6 var(--font-main); }
dialog[open] { animation: enter .22s ease-out; }
dialog::backdrop { background: color-mix(in srgb, var(--bg-color) 72%, transparent); backdrop-filter: blur(5px); }
header, nav, .kinds { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; margin-bottom: 16px; }
header { justify-content: space-between; margin-bottom: 8px; }
h2 { margin: 0; font-size: 21px; font-weight: 600; letter-spacing: .04em; }
nav { gap: 18px; border-bottom: 1px solid var(--rule); }
nav button { padding-inline: 0; color: var(--muted); }
nav button[aria-pressed=true] { box-shadow: inset 0 -2px var(--accent-secondary); color: var(--text-color); }
article { margin-block: 20px; }
small { display: flex; justify-content: space-between; align-items: center; color: var(--accent-secondary); font-size: 13px; }
code { font: 11px var(--spark-mono); color: var(--muted); letter-spacing: .05em; }
.path { color: var(--muted); font-size: 13px; }
blockquote { margin: 10px 0 0; padding-inline-start: 14px; border-inline-start: 2px solid var(--accent-color);
  font: 20px/1.6 var(--font-main); white-space: pre-wrap; }
.kinds button { border: 1px solid var(--rule); border-radius: var(--spark-radius-sm); padding: 7px 9px; font-size: 13px; }
.kinds button[aria-pressed=true] { background: var(--accent-glow); border-color: var(--accent-color); }
textarea { box-sizing: border-box; width: 100%; resize: vertical; border-radius: var(--spark-radius-sm); padding: 10px; border: 1px solid var(--rule);
  color: inherit; background: var(--bg-color); font: inherit; font-size: 16px; display: block; margin-top: 6px; user-select: text; }
p, summary { color: var(--muted); font-size: 13px; }
summary { cursor: pointer; }
.note { font-size: 16px; white-space: pre-wrap; color: var(--text-color); }
.primary { background: transparent; border: 1px solid var(--rule); color: var(--text-color); width: 100%; margin-top: 16px; font-weight: 600;
  border-radius: var(--spark-radius-sm); transition: background .16s; }
.primary:hover { background: var(--accent-glow); border-color: var(--accent-color); }
@keyframes enter { from { opacity: 0; transform: translateY(12px); } }
@media (prefers-reduced-motion: reduce) { dialog[open] { animation: none; } .primary { transition: none; } }
</style>
