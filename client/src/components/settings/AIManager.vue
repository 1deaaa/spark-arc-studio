<template>
  <div class="model-desk">
    <div class="ai-manager">
      <div class="section-header">
        <div class="header-title-group">
          <h3>{{ t('components.aiManager.title') }}</h3>
          <ui-tooltip trigger="manual" placement="top" :show="showHeaderHint" :show-arrow="true">
            <template #trigger>
              <ui-icon
                class="info-icon"
                @mouseenter="onHeaderHintEnter"
                @mouseleave="onHeaderHintLeave"
                @click.stop="toggleHeaderHint"
              >
                <Info />
              </ui-icon>
            </template>
            {{ t('components.aiManager.adminHint') }}
          </ui-tooltip>
        </div>
        <div class="header-billing-switch">
          <ui-tooltip trigger="hover" placement="top">
            <template #trigger>
              <div class="status-icon-wrapper" :class="{ active: systemConfig.billing_enabled }">
                <SparkIcon :size="16" color="auto" />
                {{ t('paper.billing') }}
                <span class="status-text">
                  {{
                    systemConfig.billing_enabled
                      ? t('components.aiManager.status.billingOn')
                      : t('components.aiManager.status.billingOff')
                  }}
                </span>
                <ui-switch
                  v-if="isAdmin"
                  size="small"
                  :value="systemConfig.billing_enabled"
                  @click.stop
                  @update:value="toggleBillingEnabled"
                />
              </div>
            </template>
            <div class="status-tooltip">
              <div class="tooltip-title">
                {{
                  systemConfig.billing_enabled
                    ? t('components.aiManager.status.billingOnTitle')
                    : t('components.aiManager.status.billingOffTitle')
                }}
              </div>
              <div class="tooltip-desc">
                {{
                  systemConfig.billing_enabled
                    ? t('components.aiManager.status.billingOnDesc')
                    : t('components.aiManager.status.billingOffDesc')
                }}
              </div>
            </div>
          </ui-tooltip>
        </div>
      </div>
      <div class="status-bar">
        <div class="status-item">
          <ui-tooltip trigger="hover" placement="top">
            <template #trigger>
              <div class="status-icon-wrapper" :class="{ active: systemConfig.llm_auto_key }">
                <ui-icon size="16">
                  <Server v-if="systemConfig.llm_auto_key" />
                  <User v-else />
                </ui-icon>
                <span class="status-text">
                  {{
                    systemConfig.llm_auto_key
                      ? t('components.aiManager.status.managed')
                      : t('components.aiManager.status.selfManaged')
                  }}
                </span>
              </div>
            </template>
            <div class="status-tooltip">
              <div class="tooltip-title">
                {{
                  systemConfig.llm_auto_key
                    ? t('components.aiManager.status.managedInference')
                    : t('components.aiManager.status.selfKeyTitle')
                }}
              </div>
              <div class="tooltip-desc">
                {{
                  systemConfig.llm_auto_key
                    ? t('components.aiManager.status.managedInferenceDesc')
                    : t('components.aiManager.status.selfKeyDesc')
                }}
              </div>
            </div>
          </ui-tooltip>
        </div>

        <div class="status-item">
          <ui-tooltip trigger="hover" placement="top">
            <template #trigger>
              <div
                class="status-icon-wrapper"
                :class="{ warning: systemConfig.use_sys_llm_config, free: !systemConfig.use_sys_llm_config }"
              >
                <ui-icon size="16">
                  <Lock v-if="systemConfig.use_sys_llm_config" />
                  <Unlock v-else />
                </ui-icon>
                <span class="status-text">
                  {{
                    systemConfig.use_sys_llm_config
                      ? t('components.aiManager.status.locked')
                      : t('components.aiManager.status.freeMode')
                  }}
                </span>
              </div>
            </template>
            <div class="status-tooltip">
              <div class="tooltip-title">
                {{
                  systemConfig.use_sys_llm_config
                    ? t('components.aiManager.status.lockedTitle')
                    : t('components.aiManager.status.freeModeTitle')
                }}
              </div>
              <div class="tooltip-desc">
                {{
                  systemConfig.use_sys_llm_config
                    ? t('components.aiManager.status.lockedDesc')
                    : t('components.aiManager.status.freeModeDesc')
                }}
              </div>
            </div>
          </ui-tooltip>
        </div>

        <div class="status-actions">
          <ui-tooltip v-if="isAdmin" trigger="hover">
            <template #trigger>
              <ui-button
                size="small"
                quaternary
                class="icon-btn"
                :aria-label="t('components.aiManager.actions.exportDownloadHint')"
                @click="downloadSysConfig"
              >
                <template #icon
                  ><ui-icon><Download /></ui-icon
                ></template>
              </ui-button>
            </template>
            {{ t('components.aiManager.actions.exportDownloadHint') }}
          </ui-tooltip>
          <ui-tooltip v-if="isAdmin" trigger="hover">
            <template #trigger>
              <ui-button
                size="small"
                quaternary
                class="icon-btn"
                :aria-label="t('components.aiManager.actions.importConfigHint')"
                @click="openImportYaml"
              >
                <template #icon
                  ><ui-icon><Upload /></ui-icon
                ></template>
              </ui-button>
            </template>
            {{ t('components.aiManager.actions.importConfigHint') }}
          </ui-tooltip>
          <input
            ref="importYamlInput"
            type="file"
            accept=".yaml,.yml,.matchbox"
            style="display: none"
            @change="handleImportYamlSelected"
          />

          <ui-button
            size="small"
            type="primary"
            :disabled="systemConfig.use_sys_llm_config && !isAdmin"
            :title="
              systemConfig.use_sys_llm_config && !isAdmin
                ? t('components.aiManager.actions.addPlatformDisabledHint')
                : undefined
            "
            @click="showAddPlatformModal = true"
          >
            <template #icon
              ><ui-icon><Plus /></ui-icon></template
            >{{ t('components.aiManager.actions.addPlatform') }}
          </ui-button>
        </div>
      </div>

      <div v-if="loading" class="loading-state">
        <SparkLoaderAnimation />
      </div>

      <div v-else-if="selectedPlatform" class="model-directory">
        <aside class="platform-index">
          <h4>
            <PaperMotif name="engine" />{{ t('paper.platforms') }} <small>{{ platforms.length }}</small>
          </h4>
          <div ref="platformList" class="platform-list" v-sortable="{ disabled: !isAdmin, onEnd: onPlatformSortEnd }">
            <div
              v-for="item in platforms"
              :key="item.platform_id"
              :data-id="item.platform_id"
              class="index-entry"
              :class="{ current: item === selectedPlatform }"
            >
              <ui-icon v-if="isAdmin" class="drag-handle" :title="t('components.aiManager.tooltips.dragSort')"
                ><Menu
              /></ui-icon>
              <button
                type="button"
                :aria-pressed="item === selectedPlatform"
                @click="expandedNames = [item.platform_id]"
              >
                <span>{{ item.name }}</span>
                <small :title="t('paper.modelCount', { count: item.models?.length || 0 })">{{
                  item.models?.length || 0
                }}</small>
              </button>
            </div>
          </div>
        </aside>
        <section class="model-sheet" :key="selectedPlatform.platform_id">
          <header class="platform-row">
            <div class="platform-left">
              <ui-tooltip
                v-if="editingPlatformId !== selectedPlatform.platform_id"
                trigger="hover"
                :disabled="!(!selectedPlatform.is_sys || isAdmin)"
              >
                <template #trigger>
                  <span
                    class="platform-name"
                    :class="{ 'can-edit': !selectedPlatform.is_sys || isAdmin }"
                    @click="(!selectedPlatform.is_sys || isAdmin) && startEditPlatformName(selectedPlatform)"
                    >{{ selectedPlatform.name }}</span
                  >
                </template>
                {{ t('components.aiManager.tooltips.clickToEditDisplayName') }}
              </ui-tooltip>
              <ui-input
                v-else
                v-model:value="editingPlatformNameValue"
                size="small"
                class="inline-input"
                @blur="confirmEditPlatformName(selectedPlatform)"
                @keyup.enter="confirmEditPlatformName(selectedPlatform)"
                @keyup.esc="cancelEditPlatformName"
                ref="platformInlineInputRef"
                autofocus
              />
              <ui-tooltip v-if="selectedPlatform.is_sys" trigger="hover">
                <template #trigger>
                  <SparkTag size="small" :type="platKeyTagType(selectedPlatform)">{{
                    t('components.aiManager.tags.system')
                  }}</SparkTag>
                </template>
                <div style="max-width: 220px">
                  <div>{{ t('components.aiManager.tooltips.systemPlatformReadonly') }}</div>
                  <div style="margin-top: 6px; font-size: var(--spark-fs-xs); opacity: 0.85">
                    {{ platKeyTagTip(selectedPlatform) }}
                  </div>
                </div>
              </ui-tooltip>
              <SparkTag v-else-if="!selectedPlatform.is_sys" size="small" type="default">{{
                t('components.aiManager.tags.custom')
              }}</SparkTag>
              <ui-tooltip v-if="selectedPlatform.is_sys" trigger="hover">
                <template #trigger>
                  <SparkTag
                    class="platform-credit-tag"
                    size="small"
                    :type="platformCreditTagType(selectedPlatform)"
                  >
                    {{ platformCreditText(selectedPlatform) }}<SparkIcon />
                  </SparkTag>
                </template>
                {{ platformCreditTagTitle(selectedPlatform) }}
              </ui-tooltip>
            </div>
            <div class="platform-actions" @click.stop>
              <ui-tooltip trigger="hover">
                <template #trigger>
                  <ui-button
                    size="tiny"
                    quaternary
                    class="icon-btn"
                    :aria-label="t('components.aiManager.actions.editPlatform')"
                    @click="openEditPlatformModal(selectedPlatform)"
                  >
                    <template #icon
                      ><ui-icon><SquarePen /></ui-icon
                    ></template>
                  </ui-button>
                </template>
                {{ t('components.aiManager.actions.editPlatform') }}
              </ui-tooltip>
              <ui-tooltip v-if="!selectedPlatform.is_sys || isAdmin" trigger="hover">
                <template #trigger>
                  <ui-button
                    size="tiny"
                    quaternary
                    class="icon-btn danger"
                    :aria-label="t('components.aiManager.actions.deletePlatform')"
                    @click="confirmDeletePlatform(selectedPlatform)"
                  >
                    <template #icon
                      ><ui-icon><Trash /></ui-icon
                    ></template>
                  </ui-button>
                </template>
                {{ t('components.aiManager.actions.deletePlatform') }}
              </ui-tooltip>
              <ui-tooltip v-if="!selectedPlatform.is_sys || isAdmin" trigger="hover">
                <template #trigger>
                  <ui-button size="small" type="primary" @click="openAddModelModal(selectedPlatform)">
                    <template #icon
                      ><ui-icon><Plus /></ui-icon
                    ></template>
                    {{ t('components.aiManager.actions.addModel') }}
                  </ui-button>
                </template>
                {{ t('components.aiManager.actions.addModel') }}
              </ui-tooltip>
            </div>
          </header>
          <div class="model-tools">
            <span>{{ t('paper.modelCount', { count: filteredModels.length }) }}</span>
            <ui-input
              v-if="selectedPlatform.models?.length || modelQuery"
              v-model:value="modelQuery"
              clearable
              size="small"
              :aria-label="t('paper.modelsFilter')"
              :placeholder="t('paper.modelsFilter')"
            >
              <template #prefix><Search :size="15" /></template>
            </ui-input>
          </div>
          <div
            v-if="filteredModels.length"
            class="model-list"
            v-sortable="{
              disabled: !isAdmin || !selectedPlatform.is_sys || !!modelQuery.trim(),
              onEnd: (evt) => onModelSortEnd(evt, selectedPlatform),
            }"
          >
            <div
              class="model-row"
              v-for="model in filteredModels"
              :key="model.model_id"
              :data-id="model.model_id"
            >
              <div class="model-info">
                <!-- 管理员模型拖拽手柄 -->
                <ui-tooltip v-if="isAdmin && selectedPlatform.is_sys && !modelQuery.trim()" trigger="hover">
                  <template #trigger>
                    <ui-icon class="drag-handle drag-handle-sm" @mousedown.stop>
                      <Menu />
                    </ui-icon>
                  </template>
                  {{ t('components.aiManager.tooltips.dragSort') }}
                </ui-tooltip>
                <div class="model-identity">
                  <!-- 可编辑的模型显示名称 -->
                  <ui-tooltip
                    v-if="editingDisplayNameModelId !== model.model_id"
                    trigger="hover"
                    :disabled="!(!selectedPlatform.is_sys || isAdmin)"
                  >
                    <template #trigger>
                      <span
                        class="model-display-name editable-name"
                        :class="{ 'can-edit': !selectedPlatform.is_sys || isAdmin }"
                        @click="
                          (!selectedPlatform.is_sys || isAdmin) &&
                          startEditDisplayName(selectedPlatform, model)
                        "
                        >{{ model.display_name || model.model_name }}</span
                      >
                    </template>
                    {{ t('components.aiManager.tooltips.clickToEditDisplayName') }}
                  </ui-tooltip>
                  <ui-input
                    v-else
                    v-model:value="editingDisplayNameValue"
                    size="small"
                    class="inline-input"
                    @blur="confirmEditDisplayName(selectedPlatform, model)"
                    @keyup.enter="confirmEditDisplayName(selectedPlatform, model)"
                    @keyup.esc="cancelEditDisplayName"
                    ref="inlineInputRef"
                    autofocus
                  />

                  <small v-if="model.display_name && model.display_name !== model.model_name">{{
                    model.model_name
                  }}</small>
                </div>
                <span class="model-kind">{{ modelTypeLabel(model) }}</span>
                <ui-tooltip v-if="model.extra_body" trigger="hover">
                  <template #trigger>
                    <SparkTag size="small" type="primary">{{
                      t('components.aiManager.badges.extraBodyBadge')
                    }}</SparkTag>
                  </template>
                  {{ t('components.aiManager.badges.extraBodyTooltip') }}
                </ui-tooltip>
                <ui-tooltip v-if="selectedPlatform.is_sys && isTextModel(model)" trigger="hover">
                  <template #trigger>
                    <SparkTag
                      class="model-credit-tag"
                      size="small"
                      :type="modelCreditTagMeta(selectedPlatform, model).type"
                      >{{ modelCreditTagMeta(selectedPlatform, model).text }}<SparkIcon
                    /></SparkTag>
                  </template>
                  {{ modelCreditTagMeta(selectedPlatform, model).title }}
                </ui-tooltip>
              </div>
              <div class="model-actions" @click.stop>
                <!-- 测速结果标签 - 正在测速时显示等待状态 -->
                <ui-tag
                  v-if="speedTestingModelIds.has(model.model_id) && !speedResults[model.model_id]?.speed"
                  :bordered="false"
                  type="warning"
                  size="small"
                  class="speed-tag testing"
                >
                  <template #icon>
                    <ui-spin size="small" stroke="currentColor" />
                  </template>
                  {{ t('components.aiManager.speed.waitingResponse') }}
                </ui-tag>

                <!-- 测速结果标签 - 有结果时显示，点击可关闭 -->
                <ui-tooltip v-else-if="speedResults[model.model_id]" trigger="hover">
                  <template #trigger>
                    <ui-tag
                      :bordered="false"
                      type="success"
                      size="small"
                      class="speed-tag"
                      :class="{ testing: speedTestingModelIds.has(model.model_id) }"
                      @click.stop="clearSpeedResult(model.model_id)"
                    >
                      <template #icon v-if="speedTestingModelIds.has(model.model_id)">
                        <ui-spin size="small" stroke="currentColor" />
                      </template>
                      {{ speedResults[model.model_id].speed.toFixed(1) }} token/s
                    </ui-tag>
                  </template>
                  <div style="text-align: left">
                    <div>
                      {{ t('components.aiManager.speed.avgSpeed') }}:
                      {{ speedResults[model.model_id].speed.toFixed(1) }} token/s
                    </div>
                    <div>
                      {{ t('components.aiManager.speed.firstTokenLatency') }}:
                      {{
                        speedResults[model.model_id].ftl
                          ? speedResults[model.model_id].ftl.toFixed(0) + 'ms'
                          : t('components.aiManager.speed.waiting')
                      }}
                      <span style="font-size: var(--spark-fs-3xs); opacity: 0.8"
                        >({{ t('components.aiManager.speed.withReasoning') }})</span
                      >
                    </div>
                  </div>
                </ui-tooltip>

                <!-- 测速按钮 -->
                <ui-tooltip v-if="isTextModel(model)" trigger="hover">
                  <template #trigger>
                    <ui-button
                      size="tiny"
                      quaternary
                      class="icon-btn"
                      :aria-label="t('components.aiManager.actions.speedTest')"
                      @click="speedTestModel(selectedPlatform, model)"
                      :loading="speedTestingModelIds.has(model.model_id)"
                      :disabled="testingModelId === model.model_id"
                    >
                      <template #icon
                        ><ui-icon><Activity /></ui-icon
                      ></template>
                    </ui-button>
                  </template>
                  {{ t('components.aiManager.actions.speedTest') }}
                </ui-tooltip>

                <!-- 测试按钮 -->
                <ui-tooltip v-if="isTextModel(model)" trigger="hover">
                  <template #trigger>
                    <ui-button
                      size="tiny"
                      quaternary
                      class="icon-btn"
                      :aria-label="t('components.aiManager.actions.testConnection')"
                      @click="testExistingModel(selectedPlatform, model)"
                      :loading="testingModelId === model.model_id"
                      :disabled="speedTestingModelIds.has(model.model_id)"
                    >
                      <template #icon
                        ><ui-icon><CircleCheck /></ui-icon
                      ></template>
                    </ui-button>
                  </template>
                  {{ t('components.aiManager.actions.testConnection') }}
                </ui-tooltip>
                <ui-tooltip v-if="isEmbeddingModel(model)" trigger="hover">
                  <template #trigger>
                    <ui-button
                      size="tiny"
                      quaternary
                      class="icon-btn"
                      :aria-label="t('components.aiManager.embedding.setDefault')"
                      @click="saveUserEmbeddingSelection(selectedPlatform.platform_id, model.model_id)"
                      :loading="embeddingSaving"
                      :disabled="
                        embeddingSelection.platform_id === selectedPlatform.platform_id &&
                        embeddingSelection.model_id === model.model_id
                      "
                    >
                      <template #icon
                        ><ui-icon><Zap /></ui-icon
                      ></template>
                    </ui-button>
                  </template>
                  {{ t('components.aiManager.embedding.setDefault') }}
                </ui-tooltip>
                <ui-tooltip v-if="isEmbeddingModel(model)" trigger="hover">
                  <template #trigger>
                    <ui-button
                      size="tiny"
                      quaternary
                      class="icon-btn"
                      :aria-label="t('components.aiManager.actions.testConnection')"
                      @click="testEmbeddingModel(selectedPlatform, model)"
                    >
                      <template #icon
                        ><ui-icon><CircleCheck /></ui-icon
                      ></template>
                    </ui-button>
                  </template>
                  {{ t('components.aiManager.actions.testConnection') }}
                </ui-tooltip>

                <!-- 编辑按钮 -->
                <ui-tooltip v-if="!selectedPlatform.is_sys || isAdmin" trigger="hover">
                  <template #trigger>
                    <ui-button
                      size="tiny"
                      quaternary
                      class="icon-btn"
                      :aria-label="t('components.aiManager.actions.editModel')"
                      @click="openEditModelModal(selectedPlatform, model)"
                    >
                      <template #icon
                        ><ui-icon><SquarePen /></ui-icon
                      ></template>
                    </ui-button>
                  </template>
                  {{ t('components.aiManager.actions.editModel') }}
                </ui-tooltip>

                <!-- 删除按钮 -->
                <ui-tooltip v-if="!selectedPlatform.is_sys || isAdmin" trigger="hover">
                  <template #trigger>
                    <ui-button
                      size="tiny"
                      quaternary
                      class="icon-btn danger"
                      :aria-label="t('components.aiManager.actions.deleteModel')"
                      @click="confirmDeleteModel(model, selectedPlatform)"
                    >
                      <template #icon
                        ><ui-icon><Trash /></ui-icon
                      ></template>
                    </ui-button>
                  </template>
                  {{ t('components.aiManager.actions.deleteModel') }}
                </ui-tooltip>
              </div>
            </div>
          </div>

          <p v-else class="models-empty">
            {{ t(modelQuery.trim() ? 'paper.modelsNone' : 'paper.modelsEmpty') }}
          </p>
        </section>
      </div>
      <ui-empty v-else :description="t('components.aiManager.empty.noPlatforms')" />

        <!-- 添加平台弹窗 -->
        <ui-modal v-model:show="showAddPlatformModal">
            <ui-card
                style="width: 500px" 
                :title="newPlatform.isSys ? t('components.aiManager.modal.addSystemPlatformTitle') : t('components.aiManager.modal.addCustomPlatformTitle')" 
                :bordered="false" 
                size="huge"
                header-style="padding-bottom: 8px;"
                content-style="padding-top: 0;"
            >
                <ui-form>
                    <ui-form-item :label="t('components.aiManager.form.platformName')">
                        <ui-input v-model:value="newPlatform.name" :placeholder="t('components.aiManager.form.platformNamePlaceholder')" />
                    </ui-form-item>
                    <ui-form-item :label="t('components.aiManager.form.baseUrl')">
                        <ui-input v-model:value="newPlatform.baseUrl" placeholder="https://api.example.com/v1" :input-props="{ autocomplete: 'off' }" />
                    </ui-form-item>
                    <ui-form-item :label="t('components.aiManager.form.apiKeyForAll')">
                        <ui-input v-model:value="newPlatform.apiKey" type="password" show-password-on="click" :placeholder="t('components.aiManager.form.apiKeyPlaceholder')" :input-props="{ autocomplete: 'new-password' }" />
                    </ui-form-item>
                    <ui-form-item v-if="isAdmin && newPlatform.isSys" :label="t('components.aiManager.form.platformCreditBalance')">
                        <ui-input-number
                            v-model:value="newPlatform.sysCreditBalance"
                            :min="0"
                            :precision="2"
                            :step="10"
                            clearable
                            style="width: 100%"
                            :placeholder="t('components.aiManager.form.platformCreditUnlimited')"
                        />
                    </ui-form-item>
                    <ui-form-item :label="t('components.aiManager.form.rechargeUrl')">
                        <ui-input
                            v-model:value="newPlatform.rechargeUrl"
                            :placeholder="t('components.aiManager.form.rechargeUrlPlaceholder')"
                            :input-props="{ autocomplete: 'off' }"
                        />
                    </ui-form-item>

                    <!-- 管理员专属：系统平台开关 -->
                    <ui-form-item v-if="isAdmin" :show-feedback="false" style="margin-top: 10px;">
                        <div style="display: flex; align-items: center; justify-content: space-between; width: 100%;">
                            <div style="display: flex; align-items: center; gap: 6px;">
                                <span style="font-weight: 500; font-size: var(--spark-fs-sm); opacity: 0.8;">{{ t('components.aiManager.form.setAsSystemPlatform') }}</span>
                                <ui-tooltip trigger="hover" placement="top" :width="240">
                                    <template #trigger>
                                        <ui-icon size="16" style="cursor: help; opacity: 0.6; display: flex;">
                                            <Info />
                                        </ui-icon>
                                    </template>
                                    {{ t('components.aiManager.form.setAsSystemPlatformHint') }}
                                </ui-tooltip>
                            </div>
                            <ui-switch size="small" v-model:value="newPlatform.isSys" />
                        </div>
                    </ui-form-item>
                </ui-form>
                <template #footer>
                    <div style="display: flex; justify-content: flex-end; gap: 10px;">
                        <ui-button @click="showAddPlatformModal = false">{{ t('views.common.cancel') }}</ui-button>
                        <ui-button type="primary" @click="handleAddPlatform" :loading="saving">{{ t('views.common.create') }}</ui-button>
                    </div>
                </template>
            </ui-card>
        </ui-modal>

        <!-- 编辑平台弹窗（含密钥配置） -->
        <ui-modal v-model:show="showEditPlatformModal">
            <ui-card style="width: 500px" :title="t('components.aiManager.modal.editPlatformTitle')" :bordered="false" size="huge">
                <ui-form>
                    <SparkAlert
                        v-if="keyAlertMeta(editingPlatform)"
                        style="margin-bottom: 14px"
                        :type="keyAlertMeta(editingPlatform)?.type || 'info'"
                        :title="keyAlertMeta(editingPlatform)?.title || ''"
                    >
                        {{ keyAlertMeta(editingPlatform)?.message || '' }}
                    </SparkAlert>
                    <ui-form-item :label="t('components.aiManager.form.platformName')">
                        <ui-input-group>
                            <ui-input v-model:value="editingPlatform.name" :disabled="editingPlatform.is_sys && !isAdmin" />
                            <ui-tooltip v-if="editingPlatform.rechargeUrl && editingPlatform.rechargeUrl.trim()" trigger="hover">
                                <template #trigger>
                                    <ui-button class="recharge-link-btn" secondary @click="openRechargeUrl(editingPlatform.rechargeUrl)">
                                        <template #icon><ui-icon><CreditCard /></ui-icon></template>
                                    </ui-button>
                                </template>
                                {{ t('components.aiManager.actions.openRechargeUrl') }}
                            </ui-tooltip>
                        </ui-input-group>
                    </ui-form-item>
                    <ui-form-item v-if="!(editingPlatform.is_sys && !isAdmin)" :label="t('components.aiManager.form.baseUrl')">
                        <ui-input v-model:value="editingPlatform.baseUrl" :input-props="{ autocomplete: 'off' }" :disabled="editingPlatform.is_sys && !isAdmin" />
                    </ui-form-item>
                    <ui-form-item v-if="!(editingPlatform.is_sys && !isAdmin)" :label="t('components.aiManager.form.rechargeUrl')">
                        <ui-input
                            v-model:value="editingPlatform.rechargeUrl"
                            :placeholder="t('components.aiManager.form.rechargeUrlPlaceholder')"
                            :input-props="{ autocomplete: 'off' }"
                            :disabled="editingPlatform.is_sys && !isAdmin"
                        />
                    </ui-form-item>
                    <ui-form-item :label="t('components.aiManager.form.apiKey')">
                        <ui-input v-model:value="editingApiKey" type="password" show-password-on="click" :placeholder="t('components.aiManager.form.enterApiKey')" :input-props="{ autocomplete: 'new-password' }" />
                        <template #feedback>
                            <span v-if="editingPlatform.is_sys && !editingApiKey" style="color: var(--spark-primary); font-size: var(--spark-fs-xs); opacity: 0.8;">
                                {{ t('components.aiManager.form.managedKeyHint') }}
                            </span>
                        </template>
                    </ui-form-item>
                    <ui-form-item v-if="editingPlatform.is_sys && isAdmin" :label="t('components.aiManager.form.platformCreditBalance')">
                        <ui-input-number
                            v-model:value="editingPlatform.sysCreditBalance"
                            :min="0"
                            :precision="2"
                            :step="10"
                            clearable
                            style="width: 100%"
                            :placeholder="t('components.aiManager.form.platformCreditUnlimited')"
                        />
                    </ui-form-item>
                </ui-form>
                <template #footer>
                    <div style="display: flex; justify-content: flex-end; gap: 10px;">
                        <ui-button @click="showEditPlatformModal = false">{{ t('views.common.cancel') }}</ui-button>
                        <ui-button type="primary" @click="handleUpdatePlatform" :loading="saving">{{ t('views.common.save') }}</ui-button>
                    </div>
                </template>
            </ui-card>
        </ui-modal>

        <!-- 添加模型弹窗 -->
        <ui-modal v-model:show="showAddModelModal">
            <ui-card style="width: 680px" :title="t('components.aiManager.modal.addModelFor', { platform: currentPlatform?.name || '' })" :bordered="false" size="huge" header-style="padding-bottom: 8px;" content-style="padding-top: 0;">
                <template #header-extra>
                    <ui-tooltip trigger="hover">
                        <template #trigger>
                            <ui-button quaternary circle size="small" @click="showAddModelModal = false">
                                <template #icon><ui-icon><X /></ui-icon></template>
                            </ui-button>
                        </template>
                        {{ t('common.close') }}
                    </ui-tooltip>
                </template>
                <ui-form style="display: flex; flex-direction: column;">
                    <ui-form-item :label="t('components.aiManager.form.modelCapabilities')">
                        <div class="capability-check-row">
                            <ui-checkbox
                                v-for="option in modelAbilityOptions"
                                :key="option.value"
                                :checked="isModelAbilityChecked(newModel, option.value)"
                                @update:checked="checked => toggleModelAbility(newModel, option.value, checked)"
                            >
                                {{ option.label }}
                            </ui-checkbox>
                        </div>
                    </ui-form-item>
                    <ui-form-item v-if="isImageModel(newModel)" :label="t('components.aiManager.form.imageAdapter')">
                        <ui-select
                            v-model:value="newModel.imageAdapter"
                            :options="imageAdapterOptions"
                            :placeholder="t('components.aiManager.form.imageAdapterPlaceholder')"
                        />
                        <template #feedback>
                            <span class="form-hint">{{ t('components.aiManager.form.imageAdapterHint') }}</span>
                        </template>
                    </ui-form-item>
                    <!-- 搜索框 + 探测按钮（仅文本模型显示） -->
                    <ui-form-item v-if="isNewModelText" :label="t('components.aiManager.form.searchModel')">
                        <ui-input-group>
                            <ui-input v-model:value="searchKeyword" :placeholder="t('components.aiManager.form.searchModelPlaceholder')" clearable />
                            <ui-button @click="fetchRemoteModels(true)" :loading="fetching" type="info" ghost>
                                {{ remoteModels.length > 0 ? t('components.aiManager.actions.refresh') : t('components.aiManager.actions.probeList') }}
                            </ui-button>
                        </ui-input-group>
                    </ui-form-item>
                    
                    <SparkCollapseTransition :show="isNewModelText && remoteModels.length > 0">
                        <div class="remote-models-box">
                            <div class="remote-models-header">
                                <ui-text depth="3" style="font-size: var(--spark-fs-xs);">
                                    {{ t('components.aiManager.remoteModels.foundCount', { count: remoteModels.length }) }}
                                    <span v-if="searchKeyword && filteredRemoteModels.length !== remoteModels.length">
                                        ({{ t('components.aiManager.remoteModels.matchCount', { count: filteredRemoteModels.length }) }})
                                    </span>
                                </ui-text>
                                <ui-button size="tiny" text @click="remoteModels = []">{{ t('views.common.close') }}</ui-button>
                            </div>
                            <ui-space v-if="filteredRemoteModels.length > 0" :size="4" style="flex-wrap: wrap;">
                                <ui-tag
                                    v-for="m in filteredRemoteModels" 
                                    :key="m.id" 
                                    size="small"
                                    clickable 
                                    @click="selectRemoteModel(m)"
                                    :type="newModel.modelName === m.id ? 'primary' : 'default'"
                                >
                                    {{ m.id }}
                                </ui-tag>
                            </ui-space>
                            <ui-text v-else depth="3" style="font-size: var(--spark-fs-xs);">{{ t('components.aiManager.remoteModels.noMatch') }}</ui-text>
                        </div>
                    </SparkCollapseTransition>

                    <!-- 模型ID（可编辑） -->
                    <ui-form-item :label="t('components.aiManager.form.modelNameLabel')">
                        <ui-input
                            v-model:value="newModel.modelName" 
                            :placeholder="t('components.aiManager.form.modelNamePlaceholder')" 
                        />
                    </ui-form-item>

                    <ui-form-item :label="t('components.aiManager.form.displayName')">
                        <ui-input v-model:value="newModel.displayName" :placeholder="t('components.aiManager.form.displayNamePlaceholder')" />
                    </ui-form-item>
                    <ui-form-item v-if="currentPlatform?.is_sys && isNewModelText" :label="t('components.aiManager.form.modelPricing')">
                        <div class="compact-field-row compact-field-row--triple">
                            <ui-input-number v-model:value="newModel.inputPricePerMillion" :min="0" :precision="2" :step="0.01" :placeholder="t('components.aiManager.form.modelInputPriceShort')" :disabled="!systemConfig.billing_enabled" />
                            <ui-input-number v-model:value="newModel.cachedInputPricePerMillion" :min="0" :precision="2" :step="0.01" :placeholder="t('components.aiManager.form.modelCachedInputPriceShort')" :disabled="!systemConfig.billing_enabled" />
                            <ui-input-number v-model:value="newModel.outputPricePerMillion" :min="0" :precision="2" :step="0.01" :placeholder="t('components.aiManager.form.modelOutputPriceShort')" :disabled="!systemConfig.billing_enabled" />
                        </div>
                        <template #feedback>
                            <span v-if="!systemConfig.billing_enabled" class="form-hint">{{ t('components.aiManager.form.enableBillingBeforePricing') }}</span>
                        </template>
                    </ui-form-item>
                    <ui-form-item v-if="isNewModelText" :label="t('components.aiManager.form.temperatureOptional')">
                        <ui-space vertical :size="6" class="temp-setting-block">
                            <div class="temp-setting-row">
                                <ui-switch v-model:value="newModel.temperatureEnabled">
                                    <template #checked>{{ t('components.aiManager.form.enabled') }}</template>
                                    <template #unchecked>{{ t('components.aiManager.form.disabled') }}</template>
                                </ui-switch>
                                <ui-space align="center" :size="8" class="temp-input-group">
                                    <ui-input-number
                                        v-model:value="newModel.temperature"
                                        :min="TEMP_MIN"
                                        :max="TEMP_MAX"
                                        :step="0.1"
                                        :disabled="!newModel.temperatureEnabled"
                                        placeholder="Temperature"
                                        style="width: 160px"
                                    />
                                    <ui-text depth="3" class="temp-range-text">{{ TEMP_MIN }} - {{ TEMP_MAX }}</ui-text>
                                </ui-space>
                            </div>
                            <div class="temp-hint-line">
                                <ui-icon class="temp-hint-icon"><CircleAlert /></ui-icon>
                                <ui-text depth="3" class="temp-hint-text">
                                    {{ t('components.aiManager.form.temperatureHint') }}
                                </ui-text>
                            </div>
                        </ui-space>
                    </ui-form-item>
                    <ui-form-item v-if="isNewModelText" :label="t('components.aiManager.form.tokenLimits')">
                        <div class="compact-field-row compact-field-row--double">
                            <ui-input
                                v-model:value="tokenTexts.addContext"
                                :placeholder="t('components.aiManager.form.maxContextTokens')"
                                clearable
                                @blur="onTokenBlur('addContext', newModel as any, 'maxContextTokens')"
                                @clear="onTokenClear('addContext', newModel as any, 'maxContextTokens')"
                            >
                                <template #suffix><span class="token-unit-badge">K</span></template>
                            </ui-input>
                            <ui-input
                                v-model:value="tokenTexts.addOutput"
                                :placeholder="t('components.aiManager.form.maxOutputTokens')"
                                clearable
                                @blur="onTokenBlur('addOutput', newModel as any, 'maxOutputTokens')"
                                @clear="onTokenClear('addOutput', newModel as any, 'maxOutputTokens')"
                            >
                                <template #suffix><span class="token-unit-badge">K</span></template>
                            </ui-input>
                        </div>
                        <template #feedback>
                            <span class="token-range-hint">
                                <ui-icon><CircleAlert /></ui-icon>
                                {{ t('components.aiManager.form.maxTokensAutoHint') }}
                            </span>
                        </template>
                    </ui-form-item>
                    <ui-form-item class="add-model-extra-body" :show-feedback="false" :label="t('components.aiManager.form.extraBodyOptional')">
                        <div class="extra-body-editor">
                            <div class="extra-body-toolbar">
                                <ui-button size="tiny" secondary @click="formatExtraBody(newModel)">
                                    <template #icon><ui-icon><Braces /></ui-icon></template>
                                    {{ t('components.aiManager.form.formatJson') }}
                                </ui-button>
                                <template v-if="isNewModelText">
                                    <ui-button
                                        v-for="effort in reasoningEffortOptions"
                                        :key="effort"
                                        size="tiny"
                                        quaternary
                                        @click="setReasoningEffort(newModel, effort)"
                                    >
                                        {{ t('components.aiManager.form.addReasoningEffort', { effort }) }}
                                    </ui-button>
                                </template>
                            </div>
                            <ui-input
                                v-model:value="newModel.extraBody"
                                type="textarea"
                                :autosize="{ minRows: 2, maxRows: 10 }"
                                :placeholder="addModelExtraBodyPlaceholder"
                            />
                        </div>
                    </ui-form-item>
                </ui-form>
                <template #footer>
                    <div style="display: flex; justify-content: space-between;">
                        <ui-button @click="testModelConnection" :loading="testing" type="info" secondary :disabled="!newModel.modelName">{{ t('components.aiManager.actions.test') }}</ui-button>
                        <div style="display: flex; gap: 10px;">
                            <ui-button @click="showAddModelModal = false">{{ t('views.common.cancel') }}</ui-button>
                            <ui-button type="primary" @click="handleAddModel" :loading="saving">{{ t('views.common.create') }}</ui-button>
                        </div>
                    </div>
                </template>
            </ui-card>
        </ui-modal>

        <!-- 编辑模型弹窗 -->
        <ui-modal v-model:show="showEditModelModal">
            <ui-card style="width: 680px" :title="t('components.aiManager.modal.editModelTitle')" :bordered="false" size="huge">
                <ui-form>
                    <ui-form-item :label="t('components.aiManager.form.modelIdentifier')">
                        <ui-input :value="editingModel.modelName" disabled />
                    </ui-form-item>
                    <ui-form-item :label="t('components.aiManager.form.displayName')">
                        <ui-input v-model:value="editingModel.displayName" />
                    </ui-form-item>
                    <ui-form-item :label="t('components.aiManager.form.modelCapabilities')">
                        <div class="capability-check-row">
                            <ui-checkbox
                                v-for="option in modelAbilityOptions"
                                :key="option.value"
                                :checked="isModelAbilityChecked(editingModel, option.value)"
                                @update:checked="checked => toggleModelAbility(editingModel, option.value, checked)"
                            >
                                {{ option.label }}
                            </ui-checkbox>
                        </div>
                    </ui-form-item>
                    <ui-form-item v-if="isImageModel(editingModel)" :label="t('components.aiManager.form.imageAdapter')">
                        <ui-select
                            v-model:value="editingModel.imageAdapter"
                            :options="imageAdapterOptions"
                            :placeholder="t('components.aiManager.form.imageAdapterPlaceholder')"
                        />
                        <template #feedback>
                            <span class="form-hint">{{ t('components.aiManager.form.imageAdapterHint') }}</span>
                        </template>
                    </ui-form-item>
                    <ui-form-item v-if="currentPlatform?.is_sys && isEditModelText" :label="t('components.aiManager.form.modelPricing')">
                        <div class="compact-field-row compact-field-row--triple">
                            <ui-input-number v-model:value="editingModel.inputPricePerMillion" :min="0" :precision="2" :step="0.01" :placeholder="t('components.aiManager.form.modelInputPriceShort')" :disabled="!systemConfig.billing_enabled" />
                            <ui-input-number v-model:value="editingModel.cachedInputPricePerMillion" :min="0" :precision="2" :step="0.01" :placeholder="t('components.aiManager.form.modelCachedInputPriceShort')" :disabled="!systemConfig.billing_enabled" />
                            <ui-input-number v-model:value="editingModel.outputPricePerMillion" :min="0" :precision="2" :step="0.01" :placeholder="t('components.aiManager.form.modelOutputPriceShort')" :disabled="!systemConfig.billing_enabled" />
                        </div>
                        <template #feedback>
                            <span v-if="!systemConfig.billing_enabled" class="form-hint">{{ t('components.aiManager.form.enableBillingBeforePricing') }}</span>
                        </template>
                    </ui-form-item>
                    <ui-form-item v-if="isEditModelText" :label="t('components.aiManager.form.temperatureOptional')">
                        <ui-space vertical :size="6" class="temp-setting-block">
                            <div class="temp-setting-row">
                                <ui-switch v-model:value="editingModel.temperatureEnabled">
                                    <template #checked>{{ t('components.aiManager.form.enabled') }}</template>
                                    <template #unchecked>{{ t('components.aiManager.form.disabled') }}</template>
                                </ui-switch>
                                <ui-space align="center" :size="8" class="temp-input-group">
                                    <ui-input-number
                                        v-model:value="editingModel.temperature"
                                        :min="TEMP_MIN"
                                        :max="TEMP_MAX"
                                        :step="0.1"
                                        :disabled="!editingModel.temperatureEnabled"
                                        placeholder="Temperature"
                                        style="width: 160px"
                                    />
                                    <ui-text depth="3" class="temp-range-text">{{ TEMP_MIN }} - {{ TEMP_MAX }}</ui-text>
                                </ui-space>
                            </div>
                            <div class="temp-hint-line">
                                <ui-icon class="temp-hint-icon"><CircleAlert /></ui-icon>
                                <ui-text depth="3" class="temp-hint-text">
                                    {{ t('components.aiManager.form.temperatureHint') }}
                                </ui-text>
                            </div>
                        </ui-space>
                    </ui-form-item>
                    <ui-form-item v-if="isEditModelText" :label="t('components.aiManager.form.tokenLimits')">
                        <div class="compact-field-row compact-field-row--double">
                            <ui-input
                                v-model:value="tokenTexts.editContext"
                                :placeholder="t('components.aiManager.form.maxContextTokens')"
                                clearable
                                @blur="onTokenBlur('editContext', editingModel as any, 'maxContextTokens')"
                                @clear="onTokenClear('editContext', editingModel as any, 'maxContextTokens')"
                            >
                                <template #suffix><span class="token-unit-badge">K</span></template>
                            </ui-input>
                            <ui-input
                                v-model:value="tokenTexts.editOutput"
                                :placeholder="t('components.aiManager.form.maxOutputTokens')"
                                clearable
                                @blur="onTokenBlur('editOutput', editingModel as any, 'maxOutputTokens')"
                                @clear="onTokenClear('editOutput', editingModel as any, 'maxOutputTokens')"
                            >
                                <template #suffix><span class="token-unit-badge">K</span></template>
                            </ui-input>
                        </div>
                        <template #feedback>
                            <span class="token-range-hint">
                                <ui-icon><CircleAlert /></ui-icon>
                                {{ t('components.aiManager.form.maxTokensAutoHint') }}
                            </span>
                        </template>
                    </ui-form-item>
                    <ui-form-item :show-feedback="false" :label="t('components.aiManager.form.extraBody')">
                        <div class="extra-body-editor">
                            <div class="extra-body-toolbar">
                                <ui-button size="tiny" secondary @click="formatExtraBody(editingModel)">
                                    <template #icon><ui-icon><Braces /></ui-icon></template>
                                    {{ t('components.aiManager.form.formatJson') }}
                                </ui-button>
                                <template v-if="isEditModelText">
                                    <ui-button
                                        v-for="effort in reasoningEffortOptions"
                                        :key="effort"
                                        size="tiny"
                                        quaternary
                                        @click="setReasoningEffort(editingModel, effort)"
                                    >
                                        {{ t('components.aiManager.form.addReasoningEffort', { effort }) }}
                                    </ui-button>
                                </template>
                            </div>
                            <ui-input
                                v-model:value="editingModel.extraBody"
                                type="textarea"
                                :autosize="{ minRows: 2, maxRows: 10 }"
                                :placeholder="editModelExtraBodyPlaceholder"
                            />
                        </div>
                    </ui-form-item>
                </ui-form>
                <template #footer>
                    <div style="display: flex; justify-content: flex-end; gap: 10px;">
                        <ui-button @click="showEditModelModal = false">{{ t('views.common.cancel') }}</ui-button>
                        <ui-button type="primary" @click="handleUpdateModel" :loading="saving">{{ t('views.common.save') }}</ui-button>
                    </div>
                </template>
            </ui-card>
        </ui-modal>
    </div>
    <SearchProviderSettings
        :is-admin="isAdmin"
        :system-service-enabled="systemConfig.llm_auto_key"
    />
