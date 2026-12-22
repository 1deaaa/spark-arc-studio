import { expect, it, vi } from 'vitest';
import { useLauncherDownload } from './useLauncherDownload';

const invoke = vi.hoisted(() => vi.fn());
vi.mock('@tauri-apps/api/core', () => ({ invoke }));

it('停止请求只发一次，等待下载本身返回取消终态', async () => {
  const flow = useLauncherDownload();
  let finish!: (result: boolean) => void;
  invoke.mockReturnValueOnce(new Promise(resolve => { finish = resolve; })).mockResolvedValueOnce(true);
  const done = flow.download();
  const id = invoke.mock.calls.at(-1)![1].requestId;
  await Promise.all([flow.stop(), flow.stop()]);
  expect(invoke).toHaveBeenLastCalledWith('cancel_launcher_download', { requestId: id });
  expect(flow.downloading.value && flow.stopping.value).toBe(true);
  finish(false);
  expect(await done).toBe(false);
  expect(flow.downloading.value || flow.stopping.value).toBe(false);
});

it('旧下载的停止回执不污染下一次重试，拒绝取消时不提前结束', async () => {
  const flow = useLauncherDownload();
  let reply!: (result: boolean) => void;
  let finish!: (result: boolean) => void;
  invoke.mockResolvedValueOnce(false)
    .mockReturnValueOnce(new Promise(resolve => { reply = resolve; }))
    .mockReturnValueOnce(new Promise(resolve => { finish = resolve; }))
    .mockResolvedValueOnce(false);
  const first = flow.download();
  const delayed = flow.stop();
  await first;
  const second = flow.download();
  reply(false);
  await delayed;
  expect(flow.cancelFailed.value).toBe(false);
  await flow.stop();
  expect(flow.cancelFailed.value && flow.downloading.value).toBe(true);
  finish(true);
  expect(await second).toBe(true);
});
