<template>
  <div class="chat-welcome">
    <div class="welcome-min">
      <div class="welcome-intro">
        <InkBook />
        <div class="welcome-copy">
          <span>{{ greetWord }}</span>
          <h1>
            {{ t('paper.brand') }}<b>{{ t('paper.seal') }}</b>
          </h1>
          <p>{{ t('views.home.tagline') }}</p>
        </div>
      </div>
      <div class="welcome-proj-row">
        <div class="welcome-proj-pill" :class="{ 'is-warn': !projectStore.currentProject }">
          <span class="welcome-proj-dot"></span>
          <span v-if="projectStore.currentProject"
            >{{ projectStore.currentProject }} · {{ workspaceModeLabel }}</span
          >
          <span v-else>{{ t('homeFlow.free') }}</span>
        </div>
        <button
          v-if="compactSections || !projectStore.currentProject"
          class="welcome-link-btn"
          @click="projectStore.createProject()"
        >
          {{ t('views.home.newProject') }}
        </button>
      </div>

      <!-- 没有项目时只试演，已有项目时沿聊天发送链路。 -->
      <div class="welcome-composer">
        <div v-if="compactSections && projectStore.currentProject" class="recipient">
          <span>{{ t('firstReader.recipient',{name:getAgentName(recipient)}) }}</span>
          <button type="button" v-if="recipient!=='agent_director'" @click="emit('director')">
            {{ t('firstReader.recipient',{name:getAgentName('agent_director')}) }}
          </button>
        </div>
        <ui-input
          :value="draft"
          type="textarea"
          :autosize="{ minRows: 3, maxRows: 6 }"
          :placeholder="placeholder"
          class="welcome-textarea"
          @update:value="draft = $event"
          @keydown.enter.exact="onEnter"
        />
        <div class="welcome-composer-foot">
          <ChatFileImportButton
            v-if="chatStore.currentAgentId===recipient && projectStore.currentProject && chatStore.activeProjectName === projectStore.currentProject && chatStore.primarySession"
            :session-id="chatStore.primarySession.id" :agent-id="chatStore.currentAgentId"
          />
          <ui-tooltip trigger="hover">
            <template #trigger>
              <ui-button
                quaternary
                size="small"
                class="welcome-save-muse"
                :aria-label="t('views.home.saveMuseTitle')"
                :loading="savingMuse"
                @click="fileMuse"
              >
                <template #icon><ui-icon :component="Sparkles" /></template>
                {{ t('homeFlow.save') }}
              </ui-button>
            </template>
            {{ t('views.home.saveMuseTitle') }}
          </ui-tooltip>
          <IdeaStageButton @click="emit('openStage')" />
          <span class="welcome-foot-hint">{{ t(projectStore.currentProject ? 'views.home.sendHint' : 'homeFlow.local') }}</span>
          <ui-button
            circle
            type="primary"
            v-if="projectStore.currentProject"
            class="welcome-send-btn"
            :aria-label="t('views.home.sendHint')"
            :loading="sending"
            :disabled="recipientBusy"
            @click="handleSend"
          >
            <template #icon><ui-icon :component="ArrowUp" /></template>
          </ui-button>
        </div>
        <small v-if="recipientBusy" role="status">{{ t('firstReader.unavailable') }}</small>
      </div>

      <!-- 最近两列：项目 + 灵感草稿（compact 模式默认折叠，窄屏首屏只留问候+输入） -->
      <div v-if="recentProjects.length || recentMuses.length || projectStore.currentProject" class="welcome-recents" :class="{ 'is-collapsed': !recentsOpen }">
        <button
          class="welcome-fold-bar"
          type="button"
          :aria-expanded="recentsOpen"
          @click="recentsOpen = !recentsOpen"
        >
          <span>{{ t('views.home.recentProjects') }} / {{ t('views.home.recentMuses') }}</span>
          <span class="welcome-fold-chevron" :class="{ 'is-open': recentsOpen }">›</span>
        </button>
        <div v-show="recentsOpen" class="welcome-recents-grid">
          <section class="welcome-recent-card">
            <header>
              <PaperMotif name="structure" /><span>{{ t('views.home.recentProjects') }}</span>
              <button v-if="allProjects.length > 3 || showProjects" :aria-expanded="showProjects"
                @click="showProjects = !showProjects; filter = ''">
                {{ t(showProjects ? 'homeFlow.less' : 'views.home.viewAll') }}
              </button>
            </header>
            <input v-if="showProjects" type="search" v-model="filter" class="project-filter"
              :aria-label="t('homeFlow.search')" :placeholder="t('homeFlow.search')" />
            <small v-if="showProjects && !visibleProjects.length">{{ t('homeFlow.none') }}</small>
            <div :class="{ 'all-projects': showProjects }">
              <button
                v-for="name in visibleProjects"
                :key="name"
                type="button"
                class="welcome-rrow"
                :class="{ 'is-active': name === projectStore.currentProject }"
                @click="openProject(name)"
              >
                <span
                  class="welcome-rrow-cover"
                  :class="name === projectStore.currentProject ? 'is-active' : ''"
                >
                  <ui-icon :component="projectModeIcon(name)" />
                </span>
                <span class="welcome-rrow-text">
                  <span class="welcome-rrow-title">{{ name }}</span>
                  <span class="welcome-rrow-meta">{{ projectModeLabel(name) }}</span>
                </span>
                <span class="welcome-rrow-go">›</span>
              </button>
            </div>
            <ui-empty
              v-if="recentProjects.length === 0"
              size="small"
              :description="t('views.home.noProjectHint')"
            />
          </section>

          <section class="welcome-recent-card">
            <header>
              <PaperMotif name="chat" /><PaperMotif
                v-if="impression"
                :key="impression"
                name="letter"
                class="incoming"
              /><span>{{ t('views.home.recentMuses') }}</span>
              <button @click="goMuseWorkshop">{{ t('views.home.viewAll') }}</button>
            </header>
            <div v-for="item in recentMuses" :key="item.id" class="muse-entry">
              <button type="button" class="welcome-mrow" :aria-expanded="selectedMuse === item.id"
                @click="selectedMuse = selectedMuse === item.id ? '' : item.id">
                <span v-if="museTitle(item)" class="welcome-mrow-title">{{ museTitle(item) }}</span>
                <span class="muse-body" :class="{ 'welcome-mrow-desc': museTitle(item) }">{{ museText(item) }}</span>
              </button>
              <div v-if="selectedMuse === item.id" class="muse-preview">
                <button @click="emit('openStage',museText(item))">{{ t('ideaStage.launch') }}</button>
                <button v-if="projectStore.currentProject" :disabled="!!adopting" @click="adoptMuse(item)">
                  {{ t('homeFlow.adopt', { project: projectStore.currentProject }) }}
                </button>
              </div>
            </div>
            <ui-empty
              v-if="recentMuses.length === 0"
              size="small"
              :description="t('views.world.history.emptyDrafts')"
            />
          </section>
        </div>
      </div>

      <!-- 引导：快速开始 + 字字斟酌（原欢迎页文案，扁平无浮雕；compact 模式默认折叠） -->
      <div class="welcome-tips" :class="{ 'is-collapsed': !tipsOpen }">
        <button
          class="welcome-fold-bar"
          type="button"
          :aria-expanded="tipsOpen"
          @click="tipsOpen = !tipsOpen"
        >
          <span
            >{{ t('components.chatWelcome.quickStart') }} /
            {{ t('components.chatWelcome.proWorkflow') }}</span
          >
          <span class="welcome-fold-chevron" :class="{ 'is-open': tipsOpen }">›</span>
        </button>
        <div v-show="tipsOpen" class="welcome-tips-body">
          <div class="tip-section">
            <div class="tip-section-header">
              <span class="tip-section-title">{{ t('components.chatWelcome.quickStart') }}</span>
            </div>
            <ul class="tip-list">
              <li v-for="(tip, i) in quickStartTips" :key="i" class="tip-item">
                <span class="tip-num">{{ i + 1 }}</span>
                <span class="tip-text">{{ tip }}</span>
              </li>
            </ul>
          </div>

          <div class="tip-section">
            <div class="tip-section-header">
              <span class="tip-section-title">{{ t('components.chatWelcome.proWorkflow') }}</span>
            </div>
            <p class="tip-section-hint">{{ t('components.chatWelcome.proWorkflowHint') }}</p>
            <ul class="tip-list">
              <li v-for="(tip, i) in proTips" :key="i" class="tip-item">
                <span class="tip-num">{{ i + 1 }}</span>
                <span class="tip-text">{{ tip.text }}</span>
                <button
                  class="tip-goto"
                  :title="t('components.chatWelcome.goToPage')"
                  @click.stop="goToView(tip.view)"
                >
                  →
                </button>
              </li>
            </ul>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue';