</div>
</template>


<script setup lang="ts">
/**
 * AI 平台与模型管理
 * 业务逻辑已提取到 3 个 composable：
 * - useAIPlatformManager: 平台 CRUD、系统配置、数据加载
 * - useAIModelManager: 模型 CRUD、测速、远程探测、内联编辑
 * - useAIEmbeddingManager: Embedding 选择与测试
 */
import { computed, ref, reactive, watch, onMounted, nextTick } from 'vue';
import { useI18n } from 'vue-i18n';
import {
    UiSpin, UiText, UiSpace, UiButton, UiIcon, UiModal, UiCard,
    UiForm, UiFormItem, UiInput, UiInputGroup, UiInputNumber, UiEmpty, UiTooltip, UiPopconfirm,
    UiSwitch, UiTag, UiCheckbox, UiSelect, useDialog, useMessage,
} from '@/components/controls';
import SparkAlert from '@/components/share/SparkAlert.vue';
import SparkCollapseTransition from '@/components/share/SparkCollapseTransition.vue';
import PaperMotif from '@/components/share/PaperMotif.vue';
import { Search, Activity, Braces, CircleAlert, CircleCheck, CreditCard, Download, Info, Key, Lock, Menu, Plus, Server, SquarePen, Trash, Unlock, Upload, User, X, Zap } from '@lucide/vue';
import SparkTag from '@/components/share/SparkTag.vue';
import SparkIcon from '@/components/share/CreditIcon.vue';
import SparkLoaderAnimation from '@/components/share/SparkLoaderAnimation.vue';
import SearchProviderSettings from '@/components/settings/SearchProviderSettings.vue';

