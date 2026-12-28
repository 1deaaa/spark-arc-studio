<template>
  <section class="casting">
    <p v-if="loading">{{ t('components.agentFlowBlueprint.loading') }}</p>
    <div v-else-if="error || !nodes.length" role="alert">
      <p>{{ error || t('paper.agentsEmpty') }}</p>
      <ui-button @click="init(true)">{{ t('views.common.reload') }}</ui-button>
    </div>
    <div v-else class="desk">
      <nav ref="agentNav" :aria-label="t('activityBar.engine')">
        <button v-for="entry in nodes" :key="entry.id" :aria-pressed="node?.id === entry.id"
          @click="selectedNode = entry.id">
          <AgentAvatar :agent-id="entry.id" :size="34" />
          <span>{{ entry.name }}<small>{{ getCurrentModelDisplayName(entry.id) || t('workbench.inherit') }}</small></span>
        </button>
      </nav>
      <article v-if="node" :key="node.id">
        <header>
          <AgentAvatar :agent-id="node.id" :size="50" active />
          <h2>{{ node.name }}</h2>
          <button @click="openPromptPreferenceModal(node)">
            <Pencil :size="15" />{{ t('components.agentModelCard.promptPreferences') }}
            <i v-if="promptCustomizedByAgent[node.id]">✓</i>
          </button>
        </header>
        <p>{{ node.display }}</p>
        <h3>{{ t('workbench.binding') }}</h3>
          <ui-tabs
            type="segment"
            :animated="false"
            size="small"
            :value="mode || getBindingMode(node.id)"
            @update:value="val => mode = String(val)"
            class="spark-segment-tabs"
          >
            <ui-tab-pane name="usage" :tab="t('components.agentFlowBlueprint.bindUsageTab')">
              <div class="tab-content">
                <ui-form-item :label="t('components.agentFlowBlueprint.selectUsage')" label-placement="top" size="small">
                  <ui-select
                    :value="getBindingMode(node.id) === 'usage' ? getBoundUsage(node.id) : null"
                    @update:value="(val) => updateAgentUsageBinding(node.id, val)"
                    :options="usageOptions"
                    :disabled="updating === node.id"
                    :placeholder="t('components.agentFlowBlueprint.selectUsagePlaceholder')"
                  />
                </ui-form-item>

              </div>
            </ui-tab-pane>

            <ui-tab-pane name="direct" :tab="t('components.agentFlowBlueprint.bindDirectTab')">
              <div class="tab-content">
                <div class="inline-fields">
                  <ui-form-item :label="t('components.agentFlowBlueprint.platform')" label-placement="top" size="small">
                    <ui-select
                      :value="getDirectPlatformId(node.id)"
                      @update:value="(val) => handleDirectPlatformChange(node.id, val)"
                      :options="platformOptions"
                      :disabled="updating === node.id"
                      :placeholder="t('components.agentFlowBlueprint.selectPlatformPlaceholder')"
                      filterable
                    />
                  </ui-form-item>
                  <ui-form-item :label="t('components.agentFlowBlueprint.model')" label-placement="top" size="small">
                    <ui-select
                      :value="getDirectModelId(node.id)"
                      @update:value="(val) => updateDirectModel(node.id, val)"
                      :options="getDirectModelOptions(node.id)"
                      :disabled="!getDirectPlatformId(node.id) || updating === node.id"
                      :placeholder="t('components.agentFlowBlueprint.selectModelPlaceholder')"
                      filterable
                    />
                  </ui-form-item>
                </div>

                <div class="hint-box">{{ t('components.agentFlowBlueprint.directHint') }}</div>
              </div>
            </ui-tab-pane>
          </ui-tabs>
        <details :open="showSignals" @toggle="showSignals = ($event.target as HTMLDetailsElement).open">
          <summary>{{ t('workbench.links') }} · {{ links.length }}</summary>
          <p>{{ t('workbench.signals') }}</p>
          <div v-if="shouldShowIndicators(node.id)" class="signals">
            <BatonIndicator :agent-id="node.id" />
            <HornIndicator :agent-id="node.id" />
            <BeaconIndicator :agent-id="node.id" />
          </div>
          <button v-for="edge in links" :key="edge.from.id + ':' + edge.to.id" class="link"
            @click="selectedNode = edge.from.id === node.id ? edge.to.id : edge.from.id">
            <AgentAvatar :agent-id="edge.from.id" :size="25" />{{ edge.from.name }}
            <ArrowRight :size="17" />
            <AgentAvatar :agent-id="edge.to.id" :size="25" />{{ edge.to.name }}
          </button>
          <small v-if="!links.length">{{ t('workbench.noLinks') }}</small>
        </details>
      </article>
    </div>
    <AgentPromptPreferenceModal
      v-model:show="promptModalVisible"
      :agent-id="promptModalAgentId"
      :agent-name="promptModalAgentName"
      @changed="handlePromptPreferenceChanged"
    />
  </section>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { UiButton, UiTabs, UiTabPane, UiFormItem, UiSelect } from '@/components/controls';
