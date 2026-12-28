<template>
  <section class="review">
    <div v-if="anchor" class="actions">
      <button :aria-pressed="partial" :disabled="busy" @click="partial = true">{{ t('excerpt.byLine') }}</button>
      <button :aria-pressed="!partial" :disabled="busy || suggestedLine != null || !!item.locked_lines?.length || !!item.locked_frames?.length" @click="partial = false">{{ t('excerpt.whole') }}</button>
      <button v-if="partial" :disabled="busy" @click="emit('cancel')">{{ t('excerpt.cancel') }}</button>
    </div>
    <p v-if="status" role="alert">{{ t(status) }}</p>
    <ExcerptLineReview v-if="anchor" v-show="partial" :item="item" :anchor="anchor" :suggested-line="suggestedLine" :payload="payload" :busy="busy" @apply="emit('apply', $event)" />
    <template v-if="!partial">
      <div class="compare">
        <article>
          <strong>{{ t('excerpt.source') }}</strong>
          <small>{{ item.hit.display_path }} · {{ item.hit.line }}</small>
          <p>{{ item.hit.matched }}</p>
        </article>
        <article>
          <strong>{{ t(anchor ? 'excerpt.selected' : 'excerpt.previous') }}</strong>
          <small>{{ anchor?.path ?? item.previous?.hit.display_path }}</small>
          <p>{{ anchor?.matched ?? item.previous?.hit.matched }}</p>
        </article>
        <article>
          <strong>{{ t('excerpt.current') }}</strong>
          <small>{{ item.speaker || t('excerpt.narrator') }} · v{{ item.version }}</small>
          <p>{{ item.text }}</p>
        </article>
      </div>
      <div v-if="anchor" class="actions">
        <button @click="result = item.text">{{ t('excerpt.keep') }}</button>
        <button @click="result = anchor.matched">{{ t('excerpt.use') }}</button>
      </div>
      <label>{{ t('excerpt.result') }}
        <textarea v-model="result" :readonly="!anchor || busy" rows="4" />
      </label>
      <p>{{ t('excerpt.protected') }}</p>
      <div class="actions">
        <button :disabled="busy" @click="emit('cancel')">{{ t('excerpt.cancel') }}</button>
        <button class="submit" :disabled="busy || same" @click="apply">
          {{ t(same ? 'excerpt.same' : anchor ? 'excerpt.apply' : 'excerpt.restore') }}
        </button>
      </div>
    </template>
  </section>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue';
import { useI18n } from 'vue-i18n';
import type { PresentationPayload } from '@/services/presentationService';
import ExcerptLineReview from './ExcerptLineReview.vue';
import type { Anchor, Review, SavedExcerpt } from '@/services/excerptDrafts';

const props = defineProps<{ item: SavedExcerpt; payload?: PresentationPayload; anchor?: Anchor; suggestedLine?: number; busy: boolean; status: string }>();
const emit = defineEmits<{ cancel: []; apply: [request: Review] }>();
const { t } = useI18n();
const result = ref(props.anchor ? props.item.text : props.item.previous?.text ?? '');
const partial = ref(!!props.anchor && !!props.item.text.trim());
const same = computed(() => {
  const { anchor, item } = props;
  return anchor && anchor.path === item.hit.display_path && anchor.revision === item.hit.revision &&
    anchor.offset === item.hit.offset && anchor.matched === item.hit.matched && result.value === item.text;
});

function apply() {
  if (!props.anchor) return emit('apply', { action: 'undo' });
  const detach = Object.keys(props.item.line_sources ?? {}).length > 0;
  if (detach && !window.confirm(t('excerpt.detach'))) return;
  emit('apply', { action: 'review', anchor: props.anchor, text: result.value, ...(detach && { detach_lines: true }) });
}
</script>

<style scoped>
.review { padding: 0 20px 20px; }
.compare { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; }
article { background: var(--spark-revision-paper); border-top: 3px solid var(--spark-revision-rule); padding: 14px; overflow-wrap: anywhere; }
article:nth-child(2) { border-color: var(--spark-revision-mark); background: var(--spark-revision-wash); }
article p { white-space: pre-wrap; font: 17px/1.65 var(--spark-font); max-height: 30dvh; overflow: auto; margin-bottom: 0; }
small { display: block; color: var(--spark-text); margin-top: 6px; }
label { display: grid; gap: 6px; margin-top: 14px; }
textarea { font: inherit; color: inherit; background: var(--spark-revision-paper); min-width: 0; padding: 10px; border: 1px solid var(--spark-revision-rule); resize: vertical; }
.actions { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 12px; }
button { font: inherit; color: inherit; cursor: pointer; padding: 8px 14px; border-radius: 6px; border: 1px solid var(--spark-revision-rule); background: var(--spark-revision-paper); }
.review > .actions:first-child { gap: 20px; margin-top: 0; border-bottom: 1px solid var(--spark-revision-rule); }
.review > .actions:first-child button { padding: 12px 0; border: none; border-radius: 0; background: transparent; }
.review > .actions:first-child button:last-child:not([aria-pressed]) { margin-inline-start: auto; }
button[aria-pressed=true] { font-weight: 600; box-shadow: inset 0 -2px var(--spark-revision-mark); }
.submit { margin-left: auto; background: var(--action-paper); color: var(--action-ink); border: 1px solid var(--action-edge); }
button:disabled { opacity: .6; cursor: default; }
[role=alert] { color: var(--spark-revision-cut); }
@media (max-width: 680px) {
  .compare { grid-template-columns: minmax(0, 1fr); }
  article { padding: 10px; }
  article p { margin-top: 4px; }
}
</style>
