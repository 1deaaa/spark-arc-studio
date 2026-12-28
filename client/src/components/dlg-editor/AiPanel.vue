<template>
  <div id="ai-screenwriter" class="right-panel-section">
    <header v-if="$slots['header-extra']">
      <slot name="header-extra"/>
      <button :aria-label="t('views.scriptWriter.desktop.collapseAiToolbox')" @click="emit('close')">
        <PanelRightClose :size="17"/>
      </button>
    </header>
    <div v-if="!visible" class="quiet"><FileText :size="26" />{{ t('studio.choose') }}</div>
    <template v-else>
      <nav :aria-label="t('nodeEditor.presentation.toolboxTitle')">
        <button v-for="tab in tabs" :key="tab.id" :aria-pressed="tab.id === section"
          @click="section = tab.id"><component :is="tab.icon" :size="16" />{{ t('studio.' + tab.id) }}</button>
      </nav>
      <main :key="section">
        <div class="anchor">
          <small>{{ t(isNovelMode ? 'studio.chapter' : 'studio.scene') }}</small>
          <strong>{{ isNovelMode ? sceneStore.currentFilePath : sceneStore.currentScene?.scene }}</strong>
          <p v-if="currentDialogueNode && !isNovelMode">{{ currentDialogueNode.txt }}</p>
        </div>
        <section v-if="section === 'play' && sceneStore.currentScene">
          <SceneBeats :key="sceneStore.currentScene.__sid" :scene="sceneStore.currentScene" @change="sceneStore.updateCurrentScene"/>
          <details v-if="canEditActBinding && currentDialogueNode">
            <summary>{{ t('studio.actions') }} · {{ currentActCount }}</summary>
            <ActEditor :node="currentDialogueNode" @change="sceneStore.updateCurrentDialogue" />
          </details>
        </section>
        <section v-if="section === 'write'" class="toolbox-module">
          <div id="ai-mode-select" v-if="!hideModeSelector" class="tasks">
            <button v-for="item in modeOptions" :key="item.value" :disabled="generating"
              :aria-pressed="item.value === mode" @click="mode = item.value">{{ item.label }}</button>
          </div>
          <div v-if="mode === 'single-node'" class="mode-content">
            <ui-form-item :label="t('studio.length')">
              <ui-input-number id="ai-single-length" v-model:value="singleLength" :min="1" :max="1000"/>
            </ui-form-item>
            <ui-button id="ai-generate-single-btn" type="primary" :disabled="disableGenerate || !currentDialogueNode"
              :loading="generating" @click="handleSingleNode" block>{{ t('studio.single') }}</ui-button>
          </div>
          <div v-if="mode === 'multi-node' || mode === 'rewrite-scene'" class="mode-content">
            <p v-if="mode === 'rewrite-scene'" class="warn">{{ t(isNovelMode ? 'studio.overwriteBook' : 'studio.overwriteScene') }}</p>
            <p v-else-if="isNovelMode">{{ t('studio.append') }}</p>
            <label v-if="mode === 'multi-node'">{{ t('studio.direction') }}
              <ui-input id="ai-multi-prompt" v-model:value="multiPrompt" type="textarea" :autosize="{ minRows:3,maxRows:7 }"
                :placeholder="t('studio.prompt')"/>
            </label>
            <template v-else>
              <label>{{ t('studio.goal') }}
                <ui-input v-model:value="rewriteThought" type="textarea" :autosize="{ minRows:2,maxRows:6 }"/>
              </label>
              <label>{{ t('studio.direction') }}
                <ui-input v-model:value="rewriteGuidance" type="textarea" :autosize="{ minRows:2,maxRows:6 }"/>
              </label>
            </template>
            <ui-form-item v-if="!isNovelMode" :label="t('studio.cast')">
              <ui-select id="ai-multi-chars" v-model:value="selectedCharacterIds" multiple
                :placeholder="t('nodeEditor.selectCharacter')" :options="characterOptions" filterable/>
            </ui-form-item>
            <details v-if="mode === 'multi-node'">
              <summary>{{ t('studio.tuning') }}</summary>
              <ui-form-item v-if="!isNovelMode" :label="t('nodeEditor.sceneThought')">
                <ui-input v-model:value="currentThought" type="textarea" :autosize="{minRows:2,maxRows:6}"/>
              </ui-form-item>
              <ui-form-item :label="t('studio.segments')">
                <ui-input-number id="ai-multi-segments" v-model:value="multiSegments" :min="0" :max="10"/>
              </ui-form-item>
            </details>
            <ui-button v-if="mode === 'multi-node'" id="ai-generate-multi-btn" type="primary"
              :disabled="disableGenerate || !castReady" :loading="generating" @click="handleMultiNode" block>
              {{ t('studio.continue') }}
            </ui-button>
            <ui-button v-else type="warning" :disabled="disableGenerate || !castReady" :loading="generating"
              @click="handleRewriteScene" block>{{ t('studio.rewrite') }}</ui-button>
            <details v-if="lastThought">
              <summary>{{ t('nodeEditor.latestAiThought') }}</summary>
              <MarkdownRenderer :content="lastThought"/>
            </details>
          </div>
        <div v-show="mode === 'bridge'" class="mode-content">
          <ui-form-item :label="t('studio.from')">
            <ui-select
              v-model:value="bridgePrevScene"
              :placeholder="t('studio.from')"
              :options="sceneOptions"
              filterable
            />
          </ui-form-item>

          <ui-form-item :label="t('studio.to')">
            <ui-select
              v-model:value="bridgeNextScene"
              :placeholder="t('studio.to')"
              :options="sceneOptions"
              filterable
            />
          </ui-form-item>

          <ui-form-item :label="t('studio.pace')">
            <ui-select
              v-model:value="bridgePacing"
              :options="pacingOptions"
            />
          </ui-form-item>

          <ui-form-item :label="t('studio.optional')">
            <ui-input
              v-model:value="bridgeGuidance" 
              type="textarea"
              :autosize="{ minRows: 2, maxRows: 4 }"
              :placeholder="t('studio.hint')"
            />
          </ui-form-item>

          <ui-button
            type="primary" 
            :disabled="!canGenerateBridge" 
            :loading="generating"
            @click="handleBridge"
            block
            strong
          >
            <template #icon>
              <ui-icon :component="GitBranch" />
            </template>
            {{ t('studio.draftLink') }}
          </ui-button>

          <!-- 生成结果预览 -->
          <div v-if="bridgeResult.length > 0" class="bridge-result">
            <ui-divider title-placement="left">{{ t('studio.preview') }}</ui-divider>
            <div class="bridge-dialogues">
              <div v-for="(d, idx) in bridgeResult" :key="idx" class="bridge-dialogue-item">
                <ui-tag :type="d.chr === 0 ? 'default' : 'info'" size="small">
                  {{ chrName(d.chr) }}
                </ui-tag>
                <span class="dialogue-text">{{ d.txt }}</span>
              </div>
            </div>
            <ui-space justify="end" style="margin-top: 12px;">
              <ui-button @click="bridgeResult = []" secondary size="small">{{ t('studio.discard') }}</ui-button>
              <ui-button type="primary" @click="insertBridgeResult" size="small">{{ t('studio.insert', { scene: bridgeNextScene }) }}</ui-button>
            </ui-space>
          </div>
        </div>
        </section>

        <section v-if="section === 'review'" class="mode-content">
          <PlaytestLocator v-if="!isNovelMode" @located="emit('located')" />
          <p>{{ t('studio.reviewHint') }}</p>
          <label>{{ t('studio.focus') }}
            <ui-input v-model:value="criticGuidance" type="textarea" :autosize="{minRows:3,maxRows:7}" :placeholder="t('studio.focusHint')"/>
          </label>
          <ReadingCard :key="projectStore.currentProject" v-model="criticGuidance" />
          <ui-button type="primary" :disabled="!canRunCritic" :loading="generating" @click="handleCriticReview" block>
            {{ t('studio.reviewNow') }}
          </ui-button>
            <div v-if="criticResult" class="critic-result">
              <ui-space justify="space-between" align="center">
                <ui-space align="center">
                  <ui-tag v-if="criticResult.decision" :type="criticDecisionTagType" size="small">{{ criticResult.decision }}</ui-tag>
                  <span v-if="criticResult.overall_grade" class="critic-risk-score">{{ t('studio.rating') }} {{ criticResult.overall_grade }}</span>
                </ui-space>
                <ui-tag v-if="criticResult.status" size="small" :bordered="false">{{ criticResult.status }}</ui-tag>
              </ui-space>

              <div v-if="criticResult.overall_summary" class="critic-summary">
                {{ criticResult.overall_summary }}
              </div>

              <div v-if="criticResult.rewrite_brief" class="critic-brief">
                <strong>{{ t('studio.brief') }}</strong> {{ criticResult.rewrite_brief }}
              </div>

              <ui-divider v-if="criticDimensionItems.length" title-placement="left">{{ t('studio.criteria') }}</ui-divider>
              <div v-if="criticDimensionItems.length" class="critic-score-grid">
                <div v-for="item in criticDimensionItems" :key="item.key" class="critic-score-item">
                  <span class="critic-score-label">{{ item.label }}</span>
                  <ui-tag size="small" :bordered="false">{{ item.value }}</ui-tag>
                </div>
              </div>

              <ui-divider title-placement="left">{{ t('studio.notes') }}</ui-divider>
              <div v-if="criticHits.length === 0" class="critic-empty-hits">
                {{ t('studio.clear') }}
              </div>
              <div v-else class="critic-hit-list">
                <div v-for="(hit, idx) in criticHits" :key="`${hit.feature}-${idx}`" class="critic-hit-item">
                  <ui-space align="center" style="margin-bottom: 6px;">
                    <ui-tag size="small" :type="criticSeverityTagType(hit.severity)">{{ formatCriticFeature(hit.feature) }}</ui-tag>
                    <ui-tag v-if="hit.severity" size="small" :bordered="false">{{ formatCriticSeverity(hit.severity) }}</ui-tag>
                  </ui-space>

                  <div v-if="hit.reason" class="critic-hit-reason">{{ hit.reason }}</div>
                  <div v-if="hit.suggestion" class="critic-hit-suggestion">{{ t('studio.advice') }} {{ hit.suggestion }}</div>

                  <div v-if="Array.isArray(hit.evidence) && hit.evidence.length" class="critic-evidence-list">
                    <div v-for="(ev, evIdx) in hit.evidence" :key="evIdx" class="critic-evidence-item">
                      <div v-if="ev.quote" class="critic-evidence-quote">“{{ ev.quote }}”</div>
                      <div v-if="ev.reason" class="critic-evidence-reason">{{ ev.reason }}</div>
                    </div>
                  </div>
                </div>
              </div>
            </div>
        </section>
      </main>
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue';
import { readComposeStream, type ComposeBinding, type ComposeStreamPayload } from '@/services/composeStream';
import { newRequestId } from '@/utils/requestId';
import { useI18n } from 'vue-i18n';
import { UiFormItem, UiSelect, UiInputNumber, UiButton, UiInput, UiIcon, UiSpace, UiTag, UiDivider, useDialog } from '@/components/controls';
import ReadingCard from '@/components/share/ReadingCard.vue';
import ActEditor from './ActEditor.vue';
import { CircleCheck, FileText, Gamepad2, GitBranch, PanelRightClose, SquarePen } from '@lucide/vue';

