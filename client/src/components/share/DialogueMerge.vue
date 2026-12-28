<template>
  <section class="dialogue-review">
    <header>
      <strong>{{ t('storyConflict.dialogueMerge') }}</strong>
      <span role="status">{{ t('storyConflict.mergeCount', { total: rows.length, left: remaining }) }}</span>
    </header>
    <div class="lines">
      <article v-for="row in rows" :key="row.index">
        <small>{{ [row.scene, ...row.choices, row.speaker].join(' › ') }} · {{ row.index + 1 }}</small>
        <p class="before">{{ row.base }}</p>
        <div v-if="row.conflict" class="choices">
          <button v-for="side in sides" :key="side" type="button" :disabled="busy"
            :aria-pressed="decisions[row.index] === side" @click="decisions[row.index] = side">
            <small>{{ t('storyConflict.' + side) }} <Check v-if="decisions[row.index] === side" :size="14" /></small>
            {{ row[side] }}
          </button>
        </div>
        <p v-else>
          <small>{{ t(row.current === row.draft ? 'storyConflict.agree'
            : row.current === row.base ? 'storyConflict.draft' : 'storyConflict.current') }}</small>
          {{ row.current === row.base ? row.draft : row.current }}
        </p>
      </article>
    </div>
    <footer>
      <UiButton :disabled="busy" @click="emit('back')">{{ t('storyConflict.back') }}</UiButton>
      <UiButton type="primary" :disabled="busy || remaining > 0" @click="emit('apply', { ...decisions })">
        {{ t('storyConflict.saveMerge') }}
      </UiButton>
    </footer>
  </section>
</template>

<script setup lang="ts">
import { computed, reactive } from 'vue';
import { useI18n } from 'vue-i18n';
import { Check } from '@lucide/vue';
import { UiButton } from '@/components/controls';
import type { DialogueMergeRow, DialogueDecisions } from '@/services/storyService';

const props = defineProps<{ rows: DialogueMergeRow[]; busy: boolean }>();
const emit = defineEmits<{ back: []; apply: [choices: DialogueDecisions] }>();
const { t } = useI18n();
const sides = ['current', 'draft'] as const;
const decisions = reactive<DialogueDecisions>({});
const remaining = computed(() => props.rows.filter(row => row.conflict && !decisions[row.index]).length);
</script>

<style scoped>
header, footer { display:flex; flex-wrap:wrap; gap:.65rem; justify-content:space-between; align-items:center; }
.lines { overflow:auto; max-height:52dvh; margin-block:1rem; }
article { padding:.85rem .25rem; border-top:1px solid color-mix(in srgb,currentColor 14%,transparent); overflow-wrap:anywhere; }
small { color:var(--accent-color); display:flex; align-items:center; gap:.35rem; }
p { margin-block:.4rem; }
.before { opacity:.7; text-decoration:line-through; }
.choices { display:grid; grid-template-columns:repeat(auto-fit,minmax(min(100%,16rem),1fr)); gap:.65rem; }
button { text-align:start; font:inherit; cursor:pointer; padding:.75rem; border-radius:.7rem;
  background:transparent; color:inherit; border:1px solid color-mix(in srgb,currentColor 17%,transparent); }
button:hover, button[aria-pressed=true] { border-color:var(--accent-color);
  background:linear-gradient(110deg,color-mix(in srgb,var(--accent-color) 13%,transparent),transparent); }
</style>
