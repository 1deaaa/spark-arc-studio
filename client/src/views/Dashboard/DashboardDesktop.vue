<template>
  <div class="view-container">
    <div class="panel-header spark-desktop-header">
      <div class="spark-desktop-header__left">
        <div class="spark-desktop-header__title-row">
          <h2 class="spark-desktop-title">{{ t('views.dashboard.desktop.title') }}</h2>
          <OnboardingHelpButton scene-id="page-dashboard" />
        </div>
        <p class="spark-desktop-subtitle">{{ t('views.dashboard.desktop.subtitle') }}</p>
      </div>
      <div class="header-actions spark-desktop-header__actions">
        <SparkTag v-if="isAdmin" type="success" size="small">{{
          t('views.dashboard.desktop.adminTag')
        }}</SparkTag>
        <ui-button quaternary size="small" @click="showPasswordModal = true">
          <template #icon>
            <ui-icon><Key /></ui-icon>
          </template>
          {{ t('views.dashboard.desktop.changePassword') }}
        </ui-button>
        <ui-button quaternary size="small" @click="refreshData">
          <template #icon>
            <ui-icon><RefreshCw /></ui-icon>
          </template>
          {{ t('views.common.refresh') }}
        </ui-button>
      </div>
    </div>

    <div class="content-area">
      <ui-spin :show="loading">
        <div class="admin-container">
          <div class="admin-column">
            <ui-card :title="t('views.dashboard.desktop.myUsageStats')" size="small">
              <template #header-extra>
                <ui-space :size="6" align="center">
                  <SparkSegment
                    :model-value="usageRange"
                    :options="usageRangeOptions"
                    size="small"
                    @update:model-value="handleUsageRangeChange"
                  />
                  <ui-tooltip trigger="hover">
                    <template #trigger>
                      <ui-button
                        circle
                        quaternary
                        size="small"
                        :aria-label="t('views.dashboard.desktop.refreshStats')"
                        @click="fetchMyUsageOnly()"
                      >
                        <template #icon
                          ><ui-icon><RefreshCw /></ui-icon
                        ></template>
                      </ui-button>
                    </template>
                    {{ t('views.dashboard.desktop.refreshStats') }}
                  </ui-tooltip>
                </ui-space>
              </template>

              <div class="usage-summary">
                <div class="usage-line">
                  <ui-statistic :label="usageRangeLabel">
                    {{
                      formatTokenWithCredit(
                        myUsage?.range_stats?.tokens || 0,
                        myUsage?.range_stats?.credit_cost || 0,
                      )
                    }}<ui-tooltip trigger="hover"
                      ><template #trigger><SparkIcon style="cursor: help" /></template
                      >{{ t('views.dashboard.desktop.creditIconHint') }}</ui-tooltip
                    >
                  </ui-statistic>
                  <ui-statistic :label="t('views.dashboard.desktop.requestCount')" tabular-nums>
                    {{ myUsage?.range_stats?.requests || 0 }}
                  </ui-statistic>
                  <ui-statistic :label="t('views.dashboard.desktop.errorCount')" tabular-nums>
                    <ui-text :type="(myUsage?.range_stats?.errors || 0) > 0 ? 'error' : 'default'">
                      {{ myUsage?.range_stats?.errors || 0 }}
                    </ui-text>
                  </ui-statistic>
                </div>
                <div class="usage-line">
                  <ui-statistic :label="t('views.dashboard.desktop.systemCreditBalance')" tabular-nums>
                    {{ formatCreditExact(myCreditStatus?.credit_balance || 0)
                    }}<ui-tooltip trigger="hover"
                      ><template #trigger><SparkIcon style="cursor: help" /></template
                      >{{ t('views.dashboard.desktop.creditIconHint') }}</ui-tooltip
                    >
                  </ui-statistic>
                  <ui-statistic :label="t('views.dashboard.desktop.totalGrantedCredit')" tabular-nums>
                    {{ formatCreditExact(myCreditStatus?.credit_total_granted || 0) }}
                  </ui-statistic>
                  <ui-statistic :label="t('views.dashboard.desktop.systemPaidRequests')" tabular-nums>
                    {{ myCreditStatus?.requests || 0 }}
                  </ui-statistic>
                </div>
                <div class="usage-line">
                  <ui-statistic :label="t('views.dashboard.desktop.systemPaid')" tabular-nums>
                    {{
                      formatTokenWithCredit(
                        myQuotaStatus?.sys_paid?.total?.usage?.tokens || 0,
                        myCreditStatus?.credit_used_from_usage || 0,
                      )
                    }}<ui-tooltip trigger="hover"
                      ><template #trigger><SparkIcon style="cursor: help" /></template
                      >{{ t('views.dashboard.desktop.creditIconHint') }}</ui-tooltip
                    >
                  </ui-statistic>
                  <ui-statistic :label="t('views.dashboard.desktop.selfPaid')" tabular-nums>
                    {{
                      formatTokenWithCredit(myQuotaStatus?.self_paid?.total?.usage?.tokens || 0, null, true)
                    }}
                  </ui-statistic>
                </div>
              </div>
            </ui-card>

            <UserRedeemCard />

            <ui-card :title="t('views.dashboard.desktop.byModel')" size="small">
              <ui-data-table
                class="usage-model-table"
                :columns="modelColumnsForTable"
                :data="myUsage?.by_model || []"
                :pagination="false"
                size="small"
                :max-height="300"
              />
            </ui-card>

            <ui-card :title="t('views.dashboard.desktop.byAgent')" size="small">
              <ui-data-table
                :columns="agentColumns"
                :data="myUsage?.by_agent || []"
                :pagination="false"
                size="small"
                :max-height="200"
              />
            </ui-card>
          </div>

          <div class="admin-column">
            <details class="external-desk">
              <summary>{{ t('handoffDesk.title') }}</summary>
              <MCPConnectCard />
            </details>
            <FeedbackCard :is-admin="isAdmin" />
            <AdminRedeemCodeManager v-if="isAdmin" />
          </div>
        </div>

        <!-- 管理员用户管理：数据量大时需要横向空间，独占整行 -->
        <AdminUserManager
          v-if="isAdmin"
          class="admin-user-section"
          :users="allUsers"
          :credit-accounts="userCreditAccounts"
          :usage-rows="allUsersUsage"
          :current-user-id="currentUserId"
          :batch-set-active="batchSetUserActive"
          :batch-delete="batchDeleteUsers"
          @adjust-credit="openCreditAdjustModal"
          @toggle-admin="toggleAdmin"
          @toggle-active="toggleUserActive"
          @delete="deleteUser"
        />
      </ui-spin>
    </div>

    <ui-modal v-model:show="showCreditAdjustModal">
      <ui-card
        style="width: 520px; max-width: calc(100vw - 48px)"
        :title="
          t('views.dashboard.desktop.adjustUserCreditTitle', {
            username: activeCreditUser?.user?.username || '',
          })
        "
        :bordered="false"
        size="huge"
        role="dialog"
        aria-modal="true"
      >
        <ui-form :model="creditAdjustForm" label-placement="top">
          <ui-form-item :label="t('views.dashboard.desktop.creditDelta')">
            <ui-input-number v-model:value="creditAdjustForm.deltaCredit" style="width: 100%" />
          </ui-form-item>
          <ui-form-item :label="t('views.common.remark')">
            <ui-input
              v-model:value="creditAdjustForm.remark"
              :placeholder="t('views.dashboard.desktop.remarkPlaceholder')"
            />
          </ui-form-item>
        </ui-form>

        <template #footer>
          <div style="display: flex; justify-content: flex-end; gap: 12px">
            <ui-button @click="showCreditAdjustModal = false">{{ t('views.common.cancel') }}</ui-button>
            <ui-button type="primary" :loading="creditAdjustSaving" @click="submitCreditAdjust">{{
              t('views.common.save')
            }}</ui-button>
          </div>
        </template>
      </ui-card>
    </ui-modal>

    <ui-modal v-model:show="showPasswordModal">
      <ui-card
        style="width: 440px; max-width: calc(100vw - 48px)"
        :title="t('views.dashboard.desktop.changePassword')"
        :bordered="false"
        size="huge"
        role="dialog"
        aria-modal="true"
      >
        <ui-form :model="passwordForm" label-placement="top">
          <ui-form-item :label="t('views.dashboard.desktop.currentPassword')">
            <ui-input
              v-model:value="passwordForm.currentPassword"
              type="password"
              show-password-on="click"
              :placeholder="t('views.dashboard.desktop.currentPasswordPlaceholder')"
            />
          </ui-form-item>
          <ui-form-item :label="t('views.dashboard.desktop.newPassword')">
            <ui-input
              v-model:value="passwordForm.newPassword"
              type="password"
              show-password-on="click"
              :placeholder="t('views.dashboard.desktop.newPasswordPlaceholder')"
            />
          </ui-form-item>
          <ui-form-item
            :label="t('views.dashboard.desktop.confirmPassword')"
            :feedback="passwordConfirmError"
            :validation-status="passwordConfirmError ? 'error' : undefined"
          >
            <ui-input
              v-model:value="passwordForm.confirmPassword"
              type="password"
              show-password-on="click"
              :placeholder="t('views.dashboard.desktop.confirmPasswordPlaceholder')"
            />
          </ui-form-item>
        </ui-form>

        <template #footer>
          <div style="display: flex; justify-content: flex-end; gap: 12px">
            <ui-button @click="showPasswordModal = false">{{ t('views.common.cancel') }}</ui-button>
            <ui-button
              type="primary"
              :loading="passwordSaving"
              :disabled="!canSubmitPassword"
              @click="handleSubmitPassword"
              >{{ t('views.dashboard.desktop.changePasswordButton') }}</ui-button
            >
          </div>
        </template>
      </ui-card>
    </ui-modal>
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue';
import { useI18n } from 'vue-i18n';
import {
  UiCard,
  UiButton,
  UiIcon,
  UiStatistic,
  UiDataTable,
  UiSpin,
  UiSpace,
  UiText,
  UiPopconfirm,
  UiInputNumber,
  UiInput,
  UiSelect,
  UiRadioGroup,
  UiRadio,
  UiModal,
  UiTooltip,
  UiForm,
  UiFormItem,
  useMessage,
} from '@/components/controls';
import SparkTag from '../../components/share/SparkTag.vue';
import SparkSegment from '../../components/share/SparkSegment.vue';
import OnboardingHelpButton from '../../onboarding/components/OnboardingHelpButton.vue';
import SparkAlert from '../../components/share/SparkAlert.vue';
import SparkIcon from '../../components/share/CreditIcon.vue';
import { Key, RefreshCw, ShieldCheck } from '@lucide/vue';
import MCPConnectCard from '../../components/settings/MCPConnectCard.vue';
import FeedbackCard from '../../components/settings/FeedbackCard.vue';
import AdminRedeemCodeManager from '../../components/settings/AdminRedeemCodeManager.vue';
import UserRedeemCard from '../../components/settings/UserRedeemCard.vue';
import AdminUserManager from '../../components/settings/AdminUserManager.vue';
import { useAdminLogic } from '../../composables/useAdminLogic';
import { changePassword } from '../../services/authService';