import { useAIPlatformManager } from '@/composables/useAIPlatformManager';
import { useAIModelManager } from '@/composables/useAIModelManager';
import { useAIEmbeddingManager } from '@/composables/useAIEmbeddingManager';
import Sortable from 'sortablejs';
import { useAiStore } from '@/components/stores/aiStore';
import type { AiPlatform, AiModelItem, ApiId } from '@/services/aiContracts';
import { fetchWithAuth } from '@/services/api';
import {
    MODEL_MODALITIES,
    getModelModalities,
    isEmbeddingModel,
    isImageModel,
    isTextModel,
    modalitiesToModelType,
    normalizeModelModalities,
    supportsImageInput,
    type ModelModality,
    type ModelModalitiesLike,
} from '@/services/modelModalities';
import { formatTokenKValue, parseTokenKValue } from '@/utils/modelTokenUnits';
import { addReasoningEffort, formatExtraBodyJson } from '@/utils/extraBodyJson';

const aiStore = useAiStore();
const { t } = useI18n();
const message = useMessage();

type TagKind = 'default' | 'primary' | 'info' | 'success' | 'warning' | 'error';
type AlertKind = 'info' | 'success' | 'warning' | 'error';

type BadgeMeta = {
    text: string;
    type: TagKind;
};

type AlertMeta = {
    type: AlertKind;
    title: string;
    message: string;
};

