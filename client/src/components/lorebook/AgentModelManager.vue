<template>
  <div class="settings-section agent-model-manager">
    <div class="section-title">
      <h3>Agent 模型配置</h3>
      <ui-button text @click="loadData" :disabled="loading" size="small">
        <template #icon>
          <ui-icon :component="loading ? undefined : RefreshCw" />
        </template>
        {{ loading ? '加载中...' : '刷新' }}
      </ui-button>
    </div>
    <p class="section-desc">为每个 AI Agent 配置模型。可以绑定到现有用途，或为该 Agent 单独指定模型。</p>

    <ui-spin :show="loading">
      <div v-if="error" style="margin-bottom: 16px;">
        <SparkAlert type="error">
          {{ error }}
        </SparkAlert>
      </div>

      <div class="agents-list">
        <ui-grid :x-gap="24" :y-gap="20" cols="1 m:2 l:2" responsive="screen">
          <ui-gi v-for="agent in agentRegistry" :key="agent.key">
            <div class="agent-item">
              <div class="agent-info">
                <div class="agent-title">
                  <AgentAvatar :agent-id="agent.key" :size="28" />
                  <span class="agent-name">{{ agent.name }}</span>
                </div>
                <p class="agent-description">{{ agent.display }}</p>
              </div>

              <div class="agent-card-body">
                <ui-tabs
                  type="segment"
                  :animated="false"
                  :value="getBindingMode(agent.key)"
                  @update:value="(val) => setBindingMode(agent.key, val)"
                  size="small"
                  class="spark-segment-tabs"
                >
                  <!-- 绑定到用途 -->
                  <ui-tab-pane name="usage" tab="绑定用途">
                    <div class="tab-content">
                      <ui-form-item label="选择用途" label-placement="top">
                        <ui-select
                          :value="getBoundUsage(agent.key)"
                          @update:value="(val) => updateAgentUsageBinding(agent.key, val)"
                          :options="usageOptions"
                          :disabled="updating === agent.key"
                          placeholder="选择要绑定的用途..."
                        />
                      </ui-form-item>
                      
                      <div v-if="getBoundUsage(agent.key)" class="binding-info">
                        <ui-icon :component="Link" size="16" />
                        <span>当前指向: {{ getUsageModelName(getBoundUsage(agent.key)) }}</span>
                      </div>
                    </div>
                  </ui-tab-pane>

                  <!-- 直接指定模型 -->
                  <ui-tab-pane name="direct" tab="指定模型">
                    <div class="tab-content">
                      <div class="inline-fields">
                        <ui-form-item label="选择平台" label-placement="top">
                          <ui-select
                            :value="getDirectPlatformId(agent.key)"
                            @update:value="(val) => handleDirectPlatformChange(agent.key, val)"
                            :options="platformOptions"
                            :disabled="updating === agent.key"
                            placeholder="选择平台..."
                            filterable
                          />
                        </ui-form-item>
                        <ui-form-item label="选择模型" label-placement="top">
                          <ui-select
                            :value="getDirectModelId(agent.key)"
                            @update:value="(val) => updateDirectModel(agent.key, val)"
                            :options="getDirectModelOptions(agent.key)"
                            :disabled="!getDirectPlatformId(agent.key) || updating === agent.key"
                            placeholder="选择模型..."
                            filterable
                          />
                        </ui-form-item>
                      </div>
                      
                      <div class="hint-box">
                        直接为此 Agent 绑定专属模型，不再跟随用途。
                      </div>
                    </div>
                  </ui-tab-pane>
                </ui-tabs>
              </div>

              <!-- 已移除卡片内的“保存中”弹窗，避免因 DOM 增减导致卡片高度抖动 -->
            </div>
          </ui-gi>
        </ui-grid>
      </div>
    </ui-spin>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, watch } from 'vue';
import { UiButton, UiIcon, UiSpin, UiTabs, UiTabPane, UiFormItem, UiSelect, UiTag, UiGrid, UiGi } from '@/components/controls';
import SparkAlert from '@/components/share/SparkAlert.vue';
import { Link, RefreshCw } from '@lucide/vue';
import { fetchAgentUsageBindings, getDefaultAgentUsageKey, saveAgentBinding } from '../../services/agentUsage';
import { useAgentRegistry } from '@/composables/useAgentRegistry';
import AgentAvatar from '@/components/share/AgentAvatar.vue';
import { useUsageDisplay } from '@/composables/useUsageDisplay';
import { useAiStore } from '../stores/aiStore';

