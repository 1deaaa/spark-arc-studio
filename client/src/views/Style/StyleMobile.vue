<template>
  <div class="mobile-style-view">
    <GlobalLoading scope="style" />
    <input
      ref="styleProfileImportInput"
      class="hidden-file-input"
      type="file"
      accept=".md,text/markdown"
      @change="handleStyleProfileImportFile"
    />
    <div class="mobile-header">
      <ui-button circle quaternary size="small" :aria-label="t('views.common.reload')" @click="loadStyles">
        <template #icon
          ><ui-icon><RefreshCw /></ui-icon
        ></template>
      </ui-button>
    </div>

    <!-- Content -->
    <div class="style-list-mobile">
      <ui-spin v-if="isLoadingList" />
      <StyleStart
        v-else-if="styles.length === 0"
        :analyzing="hasRunningAnalysis"
        :importing="isImportingStyleProfile"
        @create="openCreateModal"
        @import="triggerStyleProfileImport"
      />
      <div
        v-else
        v-for="style in styles"
        :key="style.style_id"
        class="mobile-style-item"
        @click="openStyleDetails(style)"
      >
        <PaperMotif name="style" class="style-indicator" />
        <div class="style-info">
          <span class="style-name">{{ style.style_name }}</span>
        </div>
        <div class="mobile-style-actions">
          <ui-button
            v-if="projectStore.currentProject"
            size="tiny"
            secondary
            :type="isStyleAppliedToCurrentProject(style) ? 'success' : 'primary'"
            :disabled="isApplying"
            :loading="isApplying && applyingStyleId === style.style_id"
            @click.stop="handleApplyToProject(style)"
          >
            {{
              isStyleAppliedToCurrentProject(style)
                ? t('views.style.common.applied')
                : t('views.style.common.apply')
            }}
          </ui-button>
          <ui-button
            size="tiny"
            quaternary
            circle
            :title="t('views.style.common.exportProfile')"
            @click.stop="handleExportStyle(style)"
          >
            <template #icon
              ><ui-icon><Download /></ui-icon
            ></template>
          </ui-button>
        </div>
        <ui-icon class="chevron"><ChevronRight /></ui-icon>
      </div>
      <details v-if="projectStore.currentProject" class="runtime">
        <summary>{{ t('views.style.desktop.runtimeBindings') }}</summary>
        <BindingEditor />
      </details>
    </div>

    <div v-if="styles.length" class="mobile-footer-actions m-action-bar">
      <ui-button secondary :loading="isImportingStyleProfile" @click="triggerStyleProfileImport">
        <template #icon
          ><ui-icon><Upload /></ui-icon
        ></template>
        {{ t('views.style.common.importProfile') }}
      </ui-button>
      <ui-button type="primary" :disabled="hasRunningAnalysis" @click="openCreateModal">
        <template #icon
          ><ui-icon><Plus /></ui-icon
        ></template>
        {{ hasRunningAnalysis ? t('views.common.analyzing') : t('views.common.create') }}
      </ui-button>
    </div>

    <!-- Details Sidebar (using full screen for mobile or adjusted drawer) -->
    <ui-drawer v-model:show="showDetailsDrawer" width="100%" placement="right">
      <ui-drawer-content :title="selectedStyleName" closable>
        <!-- @vue-ignore -->
        <template #header-extra>
          <div class="mobile-drawer-actions">
            <ui-button secondary size="small" @click="handleExportStyle(selectedStyle)">
              <template #icon
                ><ui-icon><Download /></ui-icon
              ></template>
              {{ t('views.style.common.exportProfile') }}
            </ui-button>
          </div>
        </template>

        <div v-if="isLoadingProfile" class="loading-state">
          <ui-spin size="medium" />
        </div>

        <div v-else-if="currentProfile" class="mobile-profile-content">
          <div class="mobile-profile-markdown" v-html="profileMarkdown"></div>
        </div>
      </ui-drawer-content>
    </ui-drawer>

    <!-- Simple Create Modal for Mobile -->
    <ui-modal
      v-model:show="showCreateModal"
      preset="card"
      :title="t('views.style.mobile.createStyle')"
      style="width: 90vw"
    >
      <div class="mobile-form">
        <ui-form-item :label="t('views.style.desktop.styleNameLabel')">
          <ui-input v-model:value="newStyleName" :placeholder="t('views.style.mobile.styleName')" />
        </ui-form-item>

        <div class="mobile-upload-zone">
          <DocumentImportPicker
            usage="style_analysis"
            variant="mobile"
            :icon-size="32"
            :title="t('views.style.mobile.selectFile')"
            :subtitle="t('views.style.mobile.uploadHint')"
            @select="handleImportedFile"
            @invalid="handleInvalidImportedFile"
          />
        </div>
      </div>
    </ui-modal>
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
  UiDrawer,
  UiDrawerContent,
  UiModal,
  UiFormItem,
} from '@/components/controls';
import DocumentImportPicker from '../../components/import/DocumentImportPicker.vue';
import PaperMotif from '@/components/share/PaperMotif.vue';
import BindingEditor from '@/components/lorebook/BindingEditor.vue';
import StyleStart from './StyleStart.vue';
import { ChevronRight, Download, Plus, RefreshCw, Upload } from '@lucide/vue';
import GlobalLoading from '../../components/share/GlobalLoading.vue';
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
  handleExportStyle,
  triggerStyleProfileImport,
  handleStyleProfileImportFile,
  loadStyles,
  openCreateModal,
  openStyleDetails,
  handleApplyToProject,
  handleImportedFile,
  handleInvalidImportedFile,
  projectStore,
} = useStyleLogic();

