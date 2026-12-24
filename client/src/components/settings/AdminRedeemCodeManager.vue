<template>
  <ui-card :title="t('components.redeemCode.title')" size="small" class="redeem-manager-card">
    <template #header-extra>
      <ui-space>
        <ui-button size="small" @click="showGrantModal = true">
          <template #icon><ui-icon><Gift /></ui-icon></template>
          {{ t('components.redeemCode.grantCredits') }}
        </ui-button>
        <ui-button type="primary" size="small" @click="showCreateModal = true">
          <template #icon><ui-icon><Plus /></ui-icon></template>
          {{ t('components.redeemCode.create') }}
        </ui-button>
      </ui-space>
    </template>

    <p class="redeem-desc">{{ t('components.redeemCode.description') }}</p>

    <div v-if="activeFutureGrants.length" class="active-grants">
      <span class="active-grants-label">{{ t('components.redeemCode.activeFutureGrants') }}</span>
      <div v-for="campaign in activeFutureGrants" :key="campaign.id" class="active-grant-item">
        <span>{{ t('components.redeemCode.futureGrantSummary', { amount: campaign.credit_amount, count: campaign.recipient_count }) }}</span>
        <ui-popconfirm @positive-click="handleRevokeGrant(campaign.id)">
          <template #trigger>
            <ui-button type="error" secondary size="small">
              <template #icon><ui-icon><Ban /></ui-icon></template>
              {{ t('components.redeemCode.stopGrant') }}
            </ui-button>
          </template>
          {{ t('components.redeemCode.stopGrantConfirm') }}
        </ui-popconfirm>
      </div>
    </div>

    <!-- 筛选栏 -->
    <div class="filter-bar">
      <ui-select
        v-model:value="filterStatus"
        :options="statusOptions"
        :placeholder="t('components.redeemCode.filterStatus')"
        size="small"
        clearable
        class="filter-select"
        @update:value="loadCodes"
      />
      <ui-select
        v-model:value="filterType"
        :options="typeOptions"
        :placeholder="t('components.redeemCode.filterType')"
        size="small"
        clearable
        class="filter-select"
        @update:value="() => loadCodes()"
      />
      <ui-button quaternary size="small" @click="() => loadCodes()" :loading="loading">
        <template #icon><ui-icon><RefreshCw /></ui-icon></template>
      </ui-button>
    </div>

    <!-- 兑换码表格 -->
    <ui-spin :show="loading">
      <ui-data-table
        :columns="columns"
        :data="codes"
        :pagination="pagination"
        size="small"
        :max-height="400"
        :scroll-x="820"
        :row-key="(row) => row.id"
      />
    </ui-spin>

    <!-- 创建兑换码弹窗 -->
    <ui-modal v-model:show="showCreateModal" preset="card"
      :title="t('components.redeemCode.createTitle')"
      style="width: 520px; max-width: calc(100vw - 48px);"
      :bordered="false"
      size="huge"
      role="dialog"
      aria-modal="true"
    >
      <ui-form :model="createForm" label-placement="top">
        <ui-form-item :label="t('components.redeemCode.creditAmount')">
          <ui-input-number v-model:value="createForm.credit_amount" :min="1" style="width: 100%" />
        </ui-form-item>
        <ui-form-item :label="t('components.redeemCode.codeType')">
          <ui-radio-group v-model:value="createForm.code_type">
            <ui-space>
              <ui-radio value="single">{{ t('components.redeemCode.typeSingle') }}</ui-radio>
              <ui-radio value="limited">{{ t('components.redeemCode.typeLimited') }}</ui-radio>
              <ui-radio value="per_user">{{ t('components.redeemCode.typePerUser') }}</ui-radio>
            </ui-space>
          </ui-radio-group>
        </ui-form-item>
        <ui-form-item
          v-if="createForm.code_type === 'limited'"
          :label="t('components.redeemCode.maxRedemptions')"
        >
          <ui-input-number v-model:value="createForm.max_redemptions" :min="1" :max="1000000" style="width: 100%" />
        </ui-form-item>
        <ui-form-item :label="t('components.redeemCode.customCode')">
          <ui-input
            v-model:value="createForm.code"
            :placeholder="t('components.redeemCode.customCodePlaceholder')"
            clearable
          />
        </ui-form-item>
        <ui-form-item :label="t('components.redeemCode.batchCount')">
          <ui-input-number v-model:value="createForm.count" :min="1" :max="100" style="width: 100%" />
        </ui-form-item>
        <ui-form-item :label="t('components.redeemCode.remark')">
          <ui-input
            v-model:value="createForm.remark"
            :placeholder="t('components.redeemCode.remarkPlaceholder')"
            clearable
          />
        </ui-form-item>
      </ui-form>

      <template #footer>
        <div style="display: flex; justify-content: flex-end; gap: 12px;">
          <ui-button @click="showCreateModal = false">{{ t('views.common.cancel') }}</ui-button>
          <ui-button type="primary" :loading="creating" @click="handleCreate">{{ t('components.redeemCode.create') }}</ui-button>
        </div>
      </template>
    </ui-modal>

    <ui-modal v-model:show="showGrantModal" preset="card"
      :title="t('components.redeemCode.grantTitle')"
      style="width: 520px; max-width: calc(100vw - 48px);"
      :bordered="false"
      role="dialog"
      aria-modal="true"
    >
      <ui-form :model="grantForm" label-placement="top">
        <ui-form-item :label="t('components.redeemCode.creditAmount')">
          <ui-input-number v-model:value="grantForm.credit_amount" :min="1" style="width: 100%" />
        </ui-form-item>
        <ui-form-item :label="t('components.redeemCode.grantScope')">
          <ui-radio-group v-model:value="grantForm.grant_scope">
            <ui-space vertical>
              <ui-radio value="current_users">{{ t('components.redeemCode.grantCurrentUsers') }}</ui-radio>
              <ui-radio value="future_users">{{ t('components.redeemCode.grantFutureUsers') }}</ui-radio>
            </ui-space>
          </ui-radio-group>
        </ui-form-item>
        <ui-form-item :label="t('components.redeemCode.remark')">
          <ui-input v-model:value="grantForm.remark" :placeholder="t('components.redeemCode.grantRemarkPlaceholder')" clearable />
        </ui-form-item>
      </ui-form>
      <template #footer>
        <div style="display: flex; justify-content: flex-end; gap: 12px;">
          <ui-button @click="showGrantModal = false">{{ t('views.common.cancel') }}</ui-button>
          <ui-popconfirm
            v-if="grantForm.grant_scope === 'current_users'"
            @positive-click="handleCreateGrant"
          >
            <template #trigger>
              <ui-button type="primary" :loading="granting">{{ t('components.redeemCode.grantNow') }}</ui-button>
            </template>
            {{ t('components.redeemCode.grantNowConfirm', { amount: grantForm.credit_amount }) }}
          </ui-popconfirm>
          <ui-button v-else type="primary" :loading="granting" @click="handleCreateGrant">
            {{ t('components.redeemCode.enableGrant') }}
          </ui-button>
        </div>
      </template>
    </ui-modal>

    <!-- 兑换码详情弹窗 -->
    <ui-modal v-model:show="showDetailModal" preset="card"
      :title="t('components.redeemCode.detailTitle')"
      style="width: 600px; max-width: calc(100vw - 48px);"
      :bordered="false"
      size="huge"
      role="dialog"
      aria-modal="true"
    >
      <template v-if="detailData">
        <ui-descriptions label-placement="left" :column="isMobile ? 1 : 2" bordered size="small">
          <ui-descriptions-item :label="t('components.redeemCode.code')">
            <ui-text code>{{ detailData.code }}</ui-text>
          </ui-descriptions-item>
          <ui-descriptions-item :label="t('components.redeemCode.creditAmount')">
            {{ detailData.credit_amount }}<SparkIcon />
          </ui-descriptions-item>
          <ui-descriptions-item :label="t('components.redeemCode.codeType')">
            {{ codeTypeLabel(detailData.code_type) }}
          </ui-descriptions-item>
          <ui-descriptions-item :label="t('components.redeemCode.redemptionProgress')">
            {{ redemptionProgress(detailData) }}
          </ui-descriptions-item>
          <ui-descriptions-item :label="t('components.redeemCode.status')">
            <SparkTag :type="statusTagType(detailData.status)" size="small">
              {{ statusLabel(detailData.status) }}
            </SparkTag>
          </ui-descriptions-item>
          <ui-descriptions-item :label="t('components.redeemCode.remark')">
            {{ detailData.remark || '-' }}
          </ui-descriptions-item>
          <ui-descriptions-item :label="t('components.redeemCode.createdAt')">
            {{ formatDate(detailData.created_at) }}
          </ui-descriptions-item>
        </ui-descriptions>

        <!-- 使用记录 -->
        <ui-divider style="margin: 12px 0">{{ t('components.redeemCode.usageRecords') }}</ui-divider>
        <ui-data-table
          v-if="detailData.usages && detailData.usages.length"
          :columns="usageColumns"
          :data="detailData.usages"
          :pagination="false"
          size="small"
          :max-height="200"
          scroll-x="400"
        />
        <ui-empty v-else :description="t('components.redeemCode.noUsage')" size="small" />
      </template>

      <template #footer>
        <div style="display: flex; justify-content: flex-end; gap: 12px;">
          <ui-popconfirm v-if="detailData" @positive-click="handleRevoke(detailData.id)">
            <template #trigger>
              <ui-button type="warning">{{ t('components.redeemCode.revoke') }}</ui-button>
            </template>
            {{ t('components.redeemCode.revokeConfirm') }}
          </ui-popconfirm>
          <ui-button @click="showDetailModal = false">{{ t('views.common.cancel') }}</ui-button>
        </div>
      </template>
    </ui-modal>
  </ui-card>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, h } from 'vue';
