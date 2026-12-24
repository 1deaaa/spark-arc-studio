<template>
  <section class="line-edit">
    <label>
      {{ t('routeReplay.rewrite') }}
      <textarea v-model="line" rows="3" :readonly="busy || !!item" />
    </label>
    <small v-if="!item">{{ t('routeReplay.editHint') }}</small>
    <template v-else>
      <small>{{ item.proposal.path }} · {{ t('reviewDesk.pending') }}</small>
      <p v-if="item.impact">{{ t('reviewDesk.preserved', item.impact) }}</p>
    </template>
    <p v-if="error" role="alert">{{ t(error) }}</p>
    <ui-space>
      <ui-button v-if="!item && suggestion" :disabled="busy" @click="line = suggestion">{{ t('fogHarbor.exercise') }}</ui-button>
      <ui-button v-if="!item" type="primary" :loading="busy" :disabled="!valid" @click="submit">
        {{ t('routeReplay.submit') }}
      </ui-button>
      <ui-button v-else type="primary" :loading="busy" @click="apply">{{ t('routeReplay.apply') }}</ui-button>
      <ui-button :disabled="busy" @click="emit('close')">
        {{ t(item ? 'routeReplay.later' : 'excerpt.cancel') }}
      </ui-button>
    </ui-space>
  </section>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { UiButton, UiSpace } from '@/components/controls';
import { useI18n } from 'vue-i18n';
import { proposeReplayEdit, decide, type ChangeItem } from '@/services/changes';
import { addressOf } from '@/services/routeKnowledge';
import type { ReplayLine, ReplayStep } from '@/services/arcReplay';
import { newRequestId } from '@/utils/requestId';

const props = defineProps<{
  project: string; path: string; revision: string; suggestion?: string; current: ReplayLine; steps: ReplayStep[];
}>();
const emit = defineEmits<{ close: []; committed: [item: ChangeItem] }>();
const { t } = useI18n();
const item = ref<ChangeItem>();
const line = ref(props.current.node.txt);
const busy = ref(false);
const error = ref('');
const valid = computed(() => !!line.value.trim() && line.value.trim() !== props.current.node.txt &&
  !/[\r\n]/.test(line.value) && Array.from(line.value).length <= 4096);
let requestId = '';
watch(line, () => {
  requestId = '';
  error.value = '';
});

async function request(action: () => Promise<ChangeItem>) {
  if (busy.value) return;
  busy.value = true;
  error.value = '';
  try {
    const result = await action();
    if (result.status === 'committed') emit('committed', result);
    else if (result.status === 'pending') item.value = result;
    else error.value = 'reviewDesk.failed';
  } catch (cause) {
    const code = cause instanceof Error ? cause.message : '';
    error.value = code === '409' ? 'reviewDesk.stale' :
      code === '400' || code === '422' ? 'routeReplay.invalidEdit' : 'reviewDesk.failed';
  } finally {
    busy.value = false;
  }
}

function submit() {
  if (!valid.value || item.value) return;
  requestId ||= newRequestId();
  void request(() => proposeReplayEdit(props.project, {
    request_id: requestId, path: props.path, base: props.revision, steps: props.steps,
    address: addressOf(props.current.cursor), search: props.current.node.txt, replacement: line.value.trim(),
  }));
}

function apply() {
  const pending = item.value;
  if (pending) void request(() => decide(props.project, pending, 'apply', [0]));
}
</script>

<style scoped>
.line-edit { display: grid; gap: 10px; padding: 12px 0; }
label { display: grid; gap: 6px; }
textarea { font: inherit; line-height: 1.65; padding: 10px; border: 1px solid var(--spark-border); border-radius: 6px; color: inherit; background: transparent; resize: vertical; min-width: 0; }
textarea:read-only { background: #23946618; }
p { margin: 0; }
[role=alert] { color: var(--spark-danger, #cc4d45); }
</style>