import { ArrowRight, Pencil } from '@lucide/vue';
import { fetchAgentUsageBindings, getDefaultAgentUsageKey, saveAgentBinding } from '@/services/agentUsage';
import { useAgentRegistry } from '@/composables/useAgentRegistry';
import AgentAvatar from '@/components/share/AgentAvatar.vue';
import { useAiStore } from '@/components/stores/aiStore';
import { useUsageDisplay } from '@/composables/useUsageDisplay';
import { useAgentRuntimeStore } from '../stores/agentRuntimeStore';
import BeaconIndicator from './BeaconIndicator.vue';
import BatonIndicator from './BatonIndicator.vue';
import HornIndicator from './HornIndicator.vue';
import AgentPromptPreferenceModal from '@/components/settings/AgentPromptPreferenceModal.vue';
import {
  fetchAgentPromptPreferences,
  type PromptPreferenceState,
} from '@/services/agentPromptPreferences';

type AgentNode = {
  id: string;
  name: string;
  display?: string;
  description?: string;
  group?: string;
};

type DirectBinding = {
  platform_id?: string | null;
  model_id?: string | null;
};

type AgentBinding = string | {
  binding?: string;
  direct?: DirectBinding;
};

const loading = ref(false);
const error = ref('');
const { t } = useI18n();

const { getAgentName: resolveAgentName, getAgentDescription: resolveAgentDesc, load: loadAgentRegistry, getRegistry } = useAgentRegistry();

const shouldShowIndicators = (agentId: string) => {
  const excluded = ['agent_style', 'agent_director'];
  return !excluded.includes(agentId);
};
const updating = ref<string | null>(null);

const aiStore = useAiStore();
const { formatUsageOptionLabel } = useUsageDisplay();

const nodes = ref<AgentNode[]>([]);
const selectedNode = ref('');
const showSignals = ref(false);
const node = computed(() => nodes.value.find(n => n.id === selectedNode.value) ?? nodes.value[0]);
const runtime = useAgentRuntimeStore();
// 信号组合只表示可发起与可接收的方向，不能当作执行记录。
const links = computed(() => nodes.value.flatMap(from =>
  runtime.signalStates[from.id]?.hasHorn
    ? nodes.value.filter(to => from !== to && runtime.signalStates[to.id]?.isBeaconOpen
        && (to === node.value || from === node.value)).map(to => ({ from, to }))
    : []
));
const promptModalVisible = ref(false);
const promptModalAgentId = ref<string | null>(null);
const promptModalAgentName = ref<string | null>(null);
const promptCustomizedByAgent = ref<Record<string, boolean>>({});