const emit = defineEmits<{
  (e: 'close'): void;
  (e: 'located'): void;
}>();
import bus from '@/eventBus';
import MarkdownRenderer from '@/components/share/MarkdownRenderer.vue';
import { useSceneStore } from '@/components/stores/sceneStore';
import { useProjectStore } from '@/components/stores/projectStore';
import { useFileStore } from '@/components/stores/fileStore';
import { useCharacterStore } from '@/components/stores/characterStore';
import { fetchWithAuth, fetchCharacters } from '@/services/api';
import { createStreamingTask, isAbortLikeError } from '@/utils/streamingRuntime';
import type { CancelLoadingPayload } from '@/eventBus';
import type { StoryCharacterDetail } from '@/services/aiContracts';
import { formatSpeakerMarker, type ArcDialogueNode } from '@/services/arcParser';
import PlaytestLocator from './PlaytestLocator.vue';
import SceneBeats from "./SceneBeats.vue";
type PanelMode = 'single-node' | 'multi-node' | 'rewrite-scene' | 'bridge';

type PanelProps = {
  defaultMode?: string;
  allowedModes?: string[] | null;
  hideModeSelector?: boolean;
};

type ComposeRequestPayload = {
  requestId?: string;
  expectedRevision?: string;
  operation: string;
  mode: string;
  projectName: string;
  filePath?: string;
  sceneName?: string;
  nodeId?: number;
  selectedCharacterIds?: number[];
  guidance?: string;
  segmentCount?: number;
  lastNodeText?: string;
  context?: string;
  confirmContinue?: boolean;
  rewrite?: boolean;
  length?: number;
  prevScene?: Record<string, unknown> | null;
  nextScene?: Record<string, unknown> | null;
  pacing?: string;
  mood?: string;
};

