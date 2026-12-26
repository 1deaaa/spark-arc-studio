import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';

import { afterEach, describe, expect, it, onTestFinished, vi } from 'vitest';
import { mount } from '@vue/test-utils';
import { defineComponent, nextTick } from 'vue';
import ChatMessageList from '../ChatMessageList.vue';
import ReasoningSegmentBubble from '../message/ReasoningSegmentBubble.vue';
import * as inkBloom from '../message/inkBloom';
import { i18n } from '@/i18n';
import { CHAT_LAYOUT_FOLLOW_EVENT } from '../chatScrollEvents';

vi.mock('@/components/controls', async () => {
  const actual = await vi.importActual<typeof import('@/components/controls')>('@/components/controls');
  return {
    ...actual,
    useMessage: () => ({
      success: vi.fn(),
      error: vi.fn(),
      warning: vi.fn(),
      info: vi.fn(),
    }),
  };
});

vi.mock('@/components/share/MarkdownRenderer.vue', () => ({
  default: defineComponent({
    name: 'MarkdownRenderer',
    props: {
      content: { type: String, default: '' },
      streaming: { type: Boolean, default: false },
      deferred: { type: Boolean, default: false },
      maxLiveNodes: { type: Number, default: 320 },
    },
    template: '<div class="mock-markdown"><div class="node-slot">{{ content }}</div></div>',
  }),
}));

vi.mock('@/components/share/AgentAvatar.vue', () => ({
  default: defineComponent({
    name: 'AgentAvatar',
    template: '<span class="mock-agent-avatar" />',
  }),
}));

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

