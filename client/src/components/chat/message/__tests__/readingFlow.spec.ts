import { mount } from '@vue/test-utils';
import { describe, it, expect } from 'vitest';
import { i18n } from '@/i18n';
import { getMessageSegments } from '../render';
import { buildReadingFlow } from '../readingFlow';
import ActivityFold from '../ActivityFold.vue';

const thought = { type: 'reasoning', text: '核对时间线', source_agent: 'agent_director' };
const tool = { type: 'tool_trace', tool_name: 'read_worldview', status: 'finished' };
const body = { type: 'text', text: '正文', source_agent: 'agent_director' };

describe('按阅读顺序展示执行记录', () => {
  it('连续正文沿用首段的作者头像，切换作者和完成时停止旧头像的动效', () => {
    const draft = [thought, tool, body];
    expect(buildReadingFlow(draft, true).activeAuthorIndex).toBe(0);
    expect(buildReadingFlow([...draft, { ...body, source_agent: 'agent_critic' }], true).activeAuthorIndex).toBe(3);
    expect(buildReadingFlow(draft, false).activeAuthorIndex).toBe(-1);
  });
  it('仅归并连续过程，保留正文、跨代理切换、上下文和原始索引', () => {
    const segments = [
      thought,
      tool,
      { type: 'text', text: ' ' },
      tool,
      body,
      tool,
      { type: 'context_compaction' },
      tool,
      { ...body, source_agent: 'agent_scriptwriter' },
    ];
    const flow = buildReadingFlow(segments, true);
    expect(flow.lines.map((line) => line.index)).toEqual([0, 4, 5, 6, 7, 8]);
    expect(flow.lines[0].steps.map((step) => step.index)).toEqual([0, 1, 3]);
    expect(flow.lines.map((line) => line.author).filter(Boolean)).toEqual([
      'agent_director',
      'agent_scriptwriter',
    ]);
    expect(flow.active).toBe(8);
    expect(buildReadingFlow(getMessageSegments({ metadata: { segments } }), false).active).toBe(-1);
  });
  it('并行工具分别标注状态，恢复时不将中断伪装成成功', () => {
    const segments = [{ ...tool, status: 'running' }, tool, { ...tool, tool_error: '拒绝写入' }];
    const live = buildReadingFlow(segments, true);
    expect(live.lines[0].steps.map((s) => s.status)).toEqual(['running', 'finished', 'failed']);
    expect(buildReadingFlow(segments, false).lines[0].steps[0].status).toBe('unconfirmed');
    expect(segments[0].status).toBe('running');
  });
  it('收起时仍报告错误和取消，手动展开后新到的记录不打断阅读', async () => {
    const segments = [
      thought,
      { ...tool, status: 'failed', message: '未找到资料' },
      { ...tool, status: 'cancelled' },
    ];
    const propsFor = (items: typeof segments) => ({
      author: 'agent_director',
      steps: buildReadingFlow(items, true).lines[0].steps,
      active: items.length - 1,
    });
    const wrapper = mount(ActivityFold, { props: propsFor(segments), global: { plugins: [i18n] } });
    expect(wrapper.text()).toContain(i18n.global.t('paper.callFailed', { count: 1 }));
    expect(wrapper.text()).toContain(i18n.global.t('paper.callCancelled', { count: 1 }));
    expect(wrapper.text()).not.toContain('未找到资料');
    await wrapper.get('button').trigger('click');
    expect(wrapper.text()).toContain('未找到资料');
    await wrapper.setProps(propsFor([...segments, tool]));
    expect(wrapper.text()).toContain('未找到资料');
    expect(wrapper.get('button').attributes('aria-expanded')).toBe('true');
  });
});