type CriticHitItem = {
  feature?: string;
  severity?: string;
  evidence?: unknown;
  suggestion?: string;
  [key: string]: unknown;
};

type CriticEvidenceItem = {
  quote?: string;
  reason?: string;
};

type CriticHitViewItem = CriticHitItem & {
  evidence: CriticEvidenceItem[];
};

type CriticResultPayload = Record<string, unknown> & {
  decision?: string;
  hits?: CriticHitItem[];
  dimension_grades?: Record<string, string>;
};

type BridgeTriggerPayload = {
  prevScene?: string | null;
  nextScene?: string | null;
};

function getErrorMessage(error: unknown, fallback = '发生未知错误'): string {
  if (error instanceof Error && error.message) return error.message;
  if (typeof error === 'string' && error.trim()) return error;
  return fallback;
}

function isAbortError(error: unknown): boolean {
  if (error instanceof DOMException && error.name === 'AbortError') return true;
  if (error instanceof Error && error.name === 'AbortError') return true;
  return isAbortLikeError(error);
}

function normalizeCriticEvidenceItem(value: unknown): CriticEvidenceItem | null {
  if (!value || typeof value !== 'object') return null;
  const quote = 'quote' in value ? String((value as { quote?: unknown }).quote || '').trim() : '';
  const reason = 'reason' in value ? String((value as { reason?: unknown }).reason || '').trim() : '';
  if (!quote && !reason) return null;
  return { quote, reason };
}

type ConflictPayload = {
  error?: string;
  message?: string;
  missing?: string[];
};

type StreamComposeResult = {
  done?: ComposeStreamPayload | null;
  conflict?: ConflictPayload | null;
};

const sceneStore = useSceneStore();
const projectStore = useProjectStore();
const fileStore = useFileStore();
const characterStore = useCharacterStore();
const dialog = useDialog();
const { t, te } = useI18n();

const props = withDefaults(defineProps<PanelProps>(), {
  defaultMode: '',
  allowedModes: null,
  hideModeSelector: false,
});

const isNovelMode = computed(() => sceneStore.workspaceMode === 'novel' || sceneStore.fileFormat === 'novel');
const isScriptMode = computed(() => sceneStore.workspaceMode === 'script' && !isNovelMode.value);
const visible = computed(() => sceneStore.selectionType === 'dialogue'
  || sceneStore.selectionType === 'scene'
  || (isNovelMode.value && typeof sceneStore.scriptData === 'string' && !!sceneStore.currentFilePath)
  || (isScriptMode.value && !!sceneStore.currentScene)
  || mode.value === 'bridge');

const section = ref('write');
const tabs = computed(() => [
  { id:'write', icon:SquarePen }, { id:'review', icon:CircleCheck },
  ...(!isNovelMode.value && sceneStore.currentScene ? [{ id:'play', icon:Gamepad2 }] : []),
]);
watch(tabs, items => {
  if (!items.some(item => item.id === section.value)) section.value = 'write';
});

const modeOptions = computed(() => [
  ...(!isNovelMode.value && sceneStore.selectionType === 'dialogue'
    ? [{ label:t('studio.single'), value:'single-node' }] : []),
  { label:t('studio.continue'), value:'multi-node' },
  ...(!isNovelMode.value ? [{ label:t('studio.bridge'), value:'bridge' }] : []),
  { label:t('studio.rewrite'), value:'rewrite-scene' },
].filter(item => !props.allowedModes?.length || props.allowedModes.includes(item.value)));

const mode = ref<PanelMode | string>(props.defaultMode || modeOptions.value[0]?.value || 'single-node');
const singleLength = ref(50);
const generating = ref(false);
const disableGenerate = computed(() => {
  if (isNovelMode.value) return generating.value || !fileStore.selectedFile?.path;
  return generating.value || !sceneStore.currentScene;
});

watch(modeOptions, (opts) => {
  if (!opts.find(o => o.value === mode.value)) {
    mode.value = opts[0]?.value || 'single-node';
  }
});

// 多段续写
const multiPrompt = ref('');
const multiSegments = ref(0);
const characters = ref<StoryCharacterDetail[]>([]);
const selectedCharacterIds = ref<string[]>([]);
const castReady = computed(() => isNovelMode.value || (selectedCharacterIds.value.length > 0 && selectedCharacterIds.value.length <= 4));
let abortController: AbortController | null = null;
// 重写场景
const rewriteThought = ref('');
const rewriteGuidance = ref('');
const criticGuidance = ref('');
const criticResult = ref<CriticResultPayload | null>(null);


// Thought 编辑
const currentThought = computed({
  get: () => sceneStore.currentScene?.thought || '',
  set: (val) => {
    if (sceneStore.currentScene) {
      sceneStore.updateCurrentScene({ thought: val });
    }
  }
});

// Bridge 场景过渡
const bridgePrevScene = ref<string | null>(null);
const bridgeNextScene = ref<string | null>(null);
const bridgePacing = ref('Normal');
const bridgeGuidance = ref('');
const bridgeResult = ref<ArcDialogueNode[]>([]);
const lastThought = ref('');

const pacingOptions = computed(() => [
  { label:t('studio.slow'), value:'Slow' },
  { label:t('studio.normal'), value:'Normal' },
  { label:t('studio.fast'), value:'Fast' },
]);
watch([bridgePrevScene, bridgeNextScene], () => { bridgeResult.value = []; });

// 场景选项
const sceneOptions = computed(() => {
  const scenes = Array.isArray(sceneStore.scriptData) ? sceneStore.scriptData : [];
  return scenes.map((s, idx) => ({
    label: s.scene || `场景 ${idx + 1}`,
    value: s.scene
  }));
});

