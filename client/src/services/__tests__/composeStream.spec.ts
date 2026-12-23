import { beforeEach, describe, expect, it, vi } from 'vitest';
import { fetchWithAuth } from '../apiClient';
import { readComposeStream } from '../composeStream';

vi.mock('../apiClient', () => ({ fetchWithAuth: vi.fn() }));

const binding = { projectName: '潮汐', requestId: 'a'.repeat(32), expectedRevision: 'b'.repeat(64) };
const receipt = {
  requestId: binding.requestId, base: binding.expectedRevision, revision: 'c'.repeat(64), status: 'saved',
};
const messages = { failed: '失败', conflict: '冲突', interrupted: '中断' };
const query = vi.mocked(fetchWithAuth);

function read(events: [string, unknown][], update = vi.fn()) {
  const text = events.map(([name, data]) => 'event: ' + name + '\ndata: ' + JSON.stringify(data) + '\n\n').join('');
  return readComposeStream(new Response(text).body!.getReader(), undefined, binding, update, messages);
}

describe('续写保存与恢复', () => {
  beforeEach(() => query.mockReset());

  it('终态之后不再展示预览或发起额外请求', async () => {
    const update = vi.fn();
    await expect(read([['chunk', { text: '预览' }], ['done', { receipt }], ['chunk', {}]], update))
      .resolves.toMatchObject({ receipt });
    expect(update).toHaveBeenCalledTimes(1);
    expect(query).not.toHaveBeenCalled();
  });

  it('预览后断线只读回执，不重发生成', async () => {
    query.mockResolvedValueOnce(Response.json({ receipt }));
    await expect(read([['chunk', { text: '预览' }]])).resolves.toEqual({ receipt, recovered: true });
    expect(query).toHaveBeenCalledExactlyOnceWith('/api/scriptwriter/compose/receipt/' +
      binding.requestId + '?projectName=' + encodeURIComponent(binding.projectName));
  });

  it('错误帧不能被后续完成帧覆盖', async () => {
    await expect(read([['error', { code: 'revision_conflict' }], ['done', { receipt }]])).rejects.toThrow('冲突');
    expect(query).not.toHaveBeenCalled();
  });

  it('空流或不匹配的回执不能证明保存', async () => {
    query.mockResolvedValueOnce(Response.json({ receipt: { ...receipt, base: '' } }));
    await expect(read([])).rejects.toThrow('中断');
  });

  it('取消时保留服务端已确认的提交', async () => {
    query.mockResolvedValueOnce(Response.json({ receipt }));
    await expect(read([['cancelled', {}]])).resolves.toEqual({ receipt, recovered: true });
    query.mockResolvedValueOnce(new Response(null, { status: 404 }));
    await expect(read([['cancelled', {}]])).rejects.toMatchObject({ name: 'AbortError' });
  });
});
