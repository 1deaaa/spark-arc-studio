<template>
  <details class="host">
    <summary>{{ t('gameHost.title') }} · {{ engines.join(' · ') }}</summary>
    <small>{{ t('gameHost.scope') }}</small>
    <section v-for="group in groups" :key="group.engine">
      <strong v-if="groups.length > 1">{{ group.engine }}</strong>
      <ol>
        <li v-for="(item, index) in group.events" :key="index">
          <b>{{ t('gameHost.' + item.kind, { n: item.count }) }}</b>
          <small>{{ t('gameExport.arcLine', { n: item.line }) }}</small>
          <blockquote>{{ lines[item.line - 1]?.trim() }}</blockquote>
        </li>
      </ol>
    </section>
  </details>
</template>

<script setup lang="ts">
import { computed } from 'vue';
import { useI18n } from 'vue-i18n';
import type { GameReport } from '@/services/gameReport';

const props = defineProps<{ host: NonNullable<GameReport['host']>; arc: string }>();
const { t } = useI18n();
const lines = computed(() => props.arc.split(/\r\n?|\n/));
const engines = computed(() => Object.keys(props.host));
const groups = computed(() => {
  const { Unity, Godot } = props.host;
  const entries = Object.entries(props.host).map(([engine, events]) => ({ engine, events }));
  if (Unity && Godot && Unity.length === Godot.length && Unity.every(({ kind, line, count }, i) =>
    Godot[i].kind === kind && Godot[i].line === line && Godot[i].count === count)) {
    return entries.slice(0, 1);
  }
  return entries;
});
</script>

<style scoped>
.host { min-width: 0; overflow-wrap: anywhere; line-height: 1.65; }
summary { cursor: pointer; color: var(--spark-revision-mark); }
small { opacity: .82; }
ol { margin: .55rem 0 .3rem .45rem; padding-left: 1.25rem; border-inline-start: 1px solid var(--spark-revision-rule); }
li { padding: .15rem 0 .6rem .35rem; }
li::marker { color: var(--spark-revision-mark); }
b { margin-inline-end: .65rem; }
blockquote { margin: .15rem 0 0; padding: .25rem .55rem; background: linear-gradient(95deg,var(--spark-revision-wash),transparent); }
</style>