import { useI18n } from 'vue-i18n';
import {
  useMessage,
  UiButton, UiIcon, UiTag, UiPopconfirm, UiText,
  UiCard, UiSelect, UiSpin, UiDataTable, UiModal,
  UiForm, UiFormItem, UiInputNumber, UiInput,
  UiRadioGroup, UiRadio, UiSpace,
  UiDescriptions, UiDescriptionsItem,
  UiDivider, UiEmpty,
} from '@/components/controls';
import { Ban, Copy, Eye, Gift, Plus, RefreshCw } from '@lucide/vue';
import SparkTag from '../share/SparkTag.vue';
import SparkIcon from '@/components/share/CreditIcon.vue';
import { useMobile } from '@/composables/useMobile';
import {
  listRedeemCodes,
  createRedeemCode,
  getRedeemCodeDetail,
  revokeRedeemCode,
  listCreditGrantCampaigns,
  createCreditGrantCampaign,
  revokeCreditGrantCampaign,
} from '../../services/adminService';

const { t } = useI18n();
const message = useMessage();
const { isMobile } = useMobile();

const loading = ref(false);
const creating = ref(false);
const granting = ref(false);
const codes = ref<any[]>([]);
const total = ref(0);

const filterStatus = ref<string | null>(null);
const filterType = ref<string | null>(null);