// 是否可以生成过渡
const canGenerateBridge = computed(() => {
  return !generating.value && 
         bridgePrevScene.value && 
         bridgeNextScene.value && 
         bridgePrevScene.value !== bridgeNextScene.value;
});

const canRunCritic = computed(() => {
  if (generating.value) return false;
  if (isNovelMode.value) {
    return !!fileStore.selectedFile?.path && typeof sceneStore.scriptData === 'string';
  }
  return !!sceneStore.currentScene;
});

const canEditActBinding = computed(() => sceneStore.selectionType === 'dialogue' && !isNovelMode.value && !!currentDialogueNode.value);

const currentActCount = computed(() => Object.keys(currentDialogueNode.value?.act ?? {}).length);

const currentDialogueNode = computed<ArcDialogueNode | null>(() => {
  if (sceneStore.selectionType !== 'dialogue') return null;
  const node = sceneStore.currentNode;
  if (!node || typeof node !== 'object' || !('id' in node)) return null;
  return node as ArcDialogueNode;
});

const criticHits = computed<CriticHitViewItem[]>(() => {
  if (!Array.isArray(criticResult.value?.hits)) return [];
  return criticResult.value.hits.map((hit) => {
    const evidenceList = Array.isArray(hit?.evidence)
      ? hit.evidence.map((item) => normalizeCriticEvidenceItem(item)).filter(Boolean) as CriticEvidenceItem[]
      : [];
    return {
      ...hit,
      evidence: evidenceList,
    };
  });
});

const criticDecisionTagType = computed(() => {
  const decision = String(criticResult.value?.decision || '').toUpperCase();
  if (decision === 'REJECT') return 'error';
  if (decision === 'REVISE') return 'warning';
  return 'success';
});

const criticDimensionItems = computed(() => {
  const grades = criticResult.value?.dimension_grades || {};
  return Object.entries(grades).filter(([, value]) => value).map(([key, value]) => ({
    key, label: formatCriticFeature(key), value,
  }));
});

// 将说话人标记映射为显示名
function chrName(id: number | string | null | undefined) {
  if (id === -1 || id === '旁白') return '旁白';
  if (typeof id === 'string' && Number.isNaN(Number(id))) return id;
  const name = characterStore.map?.[Number(id)];
  return name ?? `角色 ${id}`;
}

function formatCriticFeature(feature: unknown) {
  const key = String(feature || 'unknown_issue').trim();
  return te('studio.' + key) ? t('studio.' + key) : key;
}

function formatCriticSeverity(severity: unknown) {
  const key = String(severity).toLowerCase();
  return ['critical', 'major', 'minor'].includes(key) ? t('studio.' + key) : key;
}

function criticSeverityTagType(severity: unknown) {
  const normalized = String(severity || '').toLowerCase();
  if (normalized === 'critical') return 'error';
  if (normalized === 'major') return 'warning';
  return 'default';
}

// 角色选项
const characterOptions = computed(() => 
  characters.value.map(c => ({
    label: c.name || `角色 ${c.id}`,
    value: String(c.id)
  }))
);

async function loadCharacters() {
  if (!projectStore.currentProject) return;
  try {
    characters.value = await fetchCharacters(projectStore.currentProject, true);
  } catch (_e: unknown) {
    characters.value = [];
  }
}

onMounted(() => {
  loadCharacters();
  bus.on('trigger-bridge', onBridge);
  bus.on('cancel-loading', cancelLoading);
});
onBeforeUnmount(() => {
  bus.off('trigger-bridge', onBridge);
  bus.off('cancel-loading', cancelLoading);
});
watch(() => projectStore.currentProject, () => {
  criticGuidance.value = '';
  selectedCharacterIds.value = [];
  loadCharacters();
});
watch([() => sceneStore.currentFilePath, () => sceneStore.currentScene?.__sid], () => {
  criticResult.value = null;
  bridgeResult.value = [];
  lastThought.value = '';
  multiPrompt.value = rewriteThought.value = rewriteGuidance.value = '';
});
function onBridge(payload: unknown) {
  section.value = 'write';
  const data = payload && typeof payload === 'object' ? payload as BridgeTriggerPayload : null;
  const prevScene = data?.prevScene ?? null;
  const nextScene = data?.nextScene ?? null;
  mode.value = 'bridge';
  bridgePrevScene.value = prevScene;
  bridgeNextScene.value = nextScene;
}
function cancelLoading(payload: CancelLoadingPayload | undefined) {
  if (payload?.scope && payload.scope !== 'production') return;
  if (abortController) {
    abortController.abort();
    abortController = null;
    generating.value = false;
    bus.emit('toast', { type: 'info', message: '已取消生成' });
  }
}
async function handleSingleNode() {
  if (!sceneStore.currentNode || sceneStore.selectionType !== 'dialogue') return;
  generating.value = true;
  abortController = new AbortController();
  try {
    const context = sceneStore.currentNode.txt || '';
    await streamComposeRequest({
      operation: 'continue',
      mode: 'single-node',
      projectName: projectStore.currentProject,
      context,
      length: Number(singleLength.value) || 50,
      selectedCharacterIds: [Number(sceneStore.currentNode.chr) || 0],
    }, {
      loadingText: 'AI 正在继续写作...',
      onChunk: (data) => {
        bus.emit('ai-append-text', { chunk: data.text || '' });
      }
    });
  } catch (e: unknown) {
    if (isAbortError(e)) return;
    bus.emit('toast', { type: 'error', message: 'AI 单段续写失败' });
  } finally {
    generating.value = false;
    abortController = null;
  }
}

// 将节点树转换为 .arc 文本
function nodesToArc(nodes: ArcDialogueNode[]) {
  if (!nodes || !Array.isArray(nodes)) return '';
  let text = '';
  nodes.forEach(node => {
    // 忽略空节点或纯行为节点（不传给 AI）
    if (!node || !node.txt) return;

    // 节点级 thought（如有）也一并提供给 AI 作为上下文
    if (node.thought) {
      text += `<conception>${String(node.thought)}</conception>\n`;
    }
    
    text += `${formatSpeakerMarker(node.chr, node.speaker, characterStore.map)}\n${node.txt}\n\n`;
    
    if (node.opt) {
      text += `<choice>\n`;
      node.opt.forEach(opt => {
        text += `  <opt text="${opt.optn}">\n`;
        const optContent = nodesToArc(opt.dia || []);
        text += optContent.split('\n').map(l => `    ${l}`).join('\n');
        text += `\n  </opt>\n`;
      });
      text += `</choice>\n\n`;
    }
  });
  return text;
}