import { UiButton, UiEmpty, UiIcon, UiInput, UiTooltip } from '@/components/controls';
import { useI18n } from 'vue-i18n';
import { ArrowUp, BookOpen, Clapperboard, Sparkles } from '@lucide/vue';
import ChatFileImportButton from './ChatFileImportButton.vue';
import IdeaStageButton from './IdeaStageButton.vue';
import PaperMotif from '@/components/share/PaperMotif.vue';
import InkBook from '@/components/share/InkBook.vue';
import { useAgentRegistry } from '@/composables/useAgentRegistry';
import { useHomeLogic } from '@/composables/useHomeLogic';
import { useProjectStore } from '@/components/stores/projectStore';
import { useViewStore, type AppViewKey } from '@/components/stores/viewStore';
import { bindInspiration } from '@/services/storyService';
import type { InspirationEntry } from '@/services/aiContracts';
import bus from '@/eventBus';

const { t } = useI18n();
const {getAgentName}=useAgentRegistry();
const projectStore = useProjectStore();
const viewStore = useViewStore();

const props = withDefaults(
  defineProps<{
    /** 紧凑分段模式：最近/引导默认折叠（移动首页首屏用），桌面默认全量展开 */
    compactSections?: boolean;
    recipient?:string;
  }>(),
  {
    compactSections: false,
    recipient:'agent_director',
  },
);