const loading = ref(false);
const error = ref(null);
const updating = ref(null);
const aiStore = useAiStore();
const { formatUsageOptionLabel } = useUsageDisplay();

const { registry: agentRegistry, load: loadAgentRegistry } = useAgentRegistry(); 
const agentBindings = ref({}); 
const directSelections = ref({}); // Track platform/model selections for direct mode

// Load all necessary data
const loadData = async () => {
  loading.value = true;
  error.value = null;
  try {
    // 1. Fetch available models and usages via store
    await aiStore.loadData();

    // 2. Fetch Agent Registry (Metadata)
    await loadAgentRegistry();

    // 3. Fetch User's Agent Bindings
    try {
      agentBindings.value = await fetchAgentUsageBindings();
      checkAndFixBindings();
    } catch (e) {
      console.warn("Failed to fetch bindings, using defaults", e);
      agentBindings.value = {};
    }

  } catch (err: unknown) {
    error.value = err instanceof Error ? err.message : String(err || '未知错误');
    console.error(err);
  } finally {
    loading.value = false;
  }
};

const checkAndFixBindings = async () => {
  // 当发现 agent 没有绑定用途（usage）且没有指定 direct 模型时
  // 我们应该将其默认设置为主用途 'main' 并自动保存
  if (!aiStore.usageSelections || aiStore.usageSelections.length === 0) return;

  const existingUsageKeys = new Set(aiStore.usageSelections.map(s => s.usage_key));
  const newBindings = { ...agentBindings.value };
  let changed = false;

  // Ensure every agent in the registry has a binding; if missing, set to 'main'
  for (const agent of agentRegistry.value || []) {
    const aKey = agent.key;
    const boundUsage = agentBindings.value?.[aKey];

    const isMissing = boundUsage === undefined || boundUsage === null || boundUsage === '';
    if (isMissing) {
      continue;
    }

    // If binding is a string
    if (typeof boundUsage === 'string') {
      // If it equals the agentKey (old fallback to self) we should keep it as direct pending selection
      // 如果不是有效用途且不是 Agent 自身的直接绑定，则回退到该 Agent 的默认用途
      if (boundUsage !== aKey && !existingUsageKeys.has(boundUsage)) {
        newBindings[aKey] = getDefaultAgentUsageKey(aKey);
        changed = true;
      }
      continue;
    }

    // If binding is an object, validate its shape
    if (typeof boundUsage === 'object' && boundUsage !== null) {
      const binding = boundUsage.binding;
      const direct = boundUsage.direct;

      const hasDirectModel = direct && direct.platform_id && direct.model_id;
      const bindingIsValidUsage = binding && existingUsageKeys.has(binding);
      // If binding === agent key and no direct model selected, treat it as valid (pending model selection)
      const bindingIsOwnAgent = binding === aKey;

      if (!hasDirectModel && !bindingIsValidUsage && !bindingIsOwnAgent) {
        // 无有效的直接模型或用途绑定时，回退到该 Agent 的默认用途
        newBindings[aKey] = getDefaultAgentUsageKey(aKey);
        changed = true;
      }
      continue;
    }
  }

  if (changed) {
    try {
      // 逐个保存修复的绑定
      for (const aKey in newBindings) {
        if (newBindings[aKey] !== agentBindings.value[aKey]) {
          await saveAgentBinding(aKey, newBindings[aKey]);
        }
      }
      agentBindings.value = newBindings;
    } catch (e) {
      console.warn('Failed to auto-fix missing agent bindings', e);
    }
  }
};

// Computed options
const usageOptions = computed(() => 
  aiStore.usageSelections.map(slot => ({
    label: formatUsageOptionLabel(slot),
    value: slot.usage_key
  }))
);

const platformOptions = computed(() => aiStore.languageModelPlatformOptions);

const getModelDisplayName = (platformId, modelId) => {
  const m = aiStore.allModels.find(m => m.platform_id === platformId && m.model_id === modelId);
  if (m) return `${m.platform_name} - ${m.display_name || m.model_name}`;
  return '已删除平台';
};

// --- Logic for Binding Modes ---

