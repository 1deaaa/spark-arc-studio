<script setup lang="ts">
import { computed, ref } from 'vue';
import { useI18n } from 'vue-i18n';
import { renderEditions } from '@/examples/fog-harbor/adaptation';
import { inspectTrace, traceRoute } from '@/examples/fog-harbor/workshop';
import routes from '@/examples/fog-harbor/routes.json';

const props = defineProps<{ draft: string }>();
const { t } = useI18n();
const view = ref<'script' | 'novel' | 'game'>('script');
const editions = computed(() => renderEditions(props.draft));
const link = computed(() => {
  const copy = editions.value;
  if (!copy) return null;
  const novel = view.value === 'novel';
  return {
    name: novel ? 'fog.md' : 'fog.arc',
    href: 'data:text/plain;charset=utf-8,' + encodeURIComponent(novel ? copy.novel : copy.script),
  };
});
const cues = computed(() => routes.map(route => {
  const steps = traceRoute(route.choices);
  return { id: route.id, ending: route.ending,
    actions: steps ? inspectTrace(steps, '').flatMap(row => row.actions) : null };
}));
</script>

<template>
  <div class="editions">
    <fieldset>
      <legend>{{ t('fogHarbor.editions') }}</legend>
      <label v-for="key in (['script', 'novel', 'game'] as const)" :key="key">
        <input v-model="view" type="radio" name="edition" :value="key" />
        {{ t(`fogHarbor.${key}View`) }}
      </label>
    </fieldset>
    <p>{{ t(`fogHarbor.${view}Task`) }}</p>
    <p v-if="!editions" role="alert">{{ t('fogHarbor.lineOnly') }}</p>
    <template v-else>
      <p v-if="view === 'novel'" class="prose">{{ editions.before }}<mark>{{ editions.line }}</mark>{{ editions.after }}</p>
      <template v-if="view === 'game'">
        <ul>
          <li v-for="cue in cues" :key="cue.id">
            {{ cue.id }} · {{ cue.ending }} · {{ cue.actions ? cue.actions.join(' → ') || t('fogHarbor.noCue') : t('fogHarbor.error') }}
          </li>
        </ul>
        <details>
          <summary>{{ t('fogHarbor.buildGame') }}</summary>
          <p>{{ t('fogHarbor.gameHelp') }}</p>
          <pre>python -I . game build --file fog.arc --output story.json --json
python -I . game check --package story.json --manifest presenter/Portable/actions.json --json</pre>
        </details>
      </template>
      <a v-if="link" :download="link.name" :href="link.href">
        {{ t('fogHarbor.download') }} · {{ link.name }}
      </a>
    </template>
    <h2>{{ t('fogHarbor.checkRoutes') }}</h2>
  </div>
</template>

<style scoped>
.editions { margin: 16px 0; line-height: 1.65; overflow-wrap: anywhere; }
h2 { font-size: 1.1em; margin: 1.4em 0 0; }
fieldset { border: 1px solid #b8dbdf77; border-radius: 10px; min-width: 0; }
label, a, summary { cursor: pointer; }
label { display: inline-flex; padding: 8px 12px 8px 0; gap: 4px; }
input { accent-color: #f9dc9b; }
.prose, pre { white-space: pre-wrap; background: #ffffff0c; padding: 14px; border-radius: 8px; }
mark { background: #f9dc9b; color: #11283e; }
a { display: inline-block; padding: 8px 0; color: #97e1d5; }
</style>