const showCreateModal = ref(false);
const showDetailModal = ref(false);
const showGrantModal = ref(false);
const detailData = ref<any>(null);
const grantCampaigns = ref<any[]>([]);

const createForm = ref({
  credit_amount: 1000,
  code_type: 'single',
  code: '',
  remark: '',
  count: 1,
  max_redemptions: 10,
});

const grantForm = ref({
  credit_amount: 1000,
  grant_scope: 'current_users' as 'current_users' | 'future_users',
  remark: '',
});

const activeFutureGrants = computed(() =>
  grantCampaigns.value.filter((campaign) => campaign.grant_scope === 'future_users' && campaign.status === 'active'),
);

const pagination = computed(() => ({
  page: 1,
  pageSize: 20,
  itemCount: total.value,
}));

const statusOptions = computed(() => [
  { label: t('components.redeemCode.statusActive'), value: 'active' },
  { label: t('components.redeemCode.statusRevoked'), value: 'revoked' },
  { label: t('components.redeemCode.statusExhausted'), value: 'exhausted' },
]);

const typeOptions = computed(() => [
  { label: t('components.redeemCode.typeSingle'), value: 'single' },
  { label: t('components.redeemCode.typeLimited'), value: 'limited' },
  { label: t('components.redeemCode.typePerUser'), value: 'per_user' },
]);

function codeTypeLabel(codeType: string) {
  if (codeType === 'single') return t('components.redeemCode.typeSingle');
  if (codeType === 'limited') return t('components.redeemCode.typeLimited');
  return t('components.redeemCode.typePerUser');
}

