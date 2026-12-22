import { ref } from 'vue';
import { invoke } from '@tauri-apps/api/core';

/** 只管理启动器安装包下载，源码更新沿用受管部署流程。 */
export function useLauncherDownload() {
  const downloading = ref(false);
  const stopping = ref(false);
  const cancelFailed = ref(false);
  let requestId: string | undefined;

  async function download() {
    if (requestId) throw new Error('启动器正在下载');
    requestId = crypto.randomUUID();
    downloading.value = true;
    cancelFailed.value = false;
    try {
      return await invoke<boolean>('apply_launcher_update', { requestId });
    } finally {
      requestId = undefined;
      downloading.value = stopping.value = cancelFailed.value = false;
    }
  }

  async function stop() {
    if (!requestId || stopping.value) return;
    const id = requestId;
    stopping.value = true;
    cancelFailed.value = false;
    const accepted = await invoke<boolean>('cancel_launcher_download', { requestId: id }).catch(() => false);
    // 迟到的取消回执不能干扰下次下载，最终结果由原下载任务返回。
    if (id === requestId && !accepted) {
      stopping.value = false;
      cancelFailed.value = true;
    }
  }

  return { download, stop, downloading, stopping, cancelFailed };
}
