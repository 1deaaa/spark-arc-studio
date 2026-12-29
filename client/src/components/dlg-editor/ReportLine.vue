<template>
  <div class="excerpt">
    <blockquote>{{ lines[line - 1]?.trim() }}</blockquote>
    <details @toggle="open = ($event.target as HTMLDetailsElement).open">
      <summary>{{ t('gameHost.context') }}</summary>
      <template v-if="open">
        <div v-for="(text, i) in lines.slice(start, line + 3)" :key="i"
          class="verse" :class="{ here: start + i + 1 === line }">
          <small>{{ start + i + 1 }}</small><span>{{ text }}</span>
        </div>
        <slot />
      </template>
    </details>
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue';
import { useI18n } from 'vue-i18n';

const props = defineProps<{ lines: string[]; line: number }>();
const { t } = useI18n();
const open = ref(false);
const start = computed(() => Math.max(0, props.line - 4));
</script>

<style scoped>
.excerpt { overflow-wrap: anywhere; min-width: 0; }
blockquote, .here { background: linear-gradient(95deg,var(--spark-revision-wash),transparent); }
blockquote { margin: .15rem 0 0; padding: .25rem .55rem; }
summary { color:var(--spark-revision-mark); font-size:.9em; cursor:pointer; padding:.3rem 0; }
.verse { display:flex; gap:.6rem; padding:.15rem .35rem; white-space:pre-wrap; }
small { flex:none; opacity:.72; font-variant-numeric:tabular-nums; }
.here { font-weight:600; }
</style>