function redemptionProgress(row: any) {
  const used = Number(row.usage_count ?? row.redemption_count ?? 0);
  return row.max_redemptions == null
    ? t('components.redeemCode.unlimitedProgress', { used })
    : `${used}/${row.max_redemptions}`;
}

function statusLabel(status: string) {
  const map: Record<string, string> = {
    active: t('components.redeemCode.statusActive'),
    revoked: t('components.redeemCode.statusRevoked'),
    exhausted: t('components.redeemCode.statusExhausted'),
  };
  return map[status] || status;
}

function statusTagType(status: string): 'success' | 'danger' | 'warning' | 'default' {
  const map: Record<string, 'success' | 'danger' | 'warning' | 'default'> = {
    active: 'success',
    revoked: 'danger',
    exhausted: 'warning',
  };
  return map[status] || 'default';
}

function formatDate(iso: string | null) {
  if (!iso) return '-';
  return new Date(iso).toLocaleString();
}

function copyCode(code: string) {
  navigator.clipboard.writeText(code).then(() => {
    message.success(t('components.redeemCode.copied'));
  });
}

const columns = computed(() => [
  {
    title: t('components.redeemCode.code'),
    key: 'code',
    width: 200,
    render: (row: any) =>
      h('div', { style: 'display: flex; align-items: center; gap: 4px;' }, [
        h(UiText, { code: true }, () => row.code),
        h(UiButton, {
          quaternary: true,
          size: 'tiny',
          onClick: () => copyCode(row.code),
        }, {
          icon: () => h(UiIcon, null, () => h(Copy)),
        }),
      ]),
  },
  {
    title: t('components.redeemCode.creditAmount'),
    key: 'credit_amount',
    width: 100,
    render: (row: any) => `${row.credit_amount}`,
  },
  {
    title: t('components.redeemCode.codeType'),
    key: 'code_type',
    width: 100,
    render: (row: any) =>
      h(SparkTag, { type: row.code_type === 'per_user' ? 'primary' : 'warning', size: 'tiny' }, () => codeTypeLabel(row.code_type)),
  },
  {
    title: t('components.redeemCode.status'),
    key: 'status',
    width: 90,
    render: (row: any) =>
      h(SparkTag, { type: statusTagType(row.status), size: 'tiny' }, () => statusLabel(row.status)),
  },
  {
    title: t('components.redeemCode.usageCount'),
    key: 'redemption_count',
    width: 100,
    render: (row: any) => redemptionProgress(row),
  },
  {
    title: t('components.redeemCode.createdAt'),
    key: 'created_at',
    width: 140,
    render: (row: any) => formatDate(row.created_at),
  },
  {
    title: t('components.redeemCode.actions'),
    key: 'actions',
    width: 180,
    render: (row: any) =>
      h('div', { style: 'display: flex; gap: 4px;' }, [
        h(UiButton, {
          quaternary: true,
          size: 'tiny',
          onClick: () => handleDetail(row.id),
        }, {
          icon: () => h(UiIcon, null, () => h(Eye)),
        }),
        h(UiPopconfirm, { onPositiveClick: () => handleRevoke(row.id) }, {
          trigger: () => h(UiButton, { quaternary: true, size: 'tiny', type: 'warning' }, {
            icon: () => h(UiIcon, null, () => h(Ban)),
            default: () => t('components.redeemCode.revoke'),
          }),
          default: () => t('components.redeemCode.revokeConfirm'),
        }),
      ].filter(Boolean)),
  },
]);

const usageColumns = computed(() => [
  { title: t('components.redeemCode.userId'), key: 'user_id', width: 120 },
  { title: t('components.redeemCode.creditAmount'), key: 'delta_credit', width: 100 },
  { title: t('components.redeemCode.balanceAfter'), key: 'balance_after', width: 100 },
  { title: t('components.redeemCode.usedAt'), key: 'used_at', width: 160, render: (row: any) => formatDate(row.used_at) },
]);

async function loadCodes(page = 1) {
  loading.value = true;
  try {
    const offset = (page - 1) * 20;
    const data = await listRedeemCodes({
      status: filterStatus.value || undefined,
      code_type: filterType.value || undefined,
      limit: 20,
      offset,
    });
    codes.value = data.items || [];
    total.value = data.total || 0;
  } catch (e: any) {
    message.error(e.message || t('components.redeemCode.loadFailed'));
  } finally {
    loading.value = false;
  }
}