type StreamComposeOptions = {
  onChunk?: (data: ComposeStreamPayload) => void;
  onDone?: (data: ComposeStreamPayload) => void;
  loadingText?: string;
};

async function streamComposeRequest(payload: ComposeRequestPayload, options: StreamComposeOptions = {}) {
  const controller = abortController;
  const key = sceneStore._currentStoryIdentity()?.key;
  const first = await sendComposeRequest(payload, options);
  if (first.done) return { done: first.done };
  const proceed = await new Promise<boolean>(resolve => {
    dialog.warning({
      title: t('composeDelivery.missing'),
      content: first.conflict?.message,
      positiveText: t('composeDelivery.proceed'),
      negativeText: t('composeDelivery.cancel'),
      onPositiveClick: () => resolve(true),
      onAfterLeave: () => resolve(false),
    });
  });
  if (!proceed || controller?.signal.aborted || controller !== abortController) {
    throw new DOMException('user_cancelled', 'AbortError');
  }
  if (sceneStore._currentStoryIdentity()?.key !== key) throw new Error(t('composeDelivery.conflict'));
  const retry = await sendComposeRequest({ ...payload, confirmContinue: true }, options);
  if (!retry.done) throw new Error(t('composeDelivery.failed'));
  return { done: retry.done };
}

async function sendComposeRequest(payload: ComposeRequestPayload, { onChunk, onDone, loadingText = 'AI 正在创作中...' }: StreamComposeOptions = {}): Promise<StreamComposeResult> {
  const controller = abortController;
  const identity = sceneStore._currentStoryIdentity();
  const current = () => identity?.key === sceneStore._currentStoryIdentity()?.key &&
    projectStore.currentProject === payload.projectName;
  const messages = {
    conflict: t('composeDelivery.conflict'),
    interrupted: t('composeDelivery.interrupted'),
    failed: t('composeDelivery.failed'),
  };
  let binding: ComposeBinding | undefined;
  if (payload.operation !== 'bridge' && payload.mode !== 'single-node') {
    if (!identity || identity.filePath !== payload.filePath || !current() ||
        !await sceneStore.flushStorySave() || !current()) throw new Error(messages.conflict);
    const revision = sceneStore.savedStoryRevision();
    if (!revision || (payload.expectedRevision && payload.expectedRevision !== revision)) {
      throw new Error(messages.conflict);
    }
    // 信息不足确认后沿用原请求号和基线，防止旧上下文覆盖新稿。
    payload.requestId ??= newRequestId();
    payload.expectedRevision = revision;
    binding = { projectName: identity.projectName, requestId: payload.requestId, expectedRevision: revision };
  }
  const task = createStreamingTask('production', {
    text: loadingText, canCancel: true, autoStart: true,
    onCancel: () => controller?.abort('user_cancelled'),
  });
  try {
    const response = await fetchWithAuth('/api/scriptwriter/compose/stream', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
      signal: controller?.signal,
    });
    if (!response.ok) {
      const err = await response.json().catch(() => null);
      if (response.status === 409 && err?.error === 'MISSING_INFO' &&
          !payload.confirmContinue) {
        return { conflict: err };
      }
      throw new Error(err?.code === 'revision_conflict' ? messages.conflict :
        err?.message || err?.error || messages.failed);
    }
    const reader = response.body?.getReader();
    if (!reader) throw new Error(messages.interrupted);
    const done = await readComposeStream(reader, controller?.signal, binding, (event, data) => {
      const progress = data.onProgress?.message || data.onStart?.message || data.message || loadingText;
      if (data.onStats) task.applyStats(data.onStats, loadingText, { progress });
      if (event === 'chunk') {
        if (!data.onStats && data.text) task.push(data.text, loadingText, { progress });
        if (current()) onChunk?.(data);
      } else task.setProgress(progress);
    }, messages);
    if (done.onStats) task.applyStats(done.onStats, loadingText, { progress: done.onDone?.message || loadingText });
    if (!current() || (binding && sceneStore.savedStoryRevision() !== binding.expectedRevision)) {
      if (binding) bus.emit('toast', { type: 'warning', message: t('composeDelivery.changed') });
      throw new DOMException('selection_changed', 'AbortError');
    }
    if (done.recovered) bus.emit('toast', { type: 'warning', message: t('composeDelivery.recovered') });
    if (done.receipt?.archiveFailed) bus.emit('toast', { type: 'warning', message: t('composeDelivery.archive') });
    if (done.memory === 'failed') bus.emit('toast', { type: 'warning', message: t('composeDelivery.memory') });
    onDone?.(done);
    return { done };
  } finally {
    task.dispose();
  }
}

function buildCurrentSceneContextForCritic() {
  if (!sceneStore.currentScene) return '';
  let context = '';
  if (sceneStore.currentScene.scene) {
    context += `# ${sceneStore.currentScene.scene}\n`;
  }
  if (sceneStore.currentScene.intro) {
    context += `@intro\n${sceneStore.currentScene.intro}\n\n`;
  }
  if (sceneStore.currentScene.thought) {
    context += `<conception>\n${sceneStore.currentScene.thought}\n</conception>\n\n`;
  }
  context += nodesToArc(sceneStore.currentScene.dia || []);
  return context.trim();
}

function buildCriticActiveContext() {
  const parts: string[] = [];
  if (fileStore.selectedFile?.path) {
    parts.push(`当前文件：${fileStore.selectedFile.path}`);
  }
  if (isNovelMode.value) {
    parts.push('当前审查目标：整篇小说正文');
  } else {
    if (sceneStore.currentScene?.scene) {
      parts.push(`当前场景：${sceneStore.currentScene.scene}`);
    }
    if (sceneStore.currentNode?.id) {
      parts.push(`当前焦点节点ID：${sceneStore.currentNode.id}`);
    }
    if (sceneStore.currentNode?.txt) {
      parts.push(`当前焦点节点文本：${sceneStore.currentNode.txt}`);
    }
  }
  return parts.join('\n');
}