const { t } = useI18n();
const message = useMessage();

const {
  loading,
  isAdmin,
  currentUserId,
  myUsage,
  myQuotaStatus,
  myCreditStatus,
  usageRange,
  allUsers,
  allUsersUsage,
  userCreditAccounts,
  showCreditAdjustModal,
  creditAdjustSaving,
  activeCreditUser,
  creditAdjustForm,
  usageRangeLabel,
  refreshData,
  fetchMyUsageOnly,
  modelColumns,
  agentColumns,
  openCreditAdjustModal,
  submitCreditAdjust,
  toggleAdmin,
  toggleUserActive,
  deleteUser,
  batchSetUserActive,
  batchDeleteUsers,
} = useAdminLogic();

const modelColumnsForTable = modelColumns;

const showPasswordModal = ref(false);
const passwordSaving = ref(false);
const passwordForm = ref({
  currentPassword: '',
  newPassword: '',
  confirmPassword: '',
});

const passwordConfirmError = computed(() => {
  if (!passwordForm.value.confirmPassword) return '';
  if (passwordForm.value.newPassword !== passwordForm.value.confirmPassword) {
    return t('views.dashboard.desktop.passwordMismatch');
  }
  return '';
});

const canSubmitPassword = computed(() => {
  return (
    passwordForm.value.currentPassword &&
    passwordForm.value.newPassword &&
    passwordForm.value.confirmPassword &&
    !passwordConfirmError.value &&
    passwordForm.value.newPassword.length >= 6
  );
});

