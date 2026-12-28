<template>
  <aside class="review" v-if="checked">
    <small v-if="!valid" role="alert">{{ t('storyReview.mismatch') }}</small>
    <template v-else>
      <header>
        <strong>{{ t('storyReview.title') }}</strong>
        <button :aria-label="t('storyReview.previous')" :disabled="index === 0" @click="index--"><ChevronLeft :size="16" /></button>
        <small>{{ index + 1 }} / {{ review.notes.length }}</small>
        <button :aria-label="t('storyReview.next')" :disabled="index + 1 === review.notes.length" @click="index++"><ChevronRight :size="16" /></button>
      </header>
      <article :key="index">
        <button class="play" :disabled="busy || stale" @click="emit('jump', note)">
          <Play :size="15" />{{ t('storyReview.jump', { scene: note.scene }) }}
        </button>
        <small v-if="stale" role="status">{{ t('storyReview.stale') }}</small>
        <p>{{ note.reason }}</p>
        <small v-if="!note.references.length">{{ t('storyReview.proposed') }}</small>
        <details v-else open>
          <summary>{{ t('storyReview.references') }} · {{ note.references.length }}</summary>
          <div v-for="(ref, i) in note.references" :key="i" class="source">
            <small :title="ref.digest">{{ t('storyReview.' + ref.kind) }}{{ ref.character_id ? ' #' + ref.character_id : '' }}
              · {{ t('storyReview.location', { line: ref.line, column: ref.column }) }}</small>
            <blockquote v-if="ref.quote">{{ ref.quote }}</blockquote>
          </div>
        </details>
        <label>{{ note.question || t('storyReview.question') }}
          <textarea rows="2" maxlength="512" v-model="reply.text" :placeholder="t('storyReview.placeholder')" />
        </label>
        <footer>
          <button v-for="key in verdicts" :key="key" :aria-pressed="reply.verdict === key"
            @click="reply.verdict = reply.verdict === key ? '' : key">{{ t('storyReview.' + key) }}</button>
          <button :disabled="!answers.length" @click="download"><Download :size="14" />
            {{ t('storyReview.download', { n: answers.length }) }}</button>
        </footer>
        <small>{{ t('storyReview.privacy') }}</small>
      </article>
    </template>
  </aside>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue';
import { useI18n } from 'vue-i18n';
import { ChevronLeft, ChevronRight, Download, Play } from '@lucide/vue';
import { gameBaseline, gameDigest } from '@/services/gameReport';
import type { ReviewDraft } from '@/services/gameTrial';
import type { ReviewNote, StoryReview } from '@/services/storyReview';
import { downloadBlob } from '@/utils/downloadBlob';

const props = defineProps<{ draft: ReviewDraft; review: StoryReview; stale: boolean; busy: boolean }>();
const emit = defineEmits<{ jump: [ReviewNote] }>();
const { t } = useI18n();
const index = defineModel<number>('index', { default: 0 });
const valid = ref(false);
const checked = ref(false);
const verdicts = ['keep', 'revise'] as const;
const replies = ref(props.review.notes.map(() => ({ verdict: '', text: '' })));
const note = computed(() => props.review.notes[index.value]);
const reply = computed(() => replies.value[index.value]);
const answers = computed(() => replies.value.flatMap((answer, i) => {
  const text = answer.text.trim();
  const { scene, route, line } = props.review.notes[i];
  return answer.verdict || text ? [{ index: i, scene, route, line, verdict: answer.verdict || 'comment', text }] : [];
}));
let baseline = '';
onMounted(async () => {
  try {
    const { source, routes, intent } = props.draft;
    baseline = await gameBaseline(source, routes, intent);
    valid.value = await gameDigest([baseline, props.review.notes]) === props.review.id;
  } catch {
    valid.value = false;
  } finally {
    checked.value = true;
  }
});

function download() {
  // 答复永远关联原交接单，避免把在本地试改的正文或未公开的引文一起带出。
  const payload = { format: 'sparkarc.feedback.v1', baseline, review_id: props.review.id, answers: answers.value };
  downloadBlob(new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' }),
    props.draft.unit ? `unit-${props.draft.unit}.feedback.json` : 'SparkArc.feedback.json');
}
</script>

<style scoped>
.review { border-block: 1px solid var(--spark-revision-rule); margin-block: 12px; padding-block: 12px; }
header, footer, button { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; }
@media (min-width: 741px) {
  header { position: sticky; top: -18px; z-index: 1; padding-block: 6px; background: var(--spark-revision-paper); }
}
strong { margin-inline-end: auto; }
button, textarea { font: inherit; color: inherit; border: 1px solid var(--spark-revision-rule);
  background: transparent; padding: 5px 9px; border-radius: var(--spark-radius-sm); }
button { cursor: pointer; font-size: 14px; }
button:disabled { opacity: .45; cursor: default; }
button:enabled:hover, button[aria-pressed=true] { background: var(--action-paper); color: var(--action-ink); border-color: var(--action-edge); }
.play { margin-block: 8px; color: var(--action-ink); border: 0; padding-inline: 0; font-size: 16px; }
summary { cursor: pointer; }
small, summary { font-size: 13px; color: var(--spark-revision-mark); }
blockquote { margin: 2px 0 8px; border-inline-start: 2px solid var(--spark-revision-mark); padding: 4px 12px;
  background: linear-gradient(105deg, var(--spark-revision-wash), transparent); white-space: pre-wrap; }
p { margin: 4px 0 10px; }
label { display: block; margin-block-start: 12px; }
textarea { width: 100%; resize: vertical; box-sizing: border-box; margin-block: 5px; }
footer { margin-block-end: 6px; }
@media (prefers-reduced-motion: no-preference) {
  article { animation: turn .2s ease-out; }
  @keyframes turn { from { opacity: .35; transform: translateX(4px); } }
}
</style>