async function handleCriticReview() {
  if (!canRunCritic.value) {
    bus.emit('toast', { type: 'warning', message: isNovelMode.value ? '请先打开一个小说文件' : '请先选择一个场景再进行评审' });
    return;
  }

  generating.value = true;
  abortController = new AbortController();
  criticResult.value = null;

  try {
    const identity = sceneStore._currentStoryIdentity()?.key;
    const scene = sceneStore.currentScene;
    const stillHere = () => identity === sceneStore._currentStoryIdentity()?.key && scene === sceneStore.currentScene;
    if (!await sceneStore.flushStorySave() || !stillHere()) throw new Error(t('composeDelivery.conflict'));

    const currentFilePath = fileStore.selectedFile?.path || sceneStore.currentFilePath || '';
    const payload = {
      projectName: projectStore.currentProject,
      guidance: criticGuidance.value || '',
      activeContext: buildCriticActiveContext(),
      sceneName: isNovelMode.value ? '' : (sceneStore.currentScene?.scene || ''),
      filePath: currentFilePath,
      script_text: isNovelMode.value
        ? String(sceneStore.scriptData || '')
        : buildCurrentSceneContextForCritic(),
    };

    const response = await fetchWithAuth('/api/ai/critic', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
      signal: abortController?.signal,
    });

    if (!response.ok) {
      const err = await response.json().catch(() => null);
      throw new Error(err?.error || `HTTP ${response.status}`);
    }

    const review = await response.json();
    if (!stillHere()) throw new Error(t('composeDelivery.conflict'));
    criticResult.value = review;
    bus.emit('toast', { type: 'success', message: isNovelMode.value ? '小说评审完成' : '场景评审完成' });
  } catch (e: unknown) {
    if (isAbortError(e)) return;
    bus.emit('toast', { type: 'error', message: getErrorMessage(e, 'Critic 评审失败') });
  } finally {
    generating.value = false;
    abortController = null;
  }
}

async function reloadCurrentStorySelection(currentSceneName: string | null | undefined, currentNodeId: number | null | undefined, preferNextNode = true) {
  if (!fileStore.selectedFile?.path) return;
  await sceneStore.loadStory(fileStore.selectedFile.path);
  if (!currentSceneName) return;
  const scene = (Array.isArray(sceneStore.scriptData) ? sceneStore.scriptData : []).find(s => s.scene === currentSceneName);
  if (!scene) return;
  sceneStore.selectScene(scene);
  if (!currentNodeId) return;

  let targetNode: ArcDialogueNode | null = null;
  const flatNodes: ArcDialogueNode[] = [];
  const flatten = (nodes: ArcDialogueNode[]) => {
    nodes.forEach(n => {
      flatNodes.push(n);
      if (n.opt) n.opt.forEach(o => flatten(o.dia || []));
    });
  };
  flatten(scene.dia || []);

  const currentIndex = flatNodes.findIndex(n => n.id === currentNodeId);
  if (preferNextNode && currentIndex !== -1 && currentIndex + 1 < flatNodes.length) {
    targetNode = flatNodes[currentIndex + 1];
  } else {
    targetNode = flatNodes.find(n => n.id === currentNodeId) || null;
  }

  if (targetNode) {
    sceneStore.selectDialogue(targetNode);
    setTimeout(() => {
      const el = document.getElementById(`node-${targetNode.id}`);
      if (el) el.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }, 100);
  }
}

async function handleMultiNode() {
  if (isNovelMode.value) {
    generating.value = true;
    abortController = new AbortController();

    try {
      await sceneStore._saveStory();
      lastThought.value = '';
      sceneStore.setLastScriptwriterThought('');

      const currentFilePath = fileStore.selectedFile?.path || sceneStore.currentFilePath || '';
      const resultWrapper = await streamComposeRequest({
        operation: 'continue',
        mode: 'multi-node',
        projectName: projectStore.currentProject,
        context: String(sceneStore.scriptData || ''),
        guidance: multiPrompt.value || '请紧接当前正文继续写作，保持小说格式一致。',
        selectedCharacterIds: [],
        segmentCount: Number(multiSegments.value),
        filePath: currentFilePath,
        sceneName: '',
        nodeId: 0,
        lastNodeText: '',
      }, {
        loadingText: 'AI 正在续写小说...',
        onDone: (result) => {
          if (result.thought) {
            lastThought.value = result.thought;
            sceneStore.setLastScriptwriterThought(result.thought);
          }
        }
      });

      if (resultWrapper?.done?.thought) {
        lastThought.value = resultWrapper.done.thought;
        sceneStore.setLastScriptwriterThought(resultWrapper.done.thought);
      }
      await sceneStore.loadStory(currentFilePath);
      bus.emit('toast', { type: 'success', message: 'AI 小说续写完成' });
    } catch (e: unknown) {
      if (isAbortError(e)) return;
      bus.emit('toast', { type: 'error', message: getErrorMessage(e, 'AI 小说续写失败') });
    } finally {
      generating.value = false;
      abortController = null;
    }
    return;
  }

  if (!sceneStore.currentScene) return;
  if (selectedCharacterIds.value.length === 0 || selectedCharacterIds.value.length > 4) {
    bus.emit('toast', { type: 'error', message: '请选择 1 到 4 个参与角色' });
    return;
  }
  generating.value = true;
  abortController = new AbortController();
  
  // 确保在请求 AI 之前保存当前剧本
  try {
    await sceneStore._saveStory();
  } catch (e: unknown) {
    console.warn('AI 请求前自动保存失败:', e);
  }

  try {
    // 构建完整的场景文本上下文
    let context = '';
    if (sceneStore.currentScene) {
      // 场景标题与场景级 thought 也纳入上下文，提升续写一致性
      if (sceneStore.currentScene.scene) {
        context += `# ${sceneStore.currentScene.scene}\n`;
      }
      if (sceneStore.currentScene.intro) {
        context += `@intro\n${sceneStore.currentScene.intro}\n\n`;
      }
      if (sceneStore.currentScene.thought) {
        context += `<conception>\n${sceneStore.currentScene.thought}\n</conception>\n\n`;
      }
      context += nodesToArc(sceneStore.currentScene.dia || []);
    }
    
    // 获取当前节点的文本作为锚点（如果是从场景开始写，则为空）
    const lastNodeText = sceneStore.currentNode?.txt || '';
    const currentSceneName = sceneStore.currentScene?.scene;
    const currentNodeId = sceneStore.currentNode?.id;

    lastThought.value = ''; 
    sceneStore.setLastScriptwriterThought('');
    
    const payload: ComposeRequestPayload = {
      operation: 'continue',
      mode: 'multi-node',
      projectName: projectStore.currentProject,
      context,
      guidance: multiPrompt.value,
      selectedCharacterIds: selectedCharacterIds.value.map((v) => Number(v)).filter((n) => !Number.isNaN(n)),
      segmentCount: Number(multiSegments.value),
      filePath: fileStore.selectedFile?.path || '',
      sceneName: sceneStore.currentScene?.scene || '',
      nodeId: sceneStore.currentNode?.id || 0,
      lastNodeText,
    };

    const { done: result } = await streamComposeRequest(payload, {
      loadingText: 'AI 正在构思剧情...',
    });
    if (result.thought) {
      lastThought.value = result.thought;
      sceneStore.setLastScriptwriterThought(result.thought);
    }
    // 成功提示
    bus.emit('toast', { type: 'success', message: 'AI 续写完成' });
    await reloadCurrentStorySelection(currentSceneName, currentNodeId, true);
  } catch (e: unknown) {
    if (isAbortError(e)) return;
    bus.emit('toast', { type: 'error', message: getErrorMessage(e, 'AI 多段续写失败') });
  } finally {
    generating.value = false;
    abortController = null;
  }
}