async function handleSubmitPassword() {
  if (!canSubmitPassword.value) return;
  passwordSaving.value = true;
  try {
    await changePassword(passwordForm.value.currentPassword, passwordForm.value.newPassword);
    message.success(t('views.dashboard.desktop.passwordChangeSuccess'));
    passwordForm.value = { currentPassword: '', newPassword: '', confirmPassword: '' };
    showPasswordModal.value = false;
  } catch (e: any) {
    message.error(e.message || t('views.dashboard.desktop.passwordChangeFailed'));
  } finally {
    passwordSaving.value = false;
  }
}

const usageRangeOptions = computed(() => [
  { value: '24h', label: '24h' },
  { value: '7d', label: t('views.dashboard.desktop.rangeWeek') },
  { value: '30d', label: t('views.dashboard.desktop.rangeMonth') },
  { value: 'total', label: t('views.dashboard.desktop.rangeAll') },
]);

function handleUsageRangeChange(v: string) {
  if (v === '24h' || v === '7d' || v === '30d' || v === 'total') {
    usageRange.value = v;
    fetchMyUsageOnly();
  }
}

function formatTokens(value) {
  const num = Number(value) || 0;
  if (num >= 1_000_000) {
    const v = (num / 1_000_000).toFixed(1).replace(/\.0$/, '');
    return `${v}M`;
  }
  if (num >= 1_000) {
    const v = (num / 1_000).toFixed(1).replace(/\.0$/, '');
    return `${v}K`;
  }
  return `${num}`;
}