const emit = defineEmits<{
  (e: 'openStage', idea?: string): void;
  (e: 'director'):void;
  (e: 'send', text: string): void;
}>();

// 分段折叠：默认展开；compact 模式默认折叠，用户点条展开（状态常驻本组件实例）。
const impression = ref(0);
async function fileMuse() {
  if (await saveAsMuse()) {
    recentsOpen.value = true;
    impression.value++;
  }
}
const recentsOpen = ref(!props.compactSections);
const tipsOpen = ref(false);

const draft = defineModel<string>('draft', { required:true });
const {
  savingMuse,
  sending,
  greetWord,
  placeholder,
  recentProjects,
  allProjects,
  chatStore,
  refreshMuses,
  recentMuses,
  openProject,
  saveAsMuse,
  beginSendToDirector,
} = useHomeLogic(draft);

const workspaceModeLabel = computed(() =>
  projectStore.currentWorkspaceMode === 'novel'
    ? t('components.fileExplorer.novel')
    : t('components.fileExplorer.script'),
);

function projectModeLabel(name: string): string {
  return projectStore.projectMode(name) === 'novel'
    ? t('components.fileExplorer.novel')
    : t('components.fileExplorer.script');
}

function projectModeIcon(name: string) {
  return projectStore.projectMode(name) === 'novel' ? BookOpen : Clapperboard;
}

function onEnter(event: KeyboardEvent) {
  if (event.isComposing || event.keyCode === 229) return;
  event.preventDefault();
  handleSend();
}

const recipientBusy=computed(()=>!!projectStore.currentProject && chatStore.unavailableReaders.has(props.recipient));
function handleSend() {
  if (recipientBusy.value) return;
  const text = beginSendToDirector();
  if (!text || chatStore.sending) return;
  if (!projectStore.currentProject) {
    emit('openStage');
    return;
  }
  draft.value = '';
  emit('send', text);
}

// ── 引导文案（原欢迎页两组 tips，扁平化回归；跳转走 viewStore，不自造管线） ──
const quickStartTips = computed(() => [
  t('components.chatWelcome.quickTip1'),
  t('components.chatWelcome.quickTip2'),
  t('components.chatWelcome.quickTip3'),
  t('components.chatWelcome.quickTip4'),
]);

const proTips = computed(() => [
  { text: t('components.chatWelcome.proTip1'), view: 'world' as AppViewKey },
  { text: t('components.chatWelcome.proTip2'), view: 'synopsis' as AppViewKey },
  { text: t('components.chatWelcome.proTip3'), view: 'structure' as AppViewKey },
  { text: t('components.chatWelcome.proTip4'), view: 'blueprint' as AppViewKey },
  { text: t('components.chatWelcome.proTip5'), view: 'engine' as AppViewKey },
]);

