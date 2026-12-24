import { ref, watch, onBeforeUnmount, type ComputedRef } from 'vue';
import { useDialog, useMessage } from '@/components/controls';
import { useI18n } from 'vue-i18n';
import { fetchWithAuth } from '@/services/api';

type Point = { id: string; version: string; state: 'installing' | 'installed' | 'undoing' };
type Plan = { token: string; presentation: boolean };

export function useVersionRestore(project: ComputedRef<string | null>) {
  const dialog = useDialog();
  const message = useMessage();
  const { t } = useI18n();
  const point = ref<Point | null>(null);
  const restoring = ref(false);
  let generation = 0;
  const url = () => '/api/versions/' + encodeURIComponent(project.value || '') + '/restore-point';

  async function refresh(epoch: number) {
    if (!project.value || epoch !== generation) return;
    try {
      const response = await fetchWithAuth(url());
      if (!response.ok) throw new Error();
      const data: Point | null = await response.json();
      if (generation === epoch) point.value = data;
    } catch {
      if (generation === epoch) message.warning(t('components.versionManager.pointFailed'));
    }
  }

  watch(project, () => {
    point.value = null;
    restoring.value = false;
    void refresh(++generation);
  }, { immediate: true, flush: 'sync' });
  onBeforeUnmount(() => { generation++; });

  async function submit(epoch: number, path: string, token?: string) {
    if (epoch !== generation || restoring.value) return;
    restoring.value = true;
    try {
      const response = await fetchWithAuth(path, {
        method: 'POST',
        ...(token ? { headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ token }) } : {}),
      });
      if (epoch !== generation) return;
      if (response.status === 409) message.warning(t('components.versionManager.restoreConflict'));
      else if (response.ok) message.success(t('components.versionManager.restoreSuccess'));
      else message.error(t('components.versionManager.restoreFailed'));
    } catch {
      if (generation === epoch) message.error(t('components.versionManager.restoreFailed'));
    } finally {
      await refresh(epoch);
      if (generation === epoch) restoring.value = false;
    }
  }

  async function preview(ver: { id: string; version_name: string }) {
    if (restoring.value || !project.value) return;
    const epoch = generation;
    const path = '/api/versions/' + encodeURIComponent(ver.id) + '/restore';
    restoring.value = true;
    try {
      const response = await fetchWithAuth(path + '-plan');
      if (!response.ok) throw new Error();
      const plan: Plan = await response.json();
      if (!plan?.token || typeof plan.presentation !== 'boolean') throw new Error();
      if (generation !== epoch) return;
      dialog.warning({
        title: ver.version_name,
        content: plan.presentation ? t('components.versionManager.confirmRestore') : t('components.versionManager.databaseOnly'),
        positiveText: t('components.versionManager.restoreToThisVersion'),
        negativeText: t('views.common.cancel'),
        onPositiveClick: () => submit(epoch, path, plan.token),
      });
    } catch {
      if (generation === epoch) message.error(t('components.versionManager.restoreFailed'));
    } finally {
      if (generation === epoch) restoring.value = false;
    }
  }

  function undo() {
    if (!point.value || restoring.value) return;
    const epoch = generation;
    const path = url() + '/' + encodeURIComponent(point.value.id) + '/undo';
    dialog.warning({
      title: t('components.versionManager.undoRestore'),
      content: t('components.versionManager.confirmUndo'),
      positiveText: t('common.confirm'),
      negativeText: t('views.common.cancel'),
      onPositiveClick: () => submit(epoch, path),
    });
  }

  return { point, restoring, preview, undo };
}