function formatCredit(value) {
  const num = Number(value) || 0;
  if (Number.isInteger(num)) return `${num}`;
  return `${num.toFixed(2).replace(/0+$/, '').replace(/\.$/, '')}`;
}

function formatCreditExact(value) {
  const num = Number(value) || 0;
  if (Number.isInteger(num)) return `${num}`;
  return `${num.toFixed(2).replace(/0+$/, '').replace(/\.$/, '')}`;
}

function formatTokenWithCredit(tokens, credit, noCredit = false) {
  const tokenText = `${formatTokens(tokens)} Token`;
  if (noCredit) return tokenText;
  return `${tokenText}/${formatCredit(credit || 0)}`;
}
</script>

<style scoped>
.view-container {
  height: 100%;
  width: 100%;
  min-width: 0;
  display: flex;
  flex-direction: column;
  background-color: var(--spark-bg);
}

.header-actions {
  display: flex;
  align-items: center;
  gap: 12px;
}

.content-area {
  flex: 1;
  width: 100%;
  min-width: 0;
  overflow-y: auto;
  overflow-x: hidden;
  padding: 22px clamp(18px, 2.3vw, 56px);
}

.admin-container {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: clamp(24px, 3vw, 64px);
  max-width: 1900px;
  margin-inline: auto;
}
.usage-summary {
  container-type: inline-size;
  color: var(--ink);
}
.usage-line {
  display: grid;
  grid-auto-columns: minmax(0, 1fr);
  grid-auto-flow: column;
  gap: 14px;
  padding: 17px;
  border-bottom: 1px solid var(--spark-border);
}
.usage-line:first-child {
  background: linear-gradient(120deg, var(--soft), transparent);
  border-top: 1px solid var(--rule);
}
.usage-line :deep(.ui-statistic) {
  min-width: 0;
  font-size: 18px;
  font-variant-numeric: tabular-nums;
  overflow-wrap: anywhere;
}
.usage-line:first-child :deep(.ui-statistic) {
  font-size: 22px;
  color: var(--spark-primary);
}
.usage-line :deep(.ui-statistic small) {
  display: block;
  font-size: 14px;
  margin-bottom: 5px;
}
@container (max-width: 480px) {
  .usage-line {
    grid-auto-flow: row;
    grid-template-columns: 1fr 1fr;
  }
  .usage-line > :first-child:nth-last-child(3) {
    grid-column: 1/-1;
  }
}
.admin-column > .ui-card {
  padding: 18px 0;
  margin-block: 0;
  border-radius: 0;
  background: transparent;
}
.admin-column + .admin-column > .ui-card {
  padding-inline: clamp(14px, 1.3vw, 24px);
  background: linear-gradient(150deg, var(--soft), transparent 200px);
  border-top: 1px solid var(--rule);
}
.admin-column :deep(.ui-card-header) {
  flex-wrap: wrap;
  gap: 8px;
}

.admin-user-section {
  max-width: 1900px;
  margin: 16px auto 0;
}

.admin-column {
  display: flex;
  flex-direction: column;
  min-width: 0;
  gap: 16px;
}

.admin-column > * {
  min-width: 0;
  max-width: 100%;
}

.usage-model-table {
  min-width: 0;
}

.usage-model-table :deep(.ui-data-table-th),
.usage-model-table :deep(.ui-data-table-td) {
  white-space: normal;
}

.usage-model-table :deep(.ui-data-table-td__ellipsis) {
  white-space: normal;
}

@media (max-width: 1200px) {
  .admin-container {
    grid-template-columns: 1fr;
  }
}
.external-desk { margin-bottom:18px; border-bottom:1px dashed var(--spark-revision-rule); }
.external-desk summary { cursor:pointer; padding:14px 0; color:var(--spark-revision-mark); }
</style>
