<template>
  <n-modal show :mask-closable="false" @update:show="emit('cancel')">
    <n-card class="rename" role="dialog" aria-modal="true" :title="t('sceneRename.title')">
      <p>{{ plan.index + 1 }}. {{ plan.original }}</p>
      <n-input v-model:value="draft" :placeholder="t('sceneRename.name')" autofocus />
      <p>{{ t('sceneRename.references', { count: plan.jumps.length }) }}</p>
      <SceneReferences v-if="project" :project="project" :scene="plan.original" />
      <p v-if="plan.ambiguous">{{ t('sceneRename.ambiguous') }}</p>
      <ol>
        <li v-for="(jump, i) in plan.jumps" :key="i">
          <small>{{ jump.trail.join(' › ') }}</small>
          <div>{{ jump.node.txt }}</div>
          <n-radio-group v-if="plan.ambiguous" v-model:value="move[i]" :name="'jump-' + i">
            <n-radio :value="false">{{ t('sceneRename.keep') }}</n-radio>
            <n-radio :value="true">{{ t('sceneRename.move') }}</n-radio>
          </n-radio-group>
        </li>
      </ol>
      <n-text v-if="problem && name !== plan.original" type="error">{{ t(`sceneRename.${problem}`) }}</n-text>
      <template #footer>
        <n-space justify="end">
          <n-button @click="emit('cancel')">{{ t('sceneRename.cancel') }}</n-button>
          <n-button type="primary" :disabled="!!problem || incomplete" @click="emit('apply', name, move)">
            {{ t('sceneRename.apply') }}
          </n-button>
        </n-space>
      </template>
    </n-card>
  </n-modal>
</template>

<script setup lang="ts">
import SceneReferences from './SceneReferences.vue';
import { computed, ref } from 'vue';
import { NModal, NCard, NInput, NRadio, NRadioGroup, NButton, NSpace, NText } from 'naive-ui';
import { useI18n } from 'vue-i18n';
import { renameProblem, type RenamePlan } from '@/services/sceneRename';
import type { ArcScene } from '@/services/arcParser';

const props = defineProps<{ plan: RenamePlan; scenes: ArcScene[]; project?: string }>();
const emit = defineEmits<{ cancel: []; apply: [name: string, move: boolean[]] }>();
const { t } = useI18n();
const draft = ref(props.plan.original);
const name = computed(() => draft.value.trim());
const move = ref<boolean[]>([]);
const incomplete = computed(() => props.plan.ambiguous &&
  props.plan.jumps.some((_, index) => typeof move.value[index] !== 'boolean'));
const problem = computed(() => renameProblem(props.scenes, props.plan, name.value));
</script>

<style scoped>
.rename { width: min(94vw, 560px); max-height: 88dvh; overflow: auto; overflow-wrap: anywhere; }
li { margin-bottom: 12px; }
small { opacity: .8; }
</style>