describe('ChatMessageList 深度思考块展开性能契约', () => {
  it('相邻两次独立展开换落点，连续相同的随机值也不会将笔触固定在一角', () => {
    vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue(null);
    vi.spyOn(Math, 'random').mockReturnValue(0.5);
    const first = inkBloom.createInkBloom();
    const second = inkBloom.createInkBloom(first.first);
    expect(second.origin).not.toBe(first.origin);
  });

  it('等待回复时将思考图标放在消息盒内部，避免绘制包含裁掉上半部分', () => {
    const wrapper = mount(ChatMessageList, {
      props: { history: [], sending: true, thinkingSeconds: 1 },
      global: {
        plugins: [i18n],
        stubs: {
          UiPopover: defineComponent({ template: '<span><slot name="trigger" /><slot /></span>' }),
          SparkLoaderAnimation: true,
        },
      },
    });

    const pendingMessage = wrapper.find('.thinking-msg');
    expect(pendingMessage.exists()).toBe(true);
    expect(pendingMessage.find('.chat-role').exists()).toBe(true);

    const source = readFileSync(resolve(process.cwd(), 'src/components/chat/ChatMessageList.vue'), 'utf8');
    expect(source).toMatch(/\.thinking-msg,\s*\.retry-msg\s*{\s*padding-top: 12px;/);
    expect(source).toMatch(/\.thinking-msg \.chat-role,\s*\.retry-msg \.chat-role\s*{\s*top: 0;/);
  });

  it('聊天正文使用流式 Markdown，完成后保持完整 DOM 并切回最终态', async () => {
    const history = [
      {
        id: 'user-before-streaming',
        role: 'user',
        content: '用户请求',
      },
      {
        id: 'assistant-streaming',
        role: 'assistant',
        content: '正在生成',
        segments: [{ type: 'text', text: '正在生成', source_agent: 'agent_director' }],
      },
    ];
    const wrapper = mount(ChatMessageList, {
      props: { history, sending: true },
      global: {
        plugins: [i18n],
        stubs: {
          UiButton: defineComponent({ template: '<button><slot /><slot name="icon" /></button>' }),
          UiTooltip: defineComponent({ template: '<span><slot name="trigger" /><slot /></span>' }),
          UiPopover: defineComponent({ template: '<span><slot name="trigger" /><slot /></span>' }),
          UiInput: defineComponent({ template: '<textarea />' }),
          SparkAlert: defineComponent({ template: '<div><slot /></div>' }),
          ContextCompactionSegment: true,
          ToolTraceSegment: true,
        },
      },
    });

    const markdowns = wrapper.findAllComponents({ name: 'MarkdownRenderer' });
    expect(markdowns).toHaveLength(2);
    expect(markdowns.every(renderer => renderer.props('maxLiveNodes') === 0)).toBe(true);
    const markdown = markdowns[1];
    expect(markdown.props('streaming')).toBe(true);

    await wrapper.setProps({ sending: false });
    const completedMarkdowns = wrapper.findAllComponents({ name: 'MarkdownRenderer' });
    expect(completedMarkdowns).toHaveLength(2);
    expect(completedMarkdowns.every(renderer => renderer.props('maxLiveNodes') === 0)).toBe(true);
    expect(completedMarkdowns[1].props('streaming')).toBe(false);
  });

  it('长思考内容展开和收起不会触发递归渲染，并保留 Markdown 渲染', async () => {
    vi.useFakeTimers();
    const longReasoning = Array.from({ length: 260 }, (_, index) => (
      `### 推理段 ${index + 1}\n- 这是用于复现移动端长内容展开的测试文本。\n`
    )).join('\n');

    const wrapper = mount(ChatMessageList, {
      props: {
        history: [
          {
            id: 'assistant-1',
            role: 'assistant',
            content: '',
            segments: [
              {
                type: 'reasoning',
                text: longReasoning,
                source_agent: 'agent_director',
              },
              {
                type: 'text',
                text: '正文已经生成。',
              },
            ],
          },
        ],
        sending: false,
      },
      global: {
        plugins: [i18n],
        stubs: {
          UiButton: defineComponent({ template: '<button><slot /><slot name="icon" /></button>' }),
          UiTooltip: defineComponent({ template: '<span><slot name="trigger" /><slot /></span>' }),
          UiPopover: defineComponent({ template: '<span><slot name="trigger" /><slot /></span>' }),
          UiInput: defineComponent({ template: '<textarea />' }),
          SparkAlert: defineComponent({ template: '<div><slot /></div>' }),
          ContextCompactionSegment: true,
          ToolTraceSegment: true,
        },
      },
    });

    const toggle = wrapper.find('.reasoning-toggle');
    expect(toggle.exists()).toBe(true);
    expect(wrapper.find('.reasoning-bubble .mock-markdown').exists()).toBe(false);

    await toggle.trigger('click');
    await nextTick();
    vi.runOnlyPendingTimers();
    await nextTick();

    const panel = wrapper.find('.reasoning-content-wrapper');
    expect(panel.classes()).toContain('is-expanded');
    expect(wrapper.findAllComponents({ name: 'MarkdownRenderer' }).every(renderer => (
      renderer.props('maxLiveNodes') === 0
    ))).toBe(true);
    expect(wrapper.find('.reasoning-bubble .mock-markdown').text()).toContain('推理段 260');
    expect(wrapper.find('.reasoning-bubble').exists()).toBe(true);
    expect(wrapper.find('.reasoning-block').exists()).toBe(true);
    expect(wrapper.find('.reasoning-bubble').classes()).toContain('reasoning-bubble');

    await toggle.trigger('click');
    await nextTick();
    vi.runOnlyPendingTimers();
    await nextTick();

    expect(wrapper.find('.reasoning-content-wrapper').classes()).not.toContain('is-expanded');
    expect(wrapper.find('.reasoning-bubble .mock-markdown').exists()).toBe(false);
  });

  it('展开动画过程中再次点击可以立即切换为收起状态', async () => {
    vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue(null);
    const ink = { currentTime: 120, playbackRate: 1, play: vi.fn(), cancel: vi.fn(), onfinish: vi.fn() };
    const animate = vi.fn(() => ({ ...ink }));
    vi.stubGlobal('matchMedia', () => ({ matches: false }));
    const wrapper = mount(ChatMessageList, {
      props: {
        history: [
          {
            id: 'assistant-2',
            role: 'assistant',
            content: '',
            segments: [
              {
                type: 'reasoning',
                text: '第一行\n\n第二行\n\n第三行',
                source_agent: 'agent_director',
              },
            ],
          },
        ],
        sending: false,
      },
      global: {
        plugins: [i18n],
        stubs: {
          UiButton: defineComponent({ template: '<button><slot /><slot name="icon" /></button>' }),
          UiTooltip: defineComponent({ template: '<span><slot name="trigger" /><slot /></span>' }),
          UiPopover: defineComponent({ template: '<span><slot name="trigger" /><slot /></span>' }),
          UiInput: defineComponent({ template: '<textarea />' }),
          SparkAlert: defineComponent({ template: '<div><slot /></div>' }),
          ContextCompactionSegment: true,
          ToolTraceSegment: true,
        },
      },
    });

    const toggle = wrapper.find('.reasoning-toggle');
    const content = wrapper.get('.reasoning-content').element;
    const saved = Object.getOwnPropertyDescriptor(HTMLElement.prototype, 'animate');
    Object.defineProperty(HTMLElement.prototype, 'animate', { configurable: true, value: animate });
    onTestFinished(() => {
      if (saved) Object.defineProperty(HTMLElement.prototype, 'animate', saved);
      else Reflect.deleteProperty(HTMLElement.prototype, 'animate');
    });
    await toggle.trigger('click');
    await nextTick();
    const animation = animate.mock.results[0].value;
    const sheet = wrapper.get('.reasoning-sheet').element as HTMLElement;
    const origin = sheet.style.getPropertyValue('--ink-origin');
    expect(origin).not.toBe('');
    expect(toggle.attributes('aria-expanded')).toBe('true');

    await toggle.trigger('click');
    await nextTick();
    expect(toggle.attributes('aria-expanded')).toBe('false');
    expect(wrapper.get('.reasoning-content-wrapper').classes()).not.toContain('is-expanded');
    expect(wrapper.get('.reasoning-content-wrapper').classes()).toContain('is-closing');
    expect(animation.playbackRate).toBeLessThan(0);
    expect(content.textContent).toContain('第三行');

    await toggle.trigger('click');
    await nextTick();
    expect(animation.playbackRate).toBeGreaterThan(0);
    expect(animation.currentTime).toBe(120);
    expect(sheet.style.getPropertyValue('--ink-origin')).toBe(origin);
    expect(animate.mock.contexts.filter(element => element === sheet)).toHaveLength(1);

    await toggle.trigger('click');
    await nextTick();
    animation.onfinish();
    await nextTick();
    expect(content.textContent).toBe('');
    wrapper.unmount();
  });

  it('墨迹退到一半时重开，原文和滚动容器保持挂载，各层从当前进度返回', async () => {
    vi.stubGlobal('matchMedia', () => ({ matches: false }));
    vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue(null);
    const layer = () => ({
      currentTime: 90, playbackRate: 1, play: vi.fn(), cancel: vi.fn(),
    } as unknown as Animation);
    const opening = layer();
    const layers = [layer(), layer(), layer()];
    const press = vi.spyOn(inkBloom, 'pressInk').mockReturnValue({ retreat: layers[0], layers });
    const wrapper = mount(ReasoningSegmentBubble, {
      props: { text: '信箱里的雪' },
      global: { plugins: [i18n] },
    });
    const sheet = wrapper.get('.reasoning-sheet').element;
    Object.defineProperty(sheet, 'animate', { value: () => opening });
    const toggle = wrapper.get('button');
    await toggle.trigger('click');
    await nextTick();
    opening.onfinish?.call(opening, {} as AnimationPlaybackEvent);
    const original = wrapper.get('.mock-markdown').element;
    await toggle.trigger('click');
    await nextTick();
    expect(press).toHaveBeenCalledOnce();
    await toggle.trigger('click');
    await nextTick();
    expect(layers.every(item => item.playbackRate < 0 && item.currentTime === 90)).toBe(true);
    layers[0].onfinish?.call(layers[0], {} as AnimationPlaybackEvent);
    await nextTick();
    expect(wrapper.get('.mock-markdown').element).toBe(original);
    expect(toggle.attributes('aria-expanded')).toBe('true');
    for (const item of layers) expect(item.cancel).toHaveBeenCalled();
    wrapper.unmount();
  });

  it('流式思考首次自动展开，并在正文开始输出后自动收起', async () => {
    vi.useFakeTimers();
    vi.spyOn(window, 'requestAnimationFrame').mockImplementation((callback: FrameRequestCallback) => {
      callback(performance.now());
      return 1;
    });

    const reasoningSegment = {
      type: 'reasoning',
      text: '第一段流式推理\n第二段流式推理',
      source_agent: 'agent_director',
    };
    const layoutFollowListener = vi.fn();
    document.addEventListener(CHAT_LAYOUT_FOLLOW_EVENT, layoutFollowListener, { once: true });

    const wrapper = mount(ChatMessageList, {
      attachTo: document.body,
      props: {
        history: [
          {
            id: 'assistant-4',
            role: 'assistant',
            content: '',
            segments: [reasoningSegment],
          },
        ],
        sending: true,
      },
      global: {
        plugins: [i18n],
        stubs: {
          UiButton: defineComponent({ template: '<button><slot /><slot name="icon" /></button>' }),
          UiTooltip: defineComponent({ template: '<span><slot name="trigger" /><slot /></span>' }),
          UiPopover: defineComponent({ template: '<span><slot name="trigger" /><slot /></span>' }),
          UiInput: defineComponent({ template: '<textarea />' }),
          SparkAlert: defineComponent({ template: '<div><slot /></div>' }),
          ContextCompactionSegment: true,
          ToolTraceSegment: true,
        },
      },
    });

    await nextTick();
    await Promise.resolve();
    await nextTick();
    vi.runOnlyPendingTimers();
    await nextTick();

    expect(wrapper.find('.reasoning-content-wrapper').classes()).toContain('is-expanded');
    expect(layoutFollowListener).toHaveBeenCalledTimes(1);
    expect((layoutFollowListener.mock.calls[0]?.[0] as CustomEvent).detail.durationMs).toBe(0);

    const closeFollowListener = vi.fn();
    document.addEventListener(CHAT_LAYOUT_FOLLOW_EVENT, closeFollowListener, { once: true });

    await wrapper.setProps({
      history: [
        {
          id: 'assistant-4',
          role: 'assistant',
          content: '正文已经开始输出。',
          segments: [
            reasoningSegment,
            {
              type: 'text',
              text: '正文已经开始输出。',
            },
          ],
        },
      ],
      sending: true,
    });

    await nextTick();
    vi.runOnlyPendingTimers();
    await nextTick();

    expect(wrapper.find('.reasoning-content-wrapper').classes()).not.toContain('is-expanded');
    expect(wrapper.find('.reasoning-bubble .mock-markdown').exists()).toBe(false);
    expect(closeFollowListener).toHaveBeenCalledTimes(1);
    expect((closeFollowListener.mock.calls[0]?.[0] as CustomEvent).detail.durationMs).toBe(0);
    wrapper.unmount();
  });

  it('密集思考 chunk 在同一帧只安排一次布局测量', async () => {
    vi.useFakeTimers();
    const rafSpy = vi.spyOn(window, 'requestAnimationFrame').mockImplementation((callback: FrameRequestCallback) => {
      callback(performance.now());
      return 1;
    });
    const makeHistory = (text: string) => [{
      id: 'assistant-coalesced',
      role: 'assistant',
      content: '',
      segments: [{ type: 'reasoning', text, source_agent: 'agent_director' }],
    }];
    const wrapper = mount(ChatMessageList, {
      props: { history: makeHistory('第一段'), sending: true },
      global: {
        plugins: [i18n],
        stubs: {
          UiButton: true,
          UiTooltip: true,
          UiPopover: defineComponent({ template: '<span><slot name="trigger" /><slot /></span>' }),
          UiInput: true,
          SparkAlert: true,
          ContextCompactionSegment: true,
          ToolTraceSegment: true,
        },
      },
    });

    await nextTick();
    await Promise.resolve();
    const queuedFrames: FrameRequestCallback[] = [];
    rafSpy.mockImplementation((callback: FrameRequestCallback) => {
      queuedFrames.push(callback);
      return queuedFrames.length + 10;
    });

    await wrapper.setProps({ history: makeHistory('第一段\n第二段') });
    await wrapper.setProps({ history: makeHistory('第一段\n第二段\n第三段') });
    await wrapper.setProps({ history: makeHistory('第一段\n第二段\n第三段\n第四段') });

    expect(queuedFrames).toHaveLength(1);
  });

  it('Markdown 延迟写入 DOM 后会再次安排贴底，保持最新思考行可见', async () => {
    vi.useFakeTimers();
    const queuedFrames: FrameRequestCallback[] = [];
    vi.spyOn(window, 'requestAnimationFrame').mockImplementation((callback: FrameRequestCallback) => {
      queuedFrames.push(callback);
      return queuedFrames.length;
    });

    let mutationCallback: MutationCallback = () => undefined;
    const observe = vi.fn();
    const disconnect = vi.fn();
    vi.stubGlobal('MutationObserver', class {
      constructor(callback: MutationCallback) {
        mutationCallback = callback;
      }
      observe = observe;
      disconnect = disconnect;
    });

    vi.spyOn(HTMLElement.prototype, 'scrollHeight', 'get').mockImplementation(function getMockScrollHeight(this: HTMLElement) {
      return this.classList?.contains('reasoning-content') ? 240 : 0;
    });

    const wrapper = mount(ChatMessageList, {
      props: {
        history: [{
          id: 'assistant-delayed-markdown',
          role: 'assistant',
          content: '',
          segments: [{ type: 'reasoning', text: '流式推理', source_agent: 'agent_director' }],
        }],
        sending: true,
      },
      global: {
        plugins: [i18n],
        stubs: {
          UiButton: true,
          UiTooltip: true,
          UiPopover: defineComponent({ template: '<span><slot name="trigger" /><slot /></span>' }),
          UiInput: true,
          SparkAlert: true,
          ContextCompactionSegment: true,
          ToolTraceSegment: true,
        },
      },
    });

    await nextTick();
    expect(observe).toHaveBeenCalled();

    while (queuedFrames.length) {
      queuedFrames.shift()?.(performance.now());
      await Promise.resolve();
      await nextTick();
    }

    const content = wrapper.find('.reasoning-content').element as HTMLElement;
    content.scrollTop = 0;
    mutationCallback([], {} as MutationObserver);
    await nextTick();
    expect(queuedFrames).toHaveLength(1);

    queuedFrames.shift()?.(performance.now());
    expect(content.scrollTop).toBe(240);

    wrapper.unmount();
    expect(disconnect).toHaveBeenCalled();
  });

  it('流式思考窗口随内容撑高到五行后保持稳定', async () => {
    vi.useFakeTimers();
    vi.spyOn(window, 'requestAnimationFrame').mockImplementation((callback: FrameRequestCallback) => {
      callback(performance.now());
      return 1;
    });
    const actualGetComputedStyle = window.getComputedStyle.bind(window);
    vi.spyOn(window, 'getComputedStyle').mockImplementation((element: Element) => {
      const style = actualGetComputedStyle(element);
      return new Proxy(style, {
        get(target, property, receiver) {
          if (element.classList?.contains('reasoning-inner')) {
            if (property === 'paddingTop') return '4px';
            if (property === 'paddingBottom') return '8px';
            if (property === 'borderTopWidth') return '1px';
            if (property === 'borderBottomWidth') return '0px';
            if (property === 'lineHeight') return '20px';
            if (property === 'fontSize') return '15px';
          }
          if (element.classList?.contains('reasoning-markdown')) {
            if (property === 'lineHeight') return '20px';
            if (property === 'fontSize') return '15px';
          }
          const value = Reflect.get(target, property, receiver);
          return typeof value === 'function' ? value.bind(target) : value;
        },
      }) as CSSStyleDeclaration;
    });
    vi.spyOn(HTMLElement.prototype, 'scrollHeight', 'get').mockImplementation(function getMockScrollHeight(this: HTMLElement) {
      if (!this.classList?.contains('reasoning-content')) return 0;
      const lineCount = Math.max(1, (this.textContent || '').split('\n').length);
      return (lineCount * 20) + 12;
    });

    const wrapper = mount(ChatMessageList, {
      props: {
        history: [
          {
            id: 'assistant-5',
            role: 'assistant',
            content: '',
            segments: [
              {
                type: 'reasoning',
                text: '第一段流式推理',
                source_agent: 'agent_director',
              },
            ],
          },
        ],
        sending: true,
      },
      global: {
        plugins: [i18n],
        stubs: {
          UiButton: defineComponent({ template: '<button><slot /><slot name="icon" /></button>' }),
          UiTooltip: defineComponent({ template: '<span><slot name="trigger" /><slot /></span>' }),
          UiPopover: defineComponent({ template: '<span><slot name="trigger" /><slot /></span>' }),
          UiInput: defineComponent({ template: '<textarea />' }),
          SparkAlert: defineComponent({ template: '<div><slot /></div>' }),
          ContextCompactionSegment: true,
          ToolTraceSegment: true,
        },
      },
    });

    await nextTick();
    await Promise.resolve();
    await nextTick();
    vi.runOnlyPendingTimers();
    await nextTick();

    const panel = wrapper.find('.reasoning-content-wrapper');
    expect(panel.attributes('style')).toContain('--reasoning-panel-height: 32px');

    await wrapper.setProps({
      history: [
        {
          id: 'assistant-5',
          role: 'assistant',
          content: '',
          segments: [
            {
              type: 'reasoning',
              text: Array.from({ length: 20 }, (_, index) => `第 ${index + 1} 段流式推理`).join('\n'),
              source_agent: 'agent_director',
            },
          ],
        },
      ],
      sending: true,
    });
    await nextTick();
    await nextTick();

    expect(wrapper.find('.reasoning-content-wrapper').attributes('style')).toContain('--reasoning-panel-height: 113px');

    await wrapper.setProps({
      history: [
        {
          id: 'assistant-5',
          role: 'assistant',
          content: '',
          segments: [
            {
              type: 'reasoning',
              text: Array.from({ length: 80 }, (_, index) => `第 ${index + 1} 段流式推理`).join('\n'),
              source_agent: 'agent_director',
            },
          ],
        },
      ],
      sending: true,
    });
    await nextTick();
    await nextTick();

    expect(wrapper.find('.reasoning-content-wrapper').attributes('style')).toContain('--reasoning-panel-height: 113px');
  });

  it('阅读态首帧就能查看全文，不等待多帧测高，也不把 Markdown 的固有占位锁成高度', async () => {
    const frames = vi.spyOn(window, 'requestAnimationFrame').mockImplementation(() => 1);
    const wrapper = mount(ReasoningSegmentBubble, {
      props: { text: '第一行\n\n第二行' },
      global: { plugins: [i18n] },
    });
    const panel = wrapper.get('.reasoning-content-wrapper');
    const content = wrapper.get('.reasoning-content').element;
    const measure = vi.spyOn(content, 'scrollHeight', 'get').mockReturnValue(613);
    await wrapper.get('button').trigger('click');
    await nextTick();
    expect(wrapper.get('button').attributes('aria-expanded')).toBe('true');
    expect(panel.text()).toContain('第二行');
    expect(frames).not.toHaveBeenCalled();
    expect(measure).not.toHaveBeenCalled();
    expect(panel.attributes('style') || '').not.toContain('613px');
    await wrapper.setProps({ text: '真实内容' });
    expect(panel.text()).toBe('真实内容');
    wrapper.unmount();
  });

  it('减少动态效果时直接切换并卸载内容', async () => {
    vi.stubGlobal('matchMedia', () => ({ matches: true }));
    const wrapper = mount(ReasoningSegmentBubble, {
      props: { text: '短思考内容' },
      global: { plugins: [i18n] },
    });
    const animate = vi.fn();
    const content = wrapper.get('.reasoning-content').element;
    Object.defineProperty(wrapper.get('.reasoning-sheet').element, 'animate', { value: animate });
    const toggle = wrapper.get('button');
    await toggle.trigger('click');
    expect(content.textContent).toContain('短思考内容');
    await toggle.trigger('click');
    await nextTick();
    expect(content.textContent).toBe('');
    expect(animate).not.toHaveBeenCalled();
    wrapper.unmount();
  });

  it('多段落思考在阅读时分批渲染，短文仍直接展示', async () => {
    const wrapper = mount(ReasoningSegmentBubble, {
      props: { text: Array.from({ length: 60 }, (_, i) => `第 ${i + 1} 段`).join('\r\n\r\n') },
      global: { plugins: [i18n] },
    });
    await wrapper.get('button').trigger('click');
    const markdown = wrapper.getComponent({ name: 'MarkdownRenderer' });
    expect(markdown.props('deferred')).toBe(true);
    expect(markdown.text()).toContain('第 60 段');
    await wrapper.setProps({ text: '短文' });
    expect(markdown.props('deferred')).toBe(false);
    wrapper.unmount();
  });
});