// Determine current mode: 'usage' if a binding exists and is not same as key, 'direct' otherwise
const getBindingMode = (agentKey) => {
  const boundUsage = agentBindings.value[agentKey];
  
  // Handle object structure (new format)
  if (typeof boundUsage === 'object' && boundUsage !== null) {
    // If binding points to self, it's direct
    if (boundUsage.binding === agentKey) return 'direct';
    return 'usage';
  }

  // Handle string structure (old format)
  // If bound usage exists and is DIFFERENT from the agent's own default key, it's 'usage' mode (aliasing)
  // If bound usage is same as agentKey, or undefined, we treat it as 'direct' mode (using its own slot)
  if (boundUsage && boundUsage !== agentKey) {
    return 'usage';
  }
  return boundUsage ? 'direct' : 'usage';
};

const setBindingMode = async (agentKey, mode) => {
  if (mode === 'direct') {
    // Reset binding to an object pointing to itself (direct mode), without model info yet
    // The direct info will be populated when user selects a model.
    await updateAgentUsageBinding(agentKey, { binding: agentKey });
  } else {
    // 切换到用途模式时，缺少记录则使用该 Agent 的默认用途
    const current = agentBindings.value[agentKey];
    const defaultUsage = getDefaultAgentUsageKey(agentKey);
    let target = defaultUsage;
    if (typeof current === 'object' && current !== null) {
        target = current.binding || defaultUsage;
    } else if (current && current !== agentKey) {
        target = current;
    }
    
    if (target === agentKey) target = defaultUsage;
    
    await updateAgentUsageBinding(agentKey, target);
  }
};

// --- Logic for Usage Mode ---

const getBoundUsage = (agentKey) => {
  const defaultUsage = getDefaultAgentUsageKey(agentKey);
  const val = agentBindings.value[agentKey];
  if (typeof val === 'object' && val !== null) {
    return val.binding || defaultUsage;
  }
  return val || defaultUsage;
};

const getUsageModelName = (usageKey) => {
  return aiStore.getUsageModelName(usageKey);
};

const updateAgentUsageBinding = async (agentKey, usageKey) => {
  updating.value = agentKey;
  try {
    await saveAgentBinding(agentKey, usageKey);
    agentBindings.value[agentKey] = usageKey;
  } catch (err: unknown) {
    const errorMessage = err instanceof Error ? err.message : String(err || '未知错误');
    alert(`Failed to save binding: ${errorMessage}`);
  } finally {
    updating.value = null;
  }
};

// --- Logic for Direct Mode ---

const getDirectPlatformId = (agentKey) => {
  if (directSelections.value[agentKey]?.platformId) {
    return directSelections.value[agentKey].platformId;
  }
  
  // Check agentBindings for direct info
  const binding = agentBindings.value[agentKey];
  if (typeof binding === 'object' && binding?.direct?.platform_id) {
      return binding.direct.platform_id;
  }

  const slot = aiStore.usageSelections.find(s => s.usage_key === agentKey);
  return slot?.platform_id || null;
};

const getDirectModelId = (agentKey) => {
  if (directSelections.value[agentKey]?.modelId) {
    return directSelections.value[agentKey].modelId;
  }

  let savedModelId: string | null = null;

  // Check agentBindings for direct info
  const binding = agentBindings.value[agentKey];
  if (typeof binding === 'object' && binding?.direct?.model_id) {
      savedModelId = binding.direct.model_id;
  } else {
      const slot = aiStore.usageSelections.find(s => s.usage_key === agentKey);
      savedModelId = slot?.model_id || null;
  }

  // Validate if the saved model belongs to the current platform
  // This prevents showing an ID when switching platforms
  const currentPlatformId = getDirectPlatformId(agentKey);
  if (currentPlatformId && savedModelId) {
      const isValid = aiStore
        .getLanguageModelsForPlatform(currentPlatformId)
        .some(model => model.value === savedModelId);
      if (!isValid) return null;
  }

  return savedModelId;
};

const getDirectModelOptions = (agentKey) => {
  return aiStore.getLanguageModelsForPlatform(getDirectPlatformId(agentKey));
};

