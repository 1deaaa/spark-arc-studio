<template>
  <div class="view-container">
    <GlobalLoading scope="style" />
    <!-- Header Section -->
    <div class="view-header spark-desktop-header">
      <div class="spark-desktop-header__left">
        <div class="spark-desktop-header__title-row">
          <h2 class="spark-desktop-title">{{ t('views.style.desktop.title') }}</h2>
          <OnboardingHelpButton scene-id="page-style" />
          <AiSettingsPanel :visible="true" compact agent-name="agent_style" />
          <span class="spark-desktop-subtitle">{{ t('views.style.desktop.subtitle') }}</span>
        </div>
      </div>
      <div class="header-right spark-desktop-header__actions">
        <input
          ref="styleProfileImportInput"
          class="hidden-file-input"
          type="file"
          accept=".md,text/markdown"
          @change="handleStyleProfileImportFile"
        />
        <ui-button
          v-if="styles.length"
          secondary
          :loading="isImportingStyleProfile"
          @click="triggerStyleProfileImport"
        >
          <template #icon
            ><ui-icon><Upload /></ui-icon
          ></template>
          {{ t('views.style.common.importProfile') }}
        </ui-button>
        <ui-button
          v-if="styles.length"
          type="primary"
          :disabled="hasRunningAnalysis"
          @click="openCreateModal"
        >
          <template #icon
            ><ui-icon><Plus /></ui-icon
          ></template>
          {{ hasRunningAnalysis ? t('views.common.analyzing') : t('views.style.desktop.createStyle') }}
        </ui-button>
        <ui-button quaternary circle :aria-label="t('views.common.reload')" @click="loadStyles">
          <template #icon
            ><ui-icon><RefreshCw /></ui-icon
          ></template>
        </ui-button>
      </div>
    </div>

    <!-- Main Content: Grid Layout -->
    <div class="style-content" :class="{ fresh: !styles.length }">
      <div v-if="isLoadingList" class="loading-state">
        <ui-spin size="large" :description="t('views.style.desktop.loadingStyles')" />
      </div>

      <StyleStart
        v-else-if="styles.length === 0"
        :analyzing="hasRunningAnalysis"
        :importing="isImportingStyleProfile"
        @create="openCreateModal"
        @import="triggerStyleProfileImport"
      />

      <div v-else class="style-grid">
        <div v-for="style in styles" :key="style.style_id" class="style-card">
          <button type="button" class="card-preview" @click="openStyleDetails(style)">
            <PaperMotif name="style" />
            <span>{{ style.style_name }}</span>
          </button>
          <div class="card-body">
            <div class="card-actions">
              <ui-button
                v-if="projectStore.currentProject"
                size="small"
                secondary
                :type="isStyleAppliedToCurrentProject(style) ? 'success' : 'primary'"
                :disabled="isApplying"
                :loading="isApplying && applyingStyleId === style.style_id"
                @click.stop="handleApplyToProject(style)"
              >
                {{
                  isStyleAppliedToCurrentProject(style)
                    ? t('views.style.common.applied')
                    : t('views.style.desktop.applyToProject')
                }}
              </ui-button>
              <ui-button
                size="small"
                quaternary
                circle
                :title="t('views.style.common.exportProfile')"
                @click.stop="handleExportStyle(style)"
              >
                <template #icon
                  ><ui-icon><Download /></ui-icon
                ></template>
              </ui-button>
              <ui-popconfirm @positive-click="handleDelete(style)">
                <template #trigger>
                  <ui-button
                    size="small"
                    quaternary
                    circle
                    type="error"
                    :aria-label="t('common.delete')"
                    @click.stop
                  >
                    <template #icon
                      ><ui-icon><Trash /></ui-icon
                    ></template>
                  </ui-button>
                </template>
                {{ t('views.style.desktop.confirmDeleteStyle') }}
              </ui-popconfirm>
            </div>
          </div>
        </div>
      </div>

      <div class="runtime-panel">
        <ui-collapse class="runtime-collapse">
          <ui-collapse-item :title="t('views.style.desktop.runtimeBindings')" name="runtime-bindings">
            <BindingEditor />
          </ui-collapse-item>
        </ui-collapse>
      </div>
    </div>

    <!-- Create Modal -->
    <ui-modal
      v-model:show="showCreateModal"
      preset="card"
      :title="t('views.style.desktop.createStyleModalTitle')"
      style="width: 560px"
      :bordered="false"
    >
      <div class="create-modal-content">
        <div class="form-group">
          <label for="style-name">{{ t('views.style.desktop.styleNameLabel') }}</label>
          <ui-input
            id="style-name"
            v-model:value="newStyleName"
            :placeholder="t('views.style.desktop.styleNamePlaceholder')"
            size="large"
          />
        </div>
        <div>
          <DocumentImportPicker
            usage="style_analysis"
            variant="desktop"
            :title="t('views.style.desktop.uploadText')"
            :subtitle="t('views.style.desktop.uploadSub')"
            @select="handleImportedFile"
            @invalid="handleInvalidImportedFile"
          />
        </div>
      </div>
    </ui-modal>

    <!-- Details Drawer -->
    <ui-drawer v-model:show="showDetailsDrawer" :width="600" placement="right">
      <ui-drawer-content :title="selectedStyleName" closable>
        <!-- @vue-ignore -->
        <template #header-extra>
          <div class="drawer-header-actions">
            <ui-button secondary size="small" @click="handleExportStyle(selectedStyle)">
              <template #icon
                ><ui-icon><Download /></ui-icon
              ></template>
              {{ t('views.style.common.exportProfile') }}
            </ui-button>
          </div>
        </template>

        <div v-if="isLoadingProfile" class="loading-profile">
          <ui-spin size="medium" :description="t('views.style.desktop.loadingReport')" />
        </div>

        <div v-else-if="currentProfile" class="profile-content">
          <div class="profile-markdown" v-html="profileMarkdown"></div>
        </div>
      </ui-drawer-content>
    </ui-drawer>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue';