async function handleRewriteScene() {
  if (isNovelMode.value) {
    generating.value = true;
    abortController = new AbortController();

    try {
      await sceneStore._saveStory();
      const currentFilePath = fileStore.selectedFile?.path || sceneStore.currentFilePath || '';
      const combinedGuidance = [rewriteThought.value, rewriteGuidance.value]
        .map(v => String(v || '').trim())
        .filter(Boolean)
        .join('\n\n');

      const resultWrapper = await streamComposeRequest({
        operation: 'rewrite_scene',
        mode: 'rewrite-scene',
        projectName: projectStore.currentProject,
        context: String(sceneStore.scriptData || ''),
        guidance: combinedGuidance || '请重写当前全文，使其成为更流畅、更一致的纯文本小说。',
        selectedCharacterIds: [],
        segmentCount: 0,
        filePath: currentFilePath,
        sceneName: '',
        nodeId: 0,
        rewrite: true,
      }, {
        loadingText: 'AI 正在重写小说...',
        onDone: (result) => {
          if (result.thought) {
            lastThought.value = result.thought;
            sceneStore.setLastScriptwriterThought(result.thought);
          }
        }
      });

      if (resultWrapper?.done?.thought) {
        lastThought.value = resultWrapper.done.thought;
        sceneStore.setLastScriptwriterThought(resultWrapper.done.thought);
      }
      await sceneStore.loadStory(currentFilePath);
      bus.emit('toast', { type: 'success', message: '小说重写完成' });
    } catch (e: unknown) {
      if (isAbortError(e)) return;
      bus.emit('toast', { type: 'error', message: getErrorMessage(e, '小说重写失败') });
    } finally {
      generating.value = false;
      abortController = null;
    }
    return;
  }

  if (!sceneStore.currentScene) {
    bus.emit('toast', { type: 'error', message: '请先选择一个场景' });
    return;
  }
  if (selectedCharacterIds.value.length === 0 || selectedCharacterIds.value.length > 4) {
    bus.emit('toast', { type: 'error', message: '请选择 1 到 4 个参与角色' });
    return;
  }

  generating.value = true;
  abortController = new AbortController();

  try {
    // 保存当前文件
    await sceneStore._saveStory();
    const currentSceneName = sceneStore.currentScene?.scene;

    // 构建上下文 (场景标题 + intro，但不包含对话)
    let context = '';
    if (sceneStore.currentScene.scene) {
      context += `# ${sceneStore.currentScene.scene}\n`;
    }
    if (sceneStore.currentScene.intro) {
      context += `@intro\n${sceneStore.currentScene.intro}\n\n`;
    }
    if (rewriteThought.value) {
      context += `<conception>\n${rewriteThought.value}\n</conception>\n\n`;
    }
    // 注意：不包含现有对话，因为这是重写

    const payload = {
      operation: 'rewrite_scene',
      mode: 'rewrite-scene',
      projectName: projectStore.currentProject,
      context,
      guidance: rewriteGuidance.value || '请重写整个场景，生成完整的对话内容。',
      selectedCharacterIds: selectedCharacterIds.value.map((v) => Number(v)).filter((n) => !Number.isNaN(n)),
      segmentCount: 0,
      filePath: fileStore.selectedFile?.path || '',
      sceneName: sceneStore.currentScene?.scene || '',
      nodeId: 0,
      rewrite: true
    };

    const resultWrapper = await streamComposeRequest(payload, {
      loadingText: 'AI 正在重写场景...',
      onDone: (result) => {
        if (result.thought) {
          lastThought.value = result.thought;
          sceneStore.setLastScriptwriterThought(result.thought);
        }
      }
    });

    bus.emit('toast', { type: 'success', message: '场景重写完成' });
    await reloadCurrentStorySelection(currentSceneName, 0, false);
  } catch (e: unknown) {
    if (isAbortError(e)) return;
    bus.emit('toast', { type: 'error', message: getErrorMessage(e, '场景重写失败') });
  } finally {
    generating.value = false;
    abortController = null;
  }
}

async function handleBridge() {

  if (!canGenerateBridge.value) return;
  generating.value = true;
  abortController = new AbortController();
  bridgeResult.value = [];
  
  try {
    const scenes = Array.isArray(sceneStore.scriptData) ? sceneStore.scriptData : [];
    const start = bridgePrevScene.value;
    const end = bridgeNextScene.value;
    const prevSceneData = scenes.find(s => s.scene === start);
    const nextSceneData = scenes.find(s => s.scene === bridgeNextScene.value);
    
    if (!prevSceneData || !nextSceneData) {
      throw new Error('找不到指定场景');
    }
    
    const resultWrapper = await streamComposeRequest({
      operation: 'bridge',
      mode: 'bridge',
      projectName: projectStore.currentProject,
      prevScene: prevSceneData,
      nextScene: nextSceneData,
      pacing: bridgePacing.value,
      guidance: bridgeGuidance.value,
      filePath: fileStore.selectedFile?.path || '',
      sceneName: sceneStore.currentScene?.scene || '',
    }, {
      loadingText: t('studio.draftLink'),
    });

    if (start !== bridgePrevScene.value || end !== bridgeNextScene.value || scenes !== sceneStore.scriptData) {
      throw new Error(t('composeDelivery.conflict'));
    }
    bridgeResult.value = resultWrapper.done.dialogues || [];
    
    if (bridgeResult.value.length > 0) {
      bus.emit('toast', { type: 'success', message: `生成了 ${bridgeResult.value.length} 条过渡对话` });
    } else {
      bus.emit('toast', { type: 'warning', message: '未生成任何对话' });
    }
  } catch (e: unknown) {
    if (isAbortError(e)) return;
    console.error('Bridge generation failed:', e);
    bus.emit('toast', { type: 'error', message: getErrorMessage(e, '生成过渡对话失败') });
  } finally {
    generating.value = false;
    abortController = null;
  }
}