const agentBindings = ref<Record<string, AgentBinding>>({});
const directSelections = ref<Record<string, { platformId?: string | null; modelId?: string | null }>>({});
function openPromptPreferenceModal(node: AgentNode) {
  promptModalAgentId.value = node.id;
  promptModalAgentName.value = node.name;
  promptModalVisible.value = true;
}

function handlePromptPreferenceChanged(state: PromptPreferenceState) {
  promptCustomizedByAgent.value = {
    ...promptCustomizedByAgent.value,
    [state.agent_id]: state.customized,
  };
}

async function loadPromptPreferenceBadges(agentIds: string[]) {
  const entries = await Promise.allSettled(
    agentIds.map(async (agentId) => {
      const state = await fetchAgentPromptPreferences(agentId);
      return [agentId, state.customized] as const;
    }),
  );
  const next = { ...promptCustomizedByAgent.value };
  for (const entry of entries) {
    if (entry.status === 'fulfilled') {
      const [agentId, customized] = entry.value;
      next[agentId] = customized;
    }
  }
  promptCustomizedByAgent.value = next;
}

const usageOptions = computed(() =>
  aiStore.usageSelections.map(slot => ({
    label: formatUsageOptionLabel(slot),
    value: slot.usage_key,
  }))
);

const platformOptions = computed(() => aiStore.languageModelPlatformOptions);

const getBindingMode = (agentKey: string) => {
  const bound = agentBindings.value[agentKey];
  if (typeof bound === 'object' && bound !== null) {
    if (bound.binding === agentKey) return 'direct';
    return 'usage';
  }
  if (!bound) return 'usage';
  return bound === agentKey ? 'direct' : 'usage';
};

const updateAgentUsageBinding = async (agentKey: string, usageKey: AgentBinding) => {
  updating.value = agentKey;
  try {
    await saveAgentBinding(agentKey, usageKey);
    agentBindings.value[agentKey] = usageKey;
    delete directSelections.value[agentKey];
  } catch (err: unknown) {
    const errorMessage = err instanceof Error ? err.message : String(err || t('views.common.unknownError'));
    error.value = `${t('components.agentFlowBlueprint.saveFailed')}: ${errorMessage}`;
  } finally {
    updating.value = null;
  }
};

// 切换页签只预览选项，明确选择模型或用途后才写入。
const mode = ref('');
const agentNav = ref<HTMLElement>();
watch(selectedNode, () => {
  mode.value = '';
  agentNav.value?.querySelector('[aria-pressed=true]')?.scrollIntoView({ block:'nearest', inline:'nearest' });
}, { flush:'post' });

const getBoundUsage = (agentKey: string) => {
  const defaultUsage = getDefaultAgentUsageKey(agentKey);
  const val = agentBindings.value[agentKey];
  if (typeof val === 'object' && val !== null) return val.binding || defaultUsage;
  return val || defaultUsage;
};

function getCurrentModelId(agentKey: string): string | null {


  const binding = agentBindings.value[agentKey];
  if (typeof binding === 'object' && binding !== null && binding.binding === agentKey) {
    return binding.direct?.model_id || null;
  }

  const usageKey = typeof binding === 'object' && binding !== null
    ? binding.binding || getDefaultAgentUsageKey(agentKey)
    : binding || getDefaultAgentUsageKey(agentKey);
  return aiStore.usageSelections.find(slot => slot.usage_key === usageKey)?.model_id || null;
}

function getCurrentModelDisplayName(agentKey: string): string | null {
  const modelId = getCurrentModelId(agentKey);
  if (!modelId) return null;
  return aiStore.allModels.find(model => model.model_id === modelId)?.display_name || modelId;
}

const getDirectPlatformId = (agentKey: string) => {
  if (directSelections.value[agentKey]?.platformId) return directSelections.value[agentKey].platformId;

  const binding = agentBindings.value[agentKey];
  if (typeof binding === 'object' && binding?.direct?.platform_id) return binding.direct.platform_id;

  const slot = aiStore.usageSelections.find(s => s.usage_key === agentKey);
  return slot?.platform_id || null;
};