function goToView(view: AppViewKey) {
  viewStore.setView(view);
}

function goMuseWorkshop() {
  viewStore.setView('world');
}

function museText(item: InspirationEntry) {
  return item.content?.trim() || item.source?.trim() || '';
}

function museTitle(item: InspirationEntry) {
  const source = item.source?.trim() || '';
  return source && source !== museText(item) ? source.split('\n')[0] : '';
}

const selectedMuse = ref('');
const adopting = ref('');
const showProjects = ref(false);
const filter = ref('');
const visibleProjects = computed(() => {
  if (!showProjects.value) return recentProjects.value;
  const needle = filter.value.trim().toLocaleLowerCase();
  return allProjects.value.filter(name => name.toLocaleLowerCase().includes(needle));
});

async function adoptMuse(item: InspirationEntry) {
  const projectName = projectStore.currentProject;
  if (!projectName) {
    bus.emit('toast', { type: 'info', message: t('common.selectProjectFirst') });
    viewStore.setView('world');
    return;
  }
  if (adopting.value) return;
  adopting.value = item.id;
  try {
    const result = await bindInspiration(item.id, projectName);
    const unboundIds = (result as { unbound_ids?: string[] } | null)?.unbound_ids || [];
    bus.emit('inspiration-bind-changed', {
      boundId: item.id,
      unboundIds,
      projectName,
      entry: item,
    });
    selectedMuse.value = '';
    await refreshMuses();
    if (projectStore.currentProject !== projectName) return;
    await projectStore.refreshCurrentProjectInspiration(projectName);
    bus.emit('toast', { type: 'success', message: t('views.home.adoptMuseHint') });
  } catch (e: unknown) {
    const msg = e instanceof Error ? e.message : String(e || '');
    bus.emit('toast', { type: 'error', message: msg });
  } finally {
    adopting.value = '';
  }
}
</script>