const handleDirectPlatformChange = async (agentKey, platformId) => {
  if (!directSelections.value[agentKey]) {
    directSelections.value[agentKey] = {};
  }
  directSelections.value[agentKey].platformId = platformId;
  
  // 自动选择第一个模型并保存
  const models = aiStore.getLanguageModelsForPlatform(platformId);
  if (models && models.length > 0) {
    const firstModelId = models[0].value;
    directSelections.value[agentKey].modelId = firstModelId;
    await updateDirectModel(agentKey, firstModelId);
  } else {
    directSelections.value[agentKey].modelId = null;
  }
};

const updateDirectModel = async (agentKey, modelId) => {
  if (!modelId) return;
  
  const platformId = getDirectPlatformId(agentKey);
  if (!platformId) return;
  
  updating.value = agentKey;
  
  try {
    // 1. Construct the new binding object with direct info
    const newBindingVal = {
        binding: agentKey,
        direct: {
            platform_id: platformId,
            model_id: modelId
        }
    };

    // 2. Save to Database
    await saveAgentBinding(agentKey, newBindingVal);
    agentBindings.value[agentKey] = newBindingVal;


    // 3. Update local state
    if (!directSelections.value[agentKey]) {
      directSelections.value[agentKey] = {};
    }
    directSelections.value[agentKey].modelId = modelId;
    
    // 4. Refresh to sync (Silent)
    await aiStore.loadData(true, true);

  } catch (err: unknown) {
    const errorMessage = err instanceof Error ? err.message : String(err || '未知错误');
    error.value = `更新模型失败: ${errorMessage}`;
  } finally {
    updating.value = null;
  }
};

onMounted(() => {
  loadData();
});

// Watch for usage selections changes to re-check bindings
watch(() => aiStore.usageSelections, () => {
  checkAndFixBindings();
}, { deep: true });
</script>

<style scoped>
.settings-section {
  background: var(--spark-panel-bg);
  border: 1px solid var(--spark-border);
  border-radius: var(--spark-radius);
  padding: var(--spark-panel-padding);
  margin-bottom: 20px;
}

.section-title {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 8px;
}

.section-title h3 {
  margin: 0;
  font-size: var(--spark-fs-h3);
  color: var(--spark-primary);
  user-select: none;
}

.section-desc {
  color: var(--spark-text-muted);
  margin-bottom: 20px;
  font-size: var(--spark-fs-base);
  line-height: 1.6;
}

.agents-list {
  display: block;
  width: 100%;
}

.agent-item {
  background: var(--spark-bg);
  border: 1px solid var(--spark-border);
  border-radius: var(--spark-radius);
  padding: 18px 18px 16px;
  transition: border-color 0.2s ease, box-shadow 0.2s ease;
  min-height: 320px;
  display: flex;
  flex-direction: column;
}

.agent-item:hover {
  border-color: var(--spark-border-hover);
  box-shadow: var(--spark-shadow-sm);
}

.agent-info {
  margin-bottom: 12px;
  flex-grow: 1;
}

.agent-title {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 8px;
}

.agent-name {
  font-weight: 600;
  font-size: var(--spark-fs-lg);
  color: var(--spark-text);
}

.agent-description {
  margin: 0;
  font-size: var(--spark-fs-sm);
  color: var(--spark-text-muted);
  line-height: 1.5;
}

.agent-card-body {
  margin-top: 8px;
}

.tab-content {
  margin-top: 12px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.inline-fields {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
}

.binding-info {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 12px;
  background: var(--spark-primary-container);
  border-radius: var(--spark-radius);
  font-size: var(--spark-fs-sm);
  color: var(--spark-primary);
  width: 100%;
}

.hint-box {
  width: 100%;
  padding: 8px 12px;
  font-size: var(--spark-fs-xs);
  line-height: 1.6;
  color: var(--spark-text-muted);
  background: var(--spark-panel-bg);
  border-radius: var(--spark-radius-sm);
  border: 1px dashed var(--spark-border);
}

/* 已移除每卡片的“保存中”弹窗相关样式（避免布局抖动）。如果需要可改为全局状态栏或浮层显示。 */

/* Responsive */
:global(html.viewport-mobile .agent-model-manager) {
  padding: 16px;
}

:global(html.viewport-mobile .agent-model-manager .agent-item) {
  padding: 16px;
}

:global(html.viewport-mobile .agent-model-manager .agent-name) {
  font-size: var(--spark-fs-base);
}
</style>