type KeyAlertTarget = {
    api_key_message?: string;
    api_key_status?: string;
};

type CreditTagMeta = {
    type: TagKind;
    text: string;
    title: string;
};

type ModelAbilityKey = 'vision' | 'image' | 'embedding';

const modelAbilityOptions = computed<{ label: string; value: ModelAbilityKey }[]>(() => [
    { label: t('components.aiManager.capabilities.visionInput'), value: 'vision' },
    { label: t('components.aiManager.capabilities.imageGeneration'), value: 'image' },
    { label: t('components.aiManager.capabilities.embedding'), value: 'embedding' },
]);

const imageAdapterOptions = computed(() => [
    { label: t('components.aiManager.imageAdapters.openaiImages'), value: 'openai_images' },
    { label: t('components.aiManager.imageAdapters.openaiResponsesImage'), value: 'openai_responses_image' },
    { label: t('components.aiManager.imageAdapters.geminiGenerateContent'), value: 'gemini_generate_content' },
    { label: t('components.aiManager.imageAdapters.geminiImage'), value: 'gemini_interactions' },
    { label: t('components.aiManager.imageAdapters.grokImage'), value: 'xai_images' },
]);

function modelTypeLabel(model: AiModelItem): string {
    switch (modalitiesToModelType(model)) {
        case 'embedding': return t('components.aiManager.modelTypes.embedding');
        case 'image_generation': return t('components.aiManager.modelTypes.imageGeneration');
        case 'vision_text': return t('components.aiManager.modelTypes.visionText');
        case 'text': return t('components.aiManager.modelTypes.text');
    }
}