const getDirectModelId = (agentKey: string) => {
  if (directSelections.value[agentKey]) return directSelections.value[agentKey].modelId ?? null;

  let savedModelId: string | null = null;
  const binding = agentBindings.value[agentKey];
  if (typeof binding === 'object' && binding?.direct?.model_id) {
    savedModelId = binding.direct.model_id;
  } else {
    const slot = aiStore.usageSelections.find(s => s.usage_key === agentKey);
    savedModelId = slot?.model_id || null;
  }

  const currentPlatformId = getDirectPlatformId(agentKey);
  if (currentPlatformId && savedModelId) {
    const isValid = aiStore
      .getLanguageModelsForPlatform(currentPlatformId)
      .some(model => model.value === savedModelId);
    if (!isValid) return null;
  }

  return savedModelId;
};

const getDirectModelOptions = (agentKey: string) =>
  aiStore.getLanguageModelsForPlatform(getDirectPlatformId(agentKey));

function handleDirectPlatformChange(agentKey: string, platformId: string) {
  directSelections.value[agentKey] = { platformId, modelId: null };
}

const updateDirectModel = async (agentKey: string, modelId: string) => {
  if (!modelId) return;
  const platformId = getDirectPlatformId(agentKey);
  if (!platformId) return;

  updating.value = agentKey;
  try {
    const newBindingVal = { binding: agentKey, direct: { platform_id: platformId, model_id: modelId } };
    await saveAgentBinding(agentKey, newBindingVal);
    agentBindings.value[agentKey] = newBindingVal;

    if (!directSelections.value[agentKey]) directSelections.value[agentKey] = {};
    directSelections.value[agentKey].modelId = modelId;

    await aiStore.loadData(true, true);
  } catch (err: unknown) {
    const errorMessage = err instanceof Error ? err.message : String(err || t('views.common.unknownError'));
    error.value = `${t('components.agentFlowBlueprint.updateModelFailed')}: ${errorMessage}`;
  } finally {
    updating.value = null;
  }
};

const checkAndFixBindings = async (agentRegistry: ReadonlyArray<{ key: string }>) => {
  if (!aiStore.usageSelections || aiStore.usageSelections.length === 0) return;

  const existingUsageKeys = new Set(aiStore.usageSelections.map(s => s.usage_key));
  const newBindings: Record<string, AgentBinding> = { ...agentBindings.value };
  let changed = false;

  for (const agent of agentRegistry || []) {
    const aKey = agent.key;
    const boundUsage = agentBindings.value?.[aKey];

    const isMissing = boundUsage === undefined || boundUsage === null || boundUsage === '';
    if (isMissing) {
      continue;
    }

    if (typeof boundUsage === 'string') {
      if (boundUsage !== aKey && !existingUsageKeys.has(boundUsage)) {
        newBindings[aKey] = getDefaultAgentUsageKey(aKey);
        changed = true;
      }
      continue;
    }

    if (typeof boundUsage === 'object' && boundUsage !== null) {
      const binding = boundUsage.binding;
      const direct = boundUsage.direct;

      const hasDirectModel = direct && direct.platform_id && direct.model_id;
      const bindingIsValidUsage = binding && existingUsageKeys.has(binding);
      const bindingIsOwnAgent = binding === aKey;

      if (!hasDirectModel && !bindingIsValidUsage && !bindingIsOwnAgent) {
        newBindings[aKey] = getDefaultAgentUsageKey(aKey);
        changed = true;
      }
    }
  }

  if (changed) {
    try {
      for (const aKey in newBindings) {
        if (newBindings[aKey] !== agentBindings.value[aKey]) {
          await saveAgentBinding(aKey, newBindings[aKey]);
        }
      }
      agentBindings.value = newBindings;
    } catch {
      // ignore
    }
  }
};