// 将生成结果插入到场景
function insertBridgeResult() {
  if (!bridgeResult.value.length) return;
  
  // 查找目标场景（插入到 nextScene 的开头）
  const scenes = Array.isArray(sceneStore.scriptData) ? sceneStore.scriptData : [];
  const targetScene = scenes.find(s => s.scene === bridgeNextScene.value);
  
  if (!targetScene) {
    bus.emit('toast', { type: 'error', message: '找不到目标场景' });
    return;
  }
  
  // 生成新的对话节点 ID
  let maxId = 0;
  function countIds(nodes: ArcDialogueNode[]) {
    for (const node of nodes) {
      maxId = Math.max(maxId, Number(node.id) || 0);
      for (const option of node.opt ?? []) countIds(option.dia);
    }
  }
  scenes.forEach(scene => countIds(scene.dia));
  
  // 构建新对话节点
  const newNodes = bridgeResult.value.map((d, idx) => ({
    id: maxId + idx + 1,
    chr: d.chr,
    txt: d.txt
  }));
  
  // 插入到场景开头
  if (!targetScene.dia) targetScene.dia = [];
  targetScene.dia.unshift(...newNodes);
  
  // 保存
  sceneStore.scheduleStorySave({ boundary: true });
  
  bus.emit('toast', { type: 'success', message: `已插入 ${newNodes.length} 条对话到「${targetScene.scene}」` });
  bridgeResult.value = [];
}
</script>

<style scoped>
.right-panel-section { height:100%; width:100%; min-width:0; display:flex; flex-direction:column; overflow:hidden; }
header,nav,.tasks,button { display:flex; align-items:center; gap:7px; }
header { padding:9px 14px; justify-content:space-between; border-bottom:1px solid var(--spark-border); }
nav { padding:8px 14px 0; gap:12px; flex-wrap:wrap; }
button { cursor:pointer; color:var(--spark-text-muted); background:none; border:0; padding:8px 3px; font:inherit; }
button:disabled { cursor:default; opacity:.5; }
button:hover,button[aria-pressed=true] { color:var(--spark-primary); }
nav button[aria-pressed=true] { box-shadow:inset 0 -2px var(--spark-primary); }
main { display:block; flex:1; min-height:0; overflow:auto; padding:14px clamp(14px,1.35vw,24px) 56px; }
.anchor { display:grid; gap:5px; padding:12px 14px; margin-bottom:18px; overflow-wrap:anywhere;
  border-left:2px solid var(--spark-primary); background:linear-gradient(115deg,var(--spark-primary-container),transparent); }
.anchor strong { font-size:18px; font-weight:500; }
.anchor p { display:-webkit-box; -webkit-line-clamp:3; -webkit-box-orient:vertical; overflow:hidden; }
p,small,.quiet { color:var(--spark-text-muted); font-size:14px; line-height:1.7; margin:0; }
.quiet { display:grid; gap:12px; justify-items:center; padding:52px 16px; }
.tasks { flex-wrap:wrap; gap:4px 10px; margin-bottom:14px; }
.tasks button { border-radius:5px; padding:5px 9px; font-size:14px; }
.tasks button[aria-pressed=true] { background:var(--spark-primary-container); }
.mode-content { display:grid; grid-template-columns:minmax(0,1fr); gap:14px; }
.mode-content label { display:grid; gap:7px; }
summary { color:var(--spark-primary); cursor:pointer; padding:9px 0; }
details { border-block-start:1px solid var(--spark-border); }
.warn { border-inline-start:2px solid var(--spark-warning); padding-inline:12px; color:var(--spark-text); }
@media(prefers-reduced-motion:no-preference) { main { animation:turn .2s ease-out; } @keyframes turn {from{opacity:.35;transform:translateY(4px)}} }
.critic-result {
  margin-top: 12px;
  padding: 12px;
  border-radius: 8px;
  background: var(--spark-bg);
  border: 1px solid rgba(208, 48, 80, 0.12);
}

.critic-risk-score {
  font-size: var(--spark-fs-xs);
  color: var(--spark-text-muted);
}

.critic-summary,
.critic-brief,
.critic-hit-reason,
.critic-hit-suggestion,
.critic-empty-hits {
  font-size: var(--spark-fs-sm);
  line-height: 1.6;
  color: var(--spark-text);
}

.critic-summary {
  margin-top: 10px;
}

.critic-brief {
  margin-top: 8px;
  color: var(--spark-text-muted);
}

.critic-score-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px;
}

.critic-score-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 8px 10px;
  border-radius: 6px;
  background: rgba(255, 255, 255, 0.03);
}

.critic-score-label {
  font-size: var(--spark-fs-xs);
  color: var(--spark-text-muted);
}

.critic-hit-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.critic-hit-item {
  padding: 10px;
  border-radius: 8px;
  background: rgba(0, 0, 0, 0.04);
}

.critic-hit-suggestion {
  margin-top: 6px;
  color: var(--spark-text-muted);
}

.critic-evidence-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-top: 8px;
}

.critic-evidence-item {
  padding: 8px;
  border-left: 3px solid rgba(208, 48, 80, 0.5);
  background: rgba(208, 48, 80, 0.05);
  border-radius: 4px;
}

.critic-evidence-quote {
  font-size: var(--spark-fs-xs);
  color: var(--spark-text);
}

.critic-evidence-reason {
  margin-top: 4px;
  font-size: var(--spark-fs-xs);
  color: var(--spark-text-muted);
}
</style>