<style scoped>
.chat-welcome {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  container-type: inline-size;
  position: relative;
  background: var(--paper);
}
.welcome-min {
  width: min(88%, 1040px);
  padding: clamp(12px, 2cqw, 30px) 0 34px;
  margin: auto;
}
.welcome-intro {
  position: relative;
  display: flex;
  align-items: center;
  min-height: clamp(160px, 24cqw, 290px);
}
.welcome-intro .book {
  position: absolute;
  width: 65%;
  right: 0;
  mask-image: linear-gradient(90deg, transparent, #000 24%);
}
.welcome-copy {
  position: relative;
  pointer-events: none;
  color: var(--spark-text-muted);
}
.welcome-copy > span {
  font-size: 15px;
  letter-spacing: 0.14em;
  color: var(--spark-primary);
}
.welcome-copy h1 {
  display: flex;
  align-items: center;
  gap: 14px;
  line-height: 1.35;
  font-size: clamp(33px, 5cqw, 61px);
  color: var(--ink);
  letter-spacing: 0.04em;
  position: relative;
  padding-bottom: 9px;
}
.welcome-copy b {
  writing-mode: vertical-rl;
  font-size: 13px;
  color: var(--spark-danger);
  padding: 3px 0;
  rotate: -7deg;
  letter-spacing: 1px;
  border: 1px solid;
  border-radius: 4px;
}
.welcome-copy h1:after {
  content: '';
  height: 9px;
  width: 85%;
  background: var(--spark-primary);
  position: absolute;
  bottom: 6px;
  left: 0;
  opacity: 0.5;
  clip-path: polygon(0 83%, 65% 12%, 98% 51%, 30% 63%);
  animation: paper-draw 0.76s var(--ease-paper);
}
.welcome-proj-row,
.welcome-proj-pill,
.welcome-composer-foot,
.welcome-rrow,
.welcome-recent-card header,
.tip-item,
.welcome-fold-bar {
  display: flex;
  align-items: center;
  gap: 10px;
}
.welcome-proj-row {
  justify-content: space-between;
  margin: 9px 2px;
  font-size: 15px;
}
.welcome-proj-pill {
  min-width: 0;
  color: var(--ink);
}
.welcome-proj-pill span:last-child {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.welcome-proj-dot {
  width: 6px;
  height: 6px;
  background: var(--spark-primary);
  border-radius: 50%;
  flex: none;
}
.welcome-link-btn,
.welcome-recent-card button,
.tip-goto {
  color: var(--spark-primary);
  white-space: nowrap;
}
.welcome-composer {
  border: 1px solid var(--rule);
  border-radius: 15px;
  background: var(--paper);
  padding: 12px 16px;
  transition:
    border-color 0.25s,
    box-shadow 0.27s;
}
.recipient {display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap;color:var(--spark-text-muted);font-size:13px}
.recipient button {font:inherit;color:var(--spark-revision-mark);padding:4px 6px;background:var(--spark-revision-wash);border:0;border-radius:6px}
.welcome-composer:focus-within {
  border-color: var(--spark-primary);
  box-shadow: 0 0 0 4px var(--soft);
}
.welcome-textarea.ui-input {
  padding: 0;
  border: 0;
  box-shadow: none;
  font-size: 17px;
  max-height: none;
}
.welcome-textarea :deep(textarea) {
  resize: none;
  line-height: 1.82;
}
.welcome-composer-foot {
  margin-top: 9px;
  gap: 5px;
}
.welcome-foot-hint {
  font-size: 13px;
  color: var(--spark-text-muted);
  margin-left: auto;
  margin-right: 7px;
}
.welcome-send-btn {
  border-radius: 10px;
  flex: none;
}
.welcome-send-btn:hover :deep(svg) {
  transform: translateY(-3px);
}
.welcome-fold-bar {
  width: 100%;
  padding-block: 19px;
  justify-content: space-between;
  color: var(--spark-text-muted);
}
.welcome-recents,
.welcome-tips {
  border-top: 1px solid var(--spark-border);
  margin-top: 26px;
}
.welcome-recents:not(.is-collapsed) .welcome-fold-bar {
  font-size: 0;
  padding: 0;
  height: 18px;
}
.welcome-fold-chevron {
  font-size: 21px;
  line-height: 1;
  transition: rotate 0.3s;
}
.welcome-fold-chevron.is-open {
  rotate: 90deg;
}
.welcome-recents-grid,
.welcome-tips-body {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 5%;
  animation: paper-rise 0.35s var(--ease-paper);
}
.welcome-recent-card {
  min-width: 0;
}
.welcome-recent-card header {
  justify-content: flex-start;
  margin-bottom: 13px;
  font-size: 18px;
  color: var(--ink);
}
.welcome-recent-card header button,
.tip-section-hint {
  font-size: 14px;
}
.welcome-rrow,
.welcome-mrow {
  padding: 11px 9px;
  cursor: pointer;
  border-radius: 8px;
  transition:
    background 0.18s,
    translate 0.22s;
}
.welcome-rrow:hover,
.welcome-mrow:hover {
  background: var(--soft);
  translate: 3px 0;
}
.welcome-rrow-cover {
  color: var(--spark-primary);
  font-size: 21px;
}
.welcome-rrow-go {
  margin-left: auto;
}
.welcome-rrow-title,
.welcome-rrow-meta,
.welcome-mrow-desc {
  display: block;
  text-overflow: ellipsis;
  overflow: hidden;
  white-space: nowrap;
}
.welcome-rrow-meta,
.welcome-mrow-desc,
.tip-section-hint,
.welcome-mrow-tag {
  font-size: 13px;
  color: var(--spark-text-muted);
}
.welcome-rrow-text {
  min-width: 0;
}
.tip-item {
  align-items: start;
  margin-block: 10px;
}
.tip-num {
  color: var(--spark-primary);
}
@keyframes paper-rise {
  from {
    opacity: 0;
    transform: translateY(6px);
  }
}
@container (max-width:660px) {
  .welcome-intro .book {
    width: 70%;
    right: -6%;
  }
  .welcome-copy p,
  .welcome-foot-hint {
    display: none;
  }
  .welcome-send-btn {
    margin-left: auto;
  }
  .welcome-recents-grid,
  .welcome-tips-body {
    grid-template-columns: 1fr;
    gap: 16px;
  }
  .welcome-copy h1 {
    font-size: clamp(22px, 6.6cqw, 34px);
    gap: 5px;
  }
  .welcome-copy > span {
    font-size: 13px;
  }
  .welcome-copy b {
    font-size: 10px;
  }
  .welcome-composer {
    padding: 10px;
  }
  .welcome-intro {
    min-height: 130px;
  }
  .welcome-composer-foot {
    flex-wrap: wrap;
  }
}

.welcome-recent-card header button {
  margin-left: auto;
}
.welcome-recent-card header .motif {
  width: 39px;
  height: 39px;
}
.welcome-recents-grid {
  position: relative;
  gap: 8%;
}
.welcome-recents-grid:before {
  content: '';
  position: absolute;
  left: 50%;
  top: 8%;
  height: 86%;
  width: 1px;
  background: linear-gradient(transparent, var(--rule) 25% 75%, transparent);
}
.welcome-composer {
  position: relative;
  background: linear-gradient(155deg, var(--paper) 41%, var(--soft) 182%);
  border-radius: 13px;
}
.welcome-composer:after {
  content: '';
  position: absolute;
  bottom: -1px;
  left: 12px;
  right: 12px;
  height: 2px;
  opacity: 0;
  transform: scaleX(0.05);
  transform-origin: left;
  background: linear-gradient(90deg, var(--spark-primary), transparent);
  transition:
    opacity 0.25s,
    transform 0.6s var(--ease-paper);
}
.welcome-composer:focus-within:after {
  opacity: 0.8;
  transform: none;
}
.welcome-composer-foot :deep(.ui-button) {
  color: var(--ink);
}
.welcome-proj-row {
  justify-content: flex-start;
  gap: 20px;
  margin: 12px 2px;
}
.welcome-rrow.is-active {
  background: linear-gradient(95deg, var(--soft), transparent);
}
.welcome-fold-bar .welcome-fold-chevron {
  color: var(--spark-primary);
}
@container (max-width:660px) {
  .welcome-recents-grid {
    gap: 18px;
  }
  .welcome-recents-grid:before {
    display: none;
  }
  .welcome-min {
    width: 94%;
  }
}

.welcome-recent-card button:is(.welcome-rrow, .welcome-mrow) {
  display: flex;
  width: 100%;
  text-align: left;
  color: var(--ink);
  font-size: 16px;
}
.welcome-recent-card button.welcome-mrow {
  flex-direction: column;
  align-items: start;
}
.welcome-recent-card .welcome-mrow-desc {
  max-width: 100%;
}
.welcome-composer .welcome-textarea :deep(textarea) {
  background: transparent;
}
.welcome-recents:not(.is-collapsed) .welcome-fold-bar {
  justify-content: end;
}
@container (max-width:660px) {
  .welcome-min {
    padding: 0 0 30px;
  }
  .welcome-intro {
    min-height: 124px;
  }
  .welcome-intro .book {
    width: 67%;
    right: -3%;
  }
}

.welcome-recent-card header {
  position: relative;
}
.welcome-recent-card header .incoming {
  position: absolute;
  left: 0;
  opacity: 0;
  animation: arrive 0.78s var(--ease-paper);
}
@keyframes arrive {
  0% {
    transform: translate(-90px, -78px) rotate(-27deg) scale(0.6);
    opacity: 0;
  }
  46% {
    opacity: 1;
    transform: translate(15px, -45px) rotate(14deg);
  }
  80% {
    opacity: 1;
    transform: translate(0, 0) rotate(-4deg);
  }
}
.all-projects { max-height: min(42vh, 360px); overflow-y: auto; }
.project-filter {
  width: 100%;
  border-bottom: 1px solid var(--rule);
  padding: 8px;
  color: inherit;
  background: transparent;
}
.welcome-mrow-title { max-width: 100%; overflow: hidden; text-overflow: ellipsis; }
.welcome-recent-card .muse-preview {
  padding: 2px 12px 10px;
  background: linear-gradient(95deg, var(--soft), transparent);
  border-inline-start: 1px solid var(--rule);
}
.muse-body {
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.welcome-recent-card button.welcome-mrow[aria-expanded="true"] .muse-body {
  font-size: 16px;
  line-height: 1.85;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
  max-height: min(30vh, 16em);
  overflow: auto;
  margin: 6px 0;
}
.welcome-recent-card .muse-preview button {
  padding: 8px 12px 6px 0;
  white-space: normal;
  overflow-wrap: anywhere;
  text-align: start;
}
</style>