const profileMarkdown = computed(() => {
  if (!currentProfile.value) return '';
  return renderStyleMarkdown(currentProfile.value);
});
</script>

<style scoped>
.mobile-style-view {
  height: 100%;
  display: flex;
  flex-direction: column;
  padding: 0 4px;
  gap: 10px;
  background: transparent;
  min-height: 0;
}

/* ============ Markdown 风格档案渲染样式(移动端) ============ */
.mobile-profile-markdown {
  font-size: 14px;
  color: var(--text-color);
  line-height: 1.65;
  padding: 4px 6px;
}

.mobile-profile-markdown :deep(.style-md-h2),
.mobile-profile-markdown :deep(.style-md-h3) {
  margin: 18px 0 8px;
  padding-bottom: 4px;
  border-bottom: 1px solid var(--border-color);
  font-weight: 600;
  color: var(--primary-color);
}

.mobile-profile-markdown :deep(.style-md-h2) {
  font-size: 1.05rem;
}

.mobile-profile-markdown :deep(.style-md-h3) {
  font-size: 0.98rem;
  color: var(--text-color);
  border-bottom-style: dashed;
  opacity: 0.95;
}

.mobile-profile-markdown :deep(.style-md-p) {
  margin: 6px 0;
}

.mobile-profile-markdown :deep(.style-md-ul) {
  margin: 6px 0;
  padding-left: 20px;
  list-style: disc;
}

.mobile-profile-markdown :deep(.style-md-li) {
  margin-bottom: 4px;
}

.mobile-profile-markdown :deep(.style-md-hr) {
  margin: 14px 0;
  border: none;
  border-top: 1px dashed var(--border-color);
}

.mobile-profile-markdown :deep(strong) {
  color: var(--primary-color);
  font-weight: 600;
}

.hidden-file-input {
  display: none;
}

.mobile-header {
  display: flex;
  justify-content: flex-end;
  align-items: center;
  gap: 10px;
  min-height: 34px;
}

.runtime { flex:none; min-width:0; }
.runtime summary { cursor:pointer; padding:12px 0; color:var(--spark-text-muted); }
.style-list-mobile {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.mobile-style-item {
  border-bottom: 1px solid var(--rule);
  padding: 12px;
  display: flex;
  align-items: center;
  gap: 12px;
}

.style-indicator {
  width: 48px;
  height: 48px;
  border-radius: 8px;
  flex-shrink: 0;
}

.style-info {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
}

.style-name {
  font-weight: 600;
  color: var(--spark-text-bright);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.style-sub {
  font-size: var(--spark-fs-xs);
  color: var(--spark-text-muted);
}

.chevron {
  color: var(--spark-text-muted);
  flex-shrink: 0;
}

.mobile-style-actions,
.mobile-drawer-actions {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-shrink: 0;
  flex-wrap: wrap;
}

.mobile-footer-actions {
  padding-bottom: 24px;
  display: flex;
  gap: 8px;
}

.mobile-footer-actions :deep(.ui-button) {
  flex: 1;
  min-width: 0;
}

.mobile-profile-content {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.mobile-upload-hint {
  font-size: var(--spark-fs-xs);
  color: var(--spark-text-muted);
  text-align: center;
  padding: 12px 0;
}

.mobile-upload-zone {
  border: 2px dashed var(--spark-border);
  border-radius: 12px;
  padding: 24px;
  text-align: center;
  background: var(--spark-panel-bg);
  color: var(--spark-text-muted);
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
}

.mobile-upload-zone p {
  margin: 0;
  font-size: var(--spark-fs-sm);
}

/* 任务浮层（屏幕居中） */
</style>