async function handleCreate() {
  creating.value = true;
  try {
    const payload: any = {
      credit_amount: createForm.value.credit_amount,
      code_type: createForm.value.code_type,
      count: createForm.value.count,
    };
    if (createForm.value.code?.trim()) {
      payload.code = createForm.value.code.trim();
    }
    if (createForm.value.remark?.trim()) {
      payload.remark = createForm.value.remark.trim();
    }
    if (createForm.value.code_type === 'limited') {
      payload.max_redemptions = createForm.value.max_redemptions;
    }
    const result = await createRedeemCode(payload);
    const count = Array.isArray(result) ? result.length : 1;
    message.success(t('components.redeemCode.created', { count }));
    showCreateModal.value = false;
    // 重置表单
    createForm.value = { credit_amount: 1000, code_type: 'single', code: '', remark: '', count: 1, max_redemptions: 10 };
    loadCodes();
  } catch (e: any) {
    message.error(e.message || t('components.redeemCode.createFailed'));
  } finally {
    creating.value = false;
  }
}

async function loadGrantCampaigns() {
  try {
    grantCampaigns.value = await listCreditGrantCampaigns();
  } catch (e: any) {
    message.error(e.message || t('components.redeemCode.grantLoadFailed'));
  }
}

async function handleCreateGrant() {
  granting.value = true;
  try {
    const payload = {
      credit_amount: grantForm.value.credit_amount,
      grant_scope: grantForm.value.grant_scope,
      remark: grantForm.value.remark.trim() || undefined,
    };
    const result = await createCreditGrantCampaign(payload);
    const messageKey = payload.grant_scope === 'current_users' ? 'grantCurrentSuccess' : 'grantFutureSuccess';
    message.success(t(`components.redeemCode.${messageKey}`, { count: result.granted_count || 0, amount: result.credit_amount }));
    showGrantModal.value = false;
    grantForm.value = { credit_amount: 1000, grant_scope: 'current_users', remark: '' };
    await loadGrantCampaigns();
  } catch (e: any) {
    message.error(e.message || t('components.redeemCode.grantFailed'));
  } finally {
    granting.value = false;
  }
}

async function handleRevokeGrant(campaignId: number) {
  try {
    await revokeCreditGrantCampaign(campaignId);
    message.success(t('components.redeemCode.grantStopped'));
    await loadGrantCampaigns();
  } catch (e: any) {
    message.error(e.message || t('components.redeemCode.stopGrantFailed'));
  }
}

async function handleDetail(codeId: number) {
  try {
    detailData.value = await getRedeemCodeDetail(codeId);
    showDetailModal.value = true;
  } catch (e: any) {
    message.error(e.message || t('components.redeemCode.detailFailed'));
  }
}

async function handleRevoke(codeId: number) {
  try {
    await revokeRedeemCode(codeId);
    message.success(t('components.redeemCode.revoked'));
    showDetailModal.value = false;
    loadCodes();
  } catch (e: any) {
    message.error(e.message || t('components.redeemCode.revokeFailed'));
  }
}

onMounted(() => {
  loadCodes();
  loadGrantCampaigns();
});
</script>

<style scoped>
.redeem-manager-card {
  border-radius: var(--spark-radius);
}

.redeem-desc {
  margin: 0 0 14px;
  color: var(--spark-text-muted);
  font-size: var(--spark-fs-sm);
  line-height: 1.5;
}

.filter-bar {
  display: flex;
  gap: 8px;
  align-items: center;
  margin-bottom: 12px;
  flex-wrap: wrap;
}

.active-grants {
  margin-bottom: 12px;
  padding: 10px 12px;
  border: 1px solid var(--spark-border);
  border-radius: 6px;
  background: var(--spark-bg-soft);
  font-size: var(--spark-fs-sm);
}

.active-grants-label {
  display: block;
  margin-bottom: 6px;
  color: var(--spark-text-muted);
}

.active-grant-item {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  align-items: center;
}

.filter-select {
  width: 140px;
}

/* 移动端响应式 */
@media (max-width: 640px) {
  .filter-select {
    width: 100%;
    flex: 1;
    min-width: 120px;
  }

  .filter-bar {
    gap: 6px;
  }
}
</style>