function extraBodyPlaceholderForModel(model: ModelModalitiesLike): string {
    const type = modalitiesToModelType(model);
    if (type === 'embedding') {
        return t('components.aiManager.form.extraBodyEmbeddingPlaceholder');
    }
    if (type === 'image_generation') {
        return t('components.aiManager.form.extraBodyImagePlaceholder');
    }
    return t('components.aiManager.form.extraBodyModelPlaceholder');
}

type ModalityFormTarget = ModelModalitiesLike & {
    inputModalities: ModelModality[];
    outputModalities: ModelModality[];
};

function isModelAbilityChecked(target: ModalityFormTarget, ability: ModelAbilityKey): boolean {
    if (ability === 'vision') return supportsImageInput(target);
    if (ability === 'image') return isImageModel(target);
    return isEmbeddingModel(target);
}

function toggleModelAbility(target: ModalityFormTarget, ability: ModelAbilityKey, checked: boolean) {
    if (ability === 'embedding') {
        const modalities = checked
            ? normalizeModelModalities([MODEL_MODALITIES.text], [MODEL_MODALITIES.embedding])
            : normalizeModelModalities();
        target.inputModalities = modalities.inputModalities;
        target.outputModalities = modalities.outputModalities;
        return;
    }

    const current = getModelModalities(target);
    const inputModalities = new Set(current.inputModalities);
    const outputModalities = new Set(current.outputModalities);
    outputModalities.delete(MODEL_MODALITIES.embedding);
    outputModalities.add(MODEL_MODALITIES.text);

    if (ability === 'vision') {
        if (checked) inputModalities.add(MODEL_MODALITIES.image);
        else inputModalities.delete(MODEL_MODALITIES.image);
    } else {
        if (checked) outputModalities.add(MODEL_MODALITIES.image);
        else outputModalities.delete(MODEL_MODALITIES.image);
    }

    const modalities = normalizeModelModalities([...inputModalities], [...outputModalities]);
    target.inputModalities = modalities.inputModalities;
    target.outputModalities = modalities.outputModalities;
}