async function init(refreshRegistry = false) {
  loading.value = true;
  error.value = '';

  try {
    await aiStore.loadData();
    await runtime.fetchRuntimeState();

    await loadAgentRegistry(refreshRegistry);
    const registry = getRegistry().filter((agent) => (agent.visibleInModelBinding ?? agent.visibleInChat) !== false);

    agentBindings.value = await fetchAgentUsageBindings();

    await checkAndFixBindings(registry);

    nodes.value = registry.map(a => ({
      id: a.key, name: resolveAgentName(a.key) || a.name,
      display: resolveAgentDesc(a.key) || a.display || a.description,
    }));
    loadPromptPreferenceBadges(nodes.value.map(item => item.id));
  } catch (e: unknown) {
    const errorMessage = e instanceof Error ? e.message : '';
    error.value = errorMessage
      ? t('components.agentFlowBlueprint.loadFailedWithReason', { reason: errorMessage })
      : t('components.agentFlowBlueprint.loadFailed');
  } finally {
    loading.value = false;
  }
}

onMounted(() => init());
watch(
  () => aiStore.usageSelections,
  async () => {
    // usageSlots 更新后自动修复绑定
    try {
      const registry = nodes.value.map(n => ({ key: n.id }));
      await checkAndFixBindings(registry);
    } catch {
      // ignore
    }
  },
  { deep: true }
);

</script>
<style scoped>
.casting { height:100%; overflow:auto; container-type:inline-size; padding:clamp(14px,3vw,44px); }
.desk { max-width:1080px; margin:auto; display:grid; grid-template-columns:minmax(210px,29%) minmax(0,1fr); gap:clamp(24px,4vw,72px); }
button { background:transparent; border:0; font:inherit; display:flex; align-items:center; text-align:left; gap:10px; cursor:pointer; color:inherit; padding:8px; }
nav { display:grid; align-content:start; gap:3px; }
nav button { padding:13px 18px; border-radius:4px 20px 18px 4px; font-size:17px; }
nav span, article { min-width:0; }
nav small { display:block; overflow:hidden; white-space:nowrap; text-overflow:ellipsis; font-size:12px; color:var(--spark-text-muted); }
button:hover, nav [aria-pressed=true] { color:var(--spark-primary); background:linear-gradient(105deg,var(--spark-primary-container),transparent); }
nav [aria-pressed=true] { box-shadow:inset 2px 0 var(--spark-primary); }
header,.signals { display:flex; gap:14px; align-items:center; flex-wrap:wrap; }
header { background:radial-gradient(ellipse at top left,var(--spark-primary-container),transparent 72%); padding:20px 10px; }
h2 { font-size:25px; letter-spacing:.06em; }
header button { margin-inline-start:auto; color:var(--spark-primary); }
p,.hint-box { color:var(--spark-text-muted); font-size:14px; line-height:1.8; margin:14px 0 24px; }
h3, summary { padding:14px 0; border-top:1px solid var(--spark-border); font-size:17px; }
summary { cursor:pointer; }
.tab-content { padding-block:18px; }
.inline-fields { display:grid; grid-template-columns:repeat(auto-fit,minmax(min(100%,220px),1fr)); gap:14px; }
.inline-fields > * { min-width:0; }
.link { width:100%; flex-wrap:wrap; }
.signals { margin-block:12px; }
@media(prefers-reduced-motion:no-preference){article { animation:leaf .24s ease-out; } @keyframes leaf{from{opacity:.35;transform:translateY(5px)}}}
@container (max-width:720px) {
  .desk { display:block; }
  nav { display:flex; overflow:auto; scrollbar-width:thin; padding-bottom:8px; }
  nav button { flex:none; padding:10px; border-radius:6px; font-size:15px; }
  nav small { display:none; }
  nav { scroll-snap-type:x proximity; }
  nav button { scroll-snap-align:start; }
  header { gap:6px; padding:12px 0; }
  h2 { font-size:20px; }
  header button { font-size:13px; }
}
</style>