import { useI18n } from 'vue-i18n';
import {
  UiIcon,
  UiSpin,
  UiButton,
  UiInput,
  UiPopconfirm,
  UiModal,
  UiDrawer,
  UiDrawerContent,
  UiCollapse,
  UiCollapseItem,
} from '@/components/controls';
import DocumentImportPicker from '../../components/import/DocumentImportPicker.vue';
import StyleStart from './StyleStart.vue';
import PaperMotif from '@/components/share/PaperMotif.vue';
import { Download, Plus, RefreshCw, Trash, Upload } from '@lucide/vue';
import AiSettingsPanel from '../../components/lorebook/AiSettingsPanel.vue';
import BindingEditor from '../../components/lorebook/BindingEditor.vue';
import GlobalLoading from '../../components/share/GlobalLoading.vue';
import OnboardingHelpButton from '../../onboarding/components/OnboardingHelpButton.vue';
import { useStyleLogic } from '../../composables/useStyleLogic';
import { renderStyleMarkdown } from '../../utils/styleMarkdown';

const { t } = useI18n();

const {
  styles,
  isLoadingList,
  isImportingStyleProfile,
  styleProfileImportInput,
  showCreateModal,
  showDetailsDrawer,
  selectedStyle,
  selectedStyleName,
  currentProfile,
  isLoadingProfile,
  newStyleName,
  isApplying,
  applyingStyleId,
  hasRunningAnalysis,
  isStyleAppliedToCurrentProject,
  loadStyles,
  openCreateModal,
  openStyleDetails,
  handleDelete,
  handleExportStyle,
  triggerStyleProfileImport,
  handleStyleProfileImportFile,
  handleApplyToProject,
  handleImportedFile,
  handleInvalidImportedFile,
  projectStore,
} = useStyleLogic();

/**
 * 把 currentProfile(Markdown 字符串)渲染成 HTML。
 */
const profileMarkdown = computed(() => {
  if (!currentProfile.value) return '';
  return renderStyleMarkdown(currentProfile.value);
});
</script>

<style scoped>
.view-container {
  height: 100%;
  width: 100%;
  min-width: 0;
  display: flex;
  flex-direction: column;
  background: var(--bg-color);
}

.header-right,
.card-actions,
.drawer-header-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
.hidden-file-input {
  display: none;
}
.style-content {
  flex: 1;
  width: 100%;
  overflow: auto;
  padding: clamp(24px, 5vh, 64px) 5%;
}
.style-content.fresh {
  padding-top: clamp(20px, 10vh, 110px);
}
.style-content > * {
  max-width: 1040px;
  margin-inline: auto;
}
.style-content.fresh > * {
  max-width: 800px;
}
.runtime-panel {
  margin-block: 28px 12px;
  color: var(--spark-text-muted);
}
.style-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 440px), 1fr));
  column-gap: 40px;
}
.style-card {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  padding: 14px 4px;
  border-bottom: 1px solid var(--rule);
}
.card-preview {
  display: flex;
  flex: 1 1 180px;
  min-width: 0;
  align-items: center;
  gap: 14px;
  text-align: start;
  font-size: 18px;
  color: var(--ink);
  overflow-wrap: anywhere;
}
.card-preview svg {
  width: 44px;
  flex: none;
  transition: rotate 0.3s var(--ease-paper);
}
.card-preview:hover {
  color: var(--spark-primary);
}
.card-preview:hover svg {
  rotate: -8deg;
}
.card-body {
  margin-left: auto;
}

.create-modal-content {
  padding: 12px 0;
}

.form-group {
  margin-bottom: 24px;
}

.form-group label {
  display: block;
  margin-bottom: 8px;
  font-weight: 500;
  color: var(--text-color);
}

.profile-content {
  display: flex;
  flex-direction: column;
  gap: 20px;
  padding: 12px 0;
}

.profile-markdown {
  font-size: var(--spark-fs-base);
  color: var(--text-color);
  line-height: 1.7;
  padding: 0 4px;
}

.profile-markdown :deep(.style-md-h2),
.profile-markdown :deep(.style-md-h3) {
  margin: 24px 0 12px;
  padding-bottom: 6px;
  border-bottom: 1px solid var(--border-color);
  font-weight: 600;
  color: var(--primary-color);
}

.profile-markdown :deep(.style-md-h2) {
  font-size: 1.15rem;
}

.profile-markdown :deep(.style-md-h3) {
  font-size: 1.05rem;
  color: var(--text-color);
  border-bottom-style: dashed;
  opacity: 0.95;
}

.profile-markdown :deep(.style-md-p) {
  margin: 8px 0;
  color: var(--text-color);
}

.profile-markdown :deep(.style-md-ul) {
  margin: 8px 0;
  padding-left: 22px;
  list-style: disc;
}

.profile-markdown :deep(.style-md-li) {
  margin-bottom: 4px;
  color: var(--text-color);
}

.profile-markdown :deep(.style-md-hr) {
  margin: 20px 0;
  border: none;
  border-top: 1px dashed var(--border-color);
}

.profile-markdown :deep(strong) {
  color: var(--primary-color);
  font-weight: 600;
}

.loading-state,
.loading-profile {
  display: flex;
  justify-content: center;
  padding: 60px;
}
</style>