const tokenTexts = reactive({
    addContext: '',
    addOutput: '',
    editContext: '',
    editOutput: '',
});

function syncAddTokenTexts() {
    tokenTexts.addContext = formatTokenKValue(newModel.value.maxContextTokens);
    tokenTexts.addOutput = formatTokenKValue(newModel.value.maxOutputTokens);
}
function syncEditTexts() {
    tokenTexts.editContext = formatTokenKValue(editingModel.value.maxContextTokens);
    tokenTexts.editOutput = formatTokenKValue(editingModel.value.maxOutputTokens);
}

const TOKEN_RANGE: Record<string, { min: number; max: number; minLabel: string; maxLabel: string }> = {
    maxContextTokens: { min: 1e5, max: 2e6, minLabel: '100 K', maxLabel: '2000 K' },
    maxOutputTokens: { min: 8e3, max: 256e3, minLabel: '8 K', maxLabel: '256 K' },
};

function onTokenBlur(key: keyof typeof tokenTexts, target: Record<string, unknown>, field: string) {
    const input = tokenTexts[key].trim();
    if (!input) {
        onTokenClear(key, target, field);
        return;
    }

    const parsed = parseTokenKValue(input);
    if (parsed == null) {
        tokenTexts[key] = formatTokenKValue(target[field] as number | null | undefined);
        message.warning(t('components.aiManager.form.tokenInvalid'));
        return;
    }

    if (parsed != null) {
        const range = TOKEN_RANGE[field];
        if (range) {
            if (parsed < range.min) {
                target[field] = range.min;
                tokenTexts[key] = formatTokenKValue(range.min);
                message.warning(t('components.aiManager.form.tokenClampedMin', { min: range.minLabel }));
                return;
            }
            if (parsed > range.max) {
                target[field] = range.max;
                tokenTexts[key] = formatTokenKValue(range.max);
                message.warning(t('components.aiManager.form.tokenClampedMax', { max: range.maxLabel }));
                return;
            }
        }
    }
    target[field] = parsed;
    tokenTexts[key] = formatTokenKValue(parsed);
}
function onTokenClear(key: keyof typeof tokenTexts, target: Record<string, unknown>, field: string) {
    target[field] = null;
    tokenTexts[key] = '';
}

