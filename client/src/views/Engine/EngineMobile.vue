<template>
  <div class="engine-mobile">
    <div class="mobile-section">
      <h3 class="section-title">
        <ui-icon :component="Gamepad2" />
        {{ t('views.engine.mobile.title') }}
      </h3>
      <p class="section-desc">{{ t('views.engine.mobile.subtitle') }}</p>
    </div>
    
    <!-- Agent 模型配置 -->
    <div class="prompt-guide">{{ t('views.engine.mobile.promptGuide') }}</div>
    <AgentModelCard />
    <div class="mobile-agent-tools">
      <AgentSkillManager />
      <MCPConnectCard />
    </div>
    
    <!-- 状态展示 -->
    <div class="status-section">
      <h4 class="status-title">{{ t('views.engine.mobile.connectionStatus') }}</h4>
      <div class="status-list">
        <div class="status-item">
          <span class="status-label">{{ t('views.engine.mobile.agentService') }}</span>
          <SparkTag type="success" size="small">{{ t('views.engine.mobile.running') }}</SparkTag>
        </div>
        <div class="status-item">
          <span class="status-label">{{ t('views.engine.mobile.configuredFunctions') }}</span>
          <span class="status-value">{{ t('views.engine.mobile.configuredFunctionsValue', { count: bindingCount }) }}</span>
        </div>
      </div>
    </div>

        <!-- 桌面端引导 -->
    <div class="desktop-cta">
      <div class="cta-left">
        <ui-icon :component="Monitor" size="24" class="cta-icon-small" />
        <div class="cta-text">
          <h4>{{ t('views.engine.mobile.desktopTitle') }}</h4>
          <p>{{ t('views.engine.mobile.desktopDescription') }}</p>
        </div>
      </div>
      <ui-button size="small" type="primary" ghost @click="copyDesktopUrl">
        {{ t('views.engine.mobile.copyLink') }}
      </ui-button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue';
import { UiIcon, UiButton, useMessage } from '@/components/controls';
import { useI18n } from 'vue-i18n';
import SparkTag from '../../components/share/SparkTag.vue';
import { Gamepad2, Monitor } from '@lucide/vue';
import AgentModelCard from '../../components/settings/AgentModelCard.vue';
import AgentSkillManager from '../../components/settings/AgentSkillManager.vue';
import MCPConnectCard from '../../components/settings/MCPConnectCard.vue';

const { t } = useI18n();
const message = useMessage();

// 模拟状态数据
const bindingCount = ref(0);

function copyDesktopUrl() {
  const url = window.location.origin + window.location.pathname;
  navigator.clipboard.writeText(url).then(() => {
    message.success(t('views.engine.mobile.copySuccess'));
  }).catch(() => {
    message.error(t('views.common.copyFailed'));
  });
}
</script>

<style scoped>
.engine-mobile {
  padding: 0 4px;
  min-height: 0;
}

.mobile-section {
  margin-bottom: 12px;
}

.section-title {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: var(--spark-fs-md);
  font-weight: 600;
  color: var(--spark-primary);
  margin: 0 0 8px 0;
}

.section-desc {
  font-size: var(--spark-fs-sm);
  color: var(--spark-text-muted);
  margin: 0;
}

.prompt-guide {
  margin-bottom: 12px;
  padding: 10px 12px;
  color: var(--spark-text-muted);
  font-size: var(--spark-fs-xs);
  line-height: 1.5;
  background: color-mix(in srgb, var(--spark-primary-container), transparent 35%);
  border: 1px solid color-mix(in srgb, var(--spark-primary), transparent 72%);
  border-radius: 8px;
}

.mobile-agent-tools {
  display: flex;
  flex-direction: column;
  gap: 12px;
  margin: 12px 0 18px;
}

.feature-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 12px;
  margin-bottom: 24px;
}

.feature-card {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10px;
  padding: 20px 12px;
  background: var(--spark-panel-bg);
  border: 1px solid var(--spark-border);
  border-radius: 12px;
  text-align: center;
}

.feature-icon {
  width: 48px;
  height: 48px;
  border-radius: 12px;
  background: linear-gradient(135deg, 
    rgba(var(--spark-primary-rgb), 0.15),
    rgba(var(--spark-primary-rgb), 0.08)
  );
  color: var(--spark-primary);
  display: flex;
  align-items: center;
  justify-content: center;
}

.feature-title {
  font-size: var(--spark-fs-base);
  font-weight: 600;
  color: var(--spark-text);
}

.feature-desc {
  font-size: var(--spark-fs-xs);
  color: var(--spark-text-muted);
  margin-top: 2px;
}

.status-section {
  margin-bottom: 18px;
}

.status-title {
  font-size: var(--spark-fs-sm);
  font-weight: 500;
  color: var(--spark-text-muted);
  margin: 0 0 12px 0;
  text-transform: uppercase;
  letter-spacing: 0.5px;
}

.status-list {
  background: var(--spark-panel-bg);
  border: 1px solid var(--spark-border);
  border-radius: 10px;
  overflow: hidden;
}

.status-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 14px;
  border-bottom: 1px solid var(--spark-border);
}

.status-item:last-child {
  border-bottom: none;
}

.status-label {
  font-size: var(--spark-fs-base);
  color: var(--spark-text);
}

.status-value {
  font-size: var(--spark-fs-base);
  font-weight: 500;
  color: var(--spark-primary);
}

.desktop-cta {
  display: flex;
  flex-direction: row;
  align-items: center;
  justify-content: space-between;
  padding: 12px 16px;
  background: rgba(var(--spark-primary-rgb), 0.05);
  border: 1px dashed rgba(var(--spark-primary-rgb), 0.3);
  border-radius: 12px;
  margin-top: 10px;
  gap: 12px;
}

.cta-left {
  display: flex;
  align-items: center;
  gap: 12px;
}

.cta-icon-small {
  color: var(--spark-primary);
}

.cta-text h4 {
  margin: 0 0 2px 0;
  font-size: var(--spark-fs-sm);
  font-weight: 600;
  color: var(--spark-text);
}

.cta-text p {
  margin: 0;
  font-size: var(--spark-fs-2xs);
  color: var(--spark-text-muted);
}

.desktop-cta :deep(.ui-button) {
  flex: 0 0 auto;
}

@media (max-width: 420px) {
  .desktop-cta {
    align-items: stretch;
  }

  .cta-left {
    min-width: 0;
  }

  .desktop-cta :deep(.ui-button) {
    width: 96px;
  }
}
</style>