// === Header 提示 ===
const showHeaderHint = ref(false);
const pinHeaderHint = ref(false);

function onHeaderHintEnter() {
    showHeaderHint.value = true;
}
function onHeaderHintLeave() {
    if (!pinHeaderHint.value) showHeaderHint.value = false;
}
function toggleHeaderHint() {
    pinHeaderHint.value = !pinHeaderHint.value;
    showHeaderHint.value = pinHeaderHint.value;
}

// === 系统平台密钥状态标签 ===
function platKeyTagType(plat) {
    if (plat.user_key_override) return 'info';
    if (plat.api_key_set) return 'success';
    if (['managed_missing_key', 'managed_needs_reconfigure', 'managed_available_but_locked', 'user_override_missing_key', 'user_override_needs_reconfigure', 'needs_reconfigure', 'missing_key'].includes(plat.api_key_status)) {
        return 'warning';
    }
    return 'error';
}
function platKeyTagTip(plat) {
    if (plat.user_key_override) {
        return plat.user_key_message || t('components.aiManager.messages.usingUserKey');
    }
    if (plat.api_key_set) {
        return plat.api_key_message || t('components.aiManager.messages.usingManagedKey');
    }
    return plat.api_key_message || t('components.aiManager.messages.noAvailableKey');
}

function platformStatusBadge(plat: AiPlatform): BadgeMeta | null {
    if (plat.api_key_set) return null;

    const status = plat.api_key_status || 'missing';
    if (status === 'managed_missing_key' || status === 'user_override_missing_key' || status === 'missing_key') {
        return { text: t('components.aiManager.badges.masterKeyPending'), type: 'warning' };
    }
    if (status === 'managed_needs_reconfigure') {
        return { text: t('components.aiManager.badges.managedPending'), type: 'warning' };
    }
    if (status === 'managed_available_but_locked') {
        return { text: t('components.aiManager.badges.userConfigNeeded'), type: 'warning' };
    }
    if (status === 'user_override_needs_reconfigure' || status === 'user_override_failed' || status === 'failed' || status === 'needs_reconfigure') {
        return { text: t('components.aiManager.badges.reconfigureNeeded'), type: 'warning' };
    }
    return { text: t('components.aiManager.badges.keyMissing'), type: 'warning' };
}

function keyAlertMeta(plat: KeyAlertTarget | null | undefined): AlertMeta | null {
    if (!plat?.api_key_status) return null;

    if (plat.api_key_status === 'managed_missing_key' || plat.api_key_status === 'missing_key' || plat.api_key_status === 'user_override_missing_key') {
        return {
            type: 'warning',
            title: t('components.aiManager.alerts.savedKeyNotReadableTitle'),
            message: t('components.aiManager.alerts.savedKeyNotReadableMessage'),
        };
    }

    if (plat.api_key_status === 'managed_needs_reconfigure') {
        return {
            type: 'warning',
            title: t('components.aiManager.alerts.managedNeedsReconfigureTitle'),
            message: t('components.aiManager.alerts.managedNeedsReconfigureMessage'),
        };
    }

    if (plat.api_key_status === 'user_override_needs_reconfigure' || plat.api_key_status === 'user_override_failed' || plat.api_key_status === 'failed' || plat.api_key_status === 'needs_reconfigure') {
        return {
            type: 'warning',
            title: t('components.aiManager.alerts.savedKeyDecryptFailedTitle'),
            message: t('components.aiManager.alerts.savedKeyDecryptFailedMessage'),
        };
    }

    if (plat.api_key_status === 'managed_available_but_locked') {
        return {
            type: 'info',
            title: t('components.aiManager.alerts.managedLockedTitle'),
            message: t('components.aiManager.alerts.managedLockedMessage'),
        };
    }

    return null;
}

function formatCreditPriceTag(price, withSuffix: boolean = true) {
    const num = Number(price);
    if (!Number.isFinite(num) || num < 0) return t('components.aiManager.pricing.unpriced');
    const formatted = Number.isInteger(num)
        ? `${num}`
        : num.toFixed(2).replace(/0+$/, '').replace(/\.$/, '');
    return withSuffix ? `${formatted}/M` : formatted;
}

function modelCreditTagMeta(plat: AiPlatform, model: AiModelItem): CreditTagMeta {
    const inputPrice = model?.sys_credit_input_price_per_million;
    const cachedInputPrice = model?.sys_credit_cached_input_price_per_million;
    const outputPrice = model?.sys_credit_output_price_per_million;

    if (inputPrice == null || cachedInputPrice == null || outputPrice == null) {
        return {
            type: systemConfig.value.billing_enabled ? 'warning' : 'default',
            text: t('components.aiManager.pricing.unpriced'),
            title: systemConfig.value.billing_enabled
                ? t('components.aiManager.pricing.unpricedBlockedHint')
                : t('components.aiManager.pricing.unpricedIgnoredHint'),
        };
    }

    const inputTag = formatCreditPriceTag(inputPrice, false);
    const cachedInputTag = formatCreditPriceTag(cachedInputPrice, false);
    const outputTag = formatCreditPriceTag(outputPrice, false);
    if (Number(inputPrice) === 0 && Number(cachedInputPrice) === 0 && Number(outputPrice) === 0) {
        return {
            type: 'success',
            text: t('components.aiManager.pricing.free'),
            title: t('components.aiManager.pricing.freeHint'),
        };
    }
    return {
        type: 'warning',
        text: `${t('components.aiManager.pricing.inputPrefix')}${inputTag}${t('components.aiManager.pricing.cachedInputPrefix')}${cachedInputTag}${t('components.aiManager.pricing.outputPrefix')}${outputTag} /M`,
        title: t('components.aiManager.pricing.modelOverrideTitle'),
    };
}

function platformCreditText(plat: AiPlatform) {
    const balance = plat.sys_credit_balance;
    if (balance === null || balance === undefined) return '∞';
    const num = Number(balance);
    if (!Number.isFinite(num)) return '∞';
    if (num >= 1e6) {
        const v = num / 1e6;
        if (v >= 100) return `${Math.round(v)}M`;
        if (v >= 10) return `${v.toFixed(1)}M`;
        return `${v.toFixed(2)}M`;
    }
    if (num >= 1e3) {
        const v = num / 1e3;
        if (v >= 100) {
            const rounded = Math.round(v);
            if (rounded >= 1000) return `${(rounded / 1000).toFixed(2)}M`;
            return `${rounded}K`;
        }
        if (v >= 10) return `${v.toFixed(1)}K`;
        return `${v.toFixed(2)}K`;
    }
    if (Number.isInteger(num)) return String(num);
    return num.toFixed(2).replace(/0+$/, '').replace(/\.$/, '');
}

function platformCreditTagType(plat: AiPlatform): TagKind {
    const balance = plat.sys_credit_balance;
    if (balance === null || balance === undefined) return 'success';
    return Number(balance) > 0 ? 'warning' : 'error';
}

function platformCreditTagTitle(plat: AiPlatform) {
    const balance = plat.sys_credit_balance;
    if (balance === null || balance === undefined) {
        return t('components.aiManager.pricing.platformUnlimitedHint');
    }
    if (Number(balance) <= 0) {
        return t('components.aiManager.pricing.platformDepletedHint');
    }
    return t('components.aiManager.pricing.platformBalanceHint');
}

function openRechargeUrl(url: string | null | undefined) {
    const target = String(url || '').trim();
    if (!target) return;
    window.open(target, '_blank', 'noopener,noreferrer');
}

// === 平台管理 ===
const {
    loading,
    saving,
    platforms,
    expandedNames,
    systemConfig,
    isAdmin,
    showAddPlatformModal,
    showEditPlatformModal,
    showKeyModal,
    newPlatform,
    editingPlatform,
    editingApiKey,
    loadPlatforms,
    toggleSystemConfigLock,
    toggleBillingEnabled,
    openKeyModal,
    openEditPlatformModal,
    handleAddPlatform,
    handleUpdatePlatform,
    handleUpdateKey,
    confirmDeletePlatform,
    doDeletePlatform,
    downloadSysConfig,
    uploadSysConfigFromYaml,
    reorderPlatforms,
    reorderModels
} = useAIPlatformManager({ syncAiStoreSilently });

// 沿用原有展开记录，优先展示上次查看的平台。
const selectedPlatform = computed(() =>
    platforms.value.find(item => item.platform_id === expandedNames.value[0]) ?? platforms.value[0]
);
const platformList = ref<HTMLElement>();
// 仅滚动目录本身，避免手机打开设置或恢复选择时整页跳动。
watch([platformList, selectedPlatform], ([list]) => {
    const row = list?.querySelector<HTMLElement>('.current');
    if (!list || !row) return;
    const bounds = list.getBoundingClientRect();
    const item = row.getBoundingClientRect();
    if (item.top < bounds.top) list.scrollTop += item.top - bounds.top;
    else if (item.bottom > bounds.bottom) list.scrollTop += item.bottom - bounds.bottom;
}, { flush: 'post' });

const modelQuery = ref('');
watch(() => selectedPlatform.value?.platform_id, () => { modelQuery.value = ''; });
const filteredModels = computed(() => {
    const models = selectedPlatform.value?.models ?? [];
    const query = modelQuery.value.trim().toLowerCase();
    if (!query) return models;
    return models.filter(model => [model.display_name, model.model_name].some(name => name?.toLowerCase().includes(query)));
});

// === 平台名内联编辑 ===
const editingPlatformId = ref<ApiId | null>(null);
const editingPlatformNameValue = ref('');
const platformInlineInputRef = ref<unknown>(null);

function startEditPlatformName(plat: AiPlatform) {
    editingPlatformId.value = plat.platform_id;
    editingPlatformNameValue.value = plat.name;
    nextTick(() => {
        if (platformInlineInputRef.value) {
            const el = Array.isArray(platformInlineInputRef.value) ? platformInlineInputRef.value[0] : platformInlineInputRef.value;
            if (el && typeof el.focus === 'function') {
                el.focus();
            }
        }
    });
}

function cancelEditPlatformName() {
    editingPlatformId.value = null;
    editingPlatformNameValue.value = '';
}

async function confirmEditPlatformName(plat: AiPlatform) {
    const newName = editingPlatformNameValue.value.trim();
    if (!newName || newName === plat.name) {
        cancelEditPlatformName();
        return;
    }
    const isSysPlatform = Boolean(plat.is_sys && isAdmin.value);
    try {
        const url = isSysPlatform ? '/api/ai/admin/sys-platform' : '/api/ai/platform';
        const payload = isSysPlatform
            ? { platform_id: plat.platform_id, name: newName, base_url: plat.base_url }
            : { id: plat.platform_id, name: newName, base_url: plat.base_url };
        const res = await fetchWithAuth(url, {
            method: 'PUT',
            body: JSON.stringify(payload),
            headers: { 'Content-Type': 'application/json' },
        });
        if (!res.ok) {
            const err = await res.json();
            throw new Error(err.detail || '更新失败');
        }
        plat.name = newName;
        syncAiStoreSilently();
    } catch (e: unknown) {
        const msg = e instanceof Error ? e.message : String(e);
        message.error(msg);
    } finally {
        cancelEditPlatformName();
    }
}

const dialog = useDialog();
const importYamlInput = ref<HTMLInputElement | null>(null);

function openImportYaml() {
    importYamlInput.value?.click();
}

async function handleImportYamlSelected(event: Event) {
    const target = event.target as HTMLInputElement;
    const file = target.files?.[0];
    if (!file) return;

    // 选择后重置 input，允许重复选择同一文件
    target.value = '';

    dialog.warning({
        title: t('components.aiManager.confirm.importConfigTitle'),
        content: t('components.aiManager.confirm.importConfigContent'),
        positiveText: t('components.aiManager.confirm.importConfigConfirm'),
        negativeText: t('views.common.cancel'),
        maskClosable: false,
        onPositiveClick: async () => {
            try {
                await uploadSysConfigFromYaml(file);
                await loadPlatforms();
            } catch {
                // 错误已由 uploadSysConfigFromYaml 提示
            }
        },
    });
}

const vSortable = {
    mounted(el, binding) {
        const opts = binding.value || {};
        el._sortable = Sortable.create(el, {
            animation: 250,
            handle: '.drag-handle',
            ...opts
        });
    },
    updated(el, binding) {
        if (el._sortable && binding.value) {
            el._sortable.option('disabled', !!binding.value.disabled);
        }
    },
    unmounted(el) {
        if (el._sortable) el._sortable.destroy();
    }
};

function revertDOM(evt) {
    if (!evt.from || evt.oldIndex === evt.newIndex) return;
    const itemEl = evt.item;
    const children = (Array.from((evt.from as HTMLElement).children) as HTMLElement[])
        .filter(c => !c.classList.contains('sortable-ghost') && !c.classList.contains('sortable-drag'));
    const referenceNode = evt.oldIndex < evt.newIndex ? children[evt.oldIndex] : children[evt.oldIndex + 1];
    evt.from.insertBefore(itemEl, referenceNode || null);
}

function onPlatformSortEnd(evt) {
    if (evt.oldIndex === evt.newIndex) return;
    revertDOM(evt);
    
    const moved = platforms.value.splice(evt.oldIndex, 1)[0];
    platforms.value.splice(evt.newIndex, 0, moved);
    
    reorderPlatforms(platforms.value.map(p => p.platform_id));
}

function onModelSortEnd(evt, plat) {
    if (evt.oldIndex === evt.newIndex) return;
    revertDOM(evt);
    
    if (modelQuery.value.trim()) return;
    const moved = plat.models.splice(evt.oldIndex, 1)[0];
    plat.models.splice(evt.newIndex, 0, moved);
    
    if (plat.is_sys) {
        reorderModels(plat.platform_id, plat.models.map(m => m.model_id));
    }
}



// === 统一数据加载回调 ===
// 平台 composable 只加载平台+模型，需要额外加载 embedding 数据
async function loadData() {
    await loadPlatforms();
    await embedding.loadEmbeddings();
    await aiStore.loadData(true, true);
}

function syncAiStoreSilently() {
    aiStore.loadData(true, true).catch((e) => {
        console.warn('AI 缓存静默同步失败:', e);
    });
}

// === 模型管理 ===
const {
    saving: modelSaving,
    fetching,
    testing,
    testingModelId,
    speedTestingModelIds,
    speedResults,
    showAddModelModal,
    showEditModelModal,
    currentPlatform,
    newModel,
    editingModel,
    searchKeyword,
    remoteModels,
    filteredRemoteModels,
    TEMP_MIN,
    TEMP_MAX,
    editingDisplayNameModelId,
    editingDisplayNameValue,
    editingDisplayNamePlatform,
    inlineInputRef,
    openAddModelModal,
    openEditModelModal,
    fetchRemoteModels,
    selectRemoteModel,
    testModelConnection,
    speedTestModel,
    clearSpeedResult,
    testExistingModel,
    handleAddModel,
    handleUpdateModel,
    confirmDeleteModel,
    doDeleteModel,
    startEditDisplayName,
    cancelEditDisplayName,
    confirmEditDisplayName,
} = useAIModelManager(platforms, syncAiStoreSilently, systemConfig);

const isNewModelText = computed(() => isTextModel(newModel.value));
const isEditModelText = computed(() => isTextModel(editingModel.value));
const addModelExtraBodyPlaceholder = computed(() => extraBodyPlaceholderForModel(newModel.value));
const editModelExtraBodyPlaceholder = computed(() => extraBodyPlaceholderForModel(editingModel.value));
const reasoningEffortOptions = ['max', 'xhigh', 'high', 'low'] as const;

function formatExtraBody(target: { extraBody: string }) {
    try {
        target.extraBody = formatExtraBodyJson(target.extraBody);
    } catch {
        message.error(t('components.aiManager.messages.extraBodyInvalid'));
    }
}

function setReasoningEffort(target: { extraBody: string }, effort: typeof reasoningEffortOptions[number]) {
    try {
        target.extraBody = addReasoningEffort(target.extraBody, effort);
    } catch {
        message.error(t('components.aiManager.messages.extraBodyInvalid'));
    }
}

watch(() => showAddModelModal.value, (open) => { if (open) nextTick(syncAddTokenTexts); });
watch(() => showEditModelModal.value, (open) => { if (open) nextTick(syncEditTexts); });

// === Embedding 管理 ===
const embedding = useAIEmbeddingManager(platforms, syncAiStoreSilently);
const {
    embeddingSelection,
    embeddingSaving,
    testEmbeddingModel,
    saveUserEmbeddingSelection,
} = embedding;

// === 初始化 ===
onMounted(() => {
    loadData();
});
</script>


<style scoped src="./AIManager.scoped.css"></style>
