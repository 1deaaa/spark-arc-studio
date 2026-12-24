/**
 * 聊天交互 Composable（通用版）
 * 支持主窗口和额外窗口，均通过统一的 chatStore 管理。
 * 
 * @param {Object} adapter - 适配器对象，定义 store 操作抽象
 * @param {Function} adapter.getSending - 返回当前 sending 状态
 * @param {Function} adapter.getHistory - 返回当前 history 数组
 * @param {Function} adapter.send - 发送消息 (text) => Promise
 * @param {Function} adapter.clear - 清空历史 () => Promise
 * @param {Function} adapter.editMessage - 编辑消息 (id, content) => Promise
 * @param {Function} adapter.deleteMessage - 删除消息 (id) => Promise
 * @param {Object} options - 可选配置
 * @param {Ref} options.listRef - 桌面端消息列表 ref（ChatMessageList 组件 ref）
 * @param {Ref} options.mobileListRef - 移动端消息列表 ref
 */
import { ref, computed, watch, nextTick, onUnmounted, onMounted } from 'vue';
import bus from '@/eventBus';
import {
    CHAT_LAYOUT_FOLLOW_EVENT,
    type ChatLayoutFollowDetail,
} from '@/components/chat/chatScrollEvents';

type MessageId = string | number;

interface ChatLikeMessage {
    id?: MessageId | null;
    clientId?: MessageId | null;
    content?: string;
    role?: string;
}

interface ChatActionsAdapter {
    getSending: () => boolean;
    getHistory?: () => ChatLikeMessage[] | null | undefined;
    send: (text: string) => Promise<unknown>;
    stop?: () => Promise<unknown>;
    clear: () => Promise<unknown>;
    editMessage: (id: MessageId, content: string) => Promise<unknown>;
    deleteMessage: (id: MessageId) => Promise<unknown>;
}

interface RefLike<T> {
    value: T;
}

interface UseChatActionsOptions {
    listRef?: RefLike<unknown>;
    mobileListRef?: RefLike<unknown>;
    getEditScopeKey?: (() => string) | null;
}

function hasPersistedMessageId(messageId: unknown): messageId is MessageId {
    return messageId !== null && messageId !== undefined && String(messageId).trim() !== '';
}

function getMutableMessageId(message: ChatLikeMessage | null | undefined): MessageId | null {
    if (!message || typeof message !== 'object') return null;
    if (hasPersistedMessageId(message.id)) return message.id;
    if (hasPersistedMessageId(message.clientId)) return message.clientId;
    return null;
}

export function useChatActions(adapter: ChatActionsAdapter, options: UseChatActionsOptions = {}) {
    const {
        listRef = ref(null),
        mobileListRef = ref(null),
        getEditScopeKey = null,
    } = options;

    const draft = ref('');
    const editingMessageId = ref<MessageId | null>(null);
    const editingContent = ref('');

    const thinkingSeconds = ref(0);
    let thinkingTimer: ReturnType<typeof setInterval> | null = null;

    // 智能自动下滑：用户上滚会暂停当前回复，手动回到底部后恢复跟随。
    const autoScrollEnabled = ref(true);
    const SCROLL_BOTTOM_THRESHOLD = 60; // 距底部多少像素内视为"在底部"
    let programmaticScrollUntil = 0;
    let userScrollIntentUntil = 0;
    let currentResponseInterrupted = false;
    let scrollBindingActive = false;
    let scrollListeners: Array<{ el: HTMLElement; handler: () => void }> = [];
    let intentListeners: Array<{ el: HTMLElement; type: 'wheel' | 'touchmove' | 'pointermove'; handler: (event: Event) => void }> = [];
    let contentResizeObservers: ResizeObserver[] = [];
    let resizeScrollFrame: number | null = null;
    let layoutFollowFrame: number | null = null;
    let layoutFollowUntil = 0;
    let layoutFollowListeners: Array<{ el: HTMLElement; handler: EventListener }> = [];
    const lastKnownScrollTop = new WeakMap<HTMLElement, number>();

    /** 判断元素是否滚动到接近底部 */
    function isNearBottom(el: { scrollTop?: number; scrollHeight?: number; clientHeight?: number }) {
        if (el.scrollTop == null || el.scrollHeight == null || el.clientHeight == null) return true;
        return el.scrollTop + el.clientHeight >= el.scrollHeight - SCROLL_BOTTOM_THRESHOLD;
    }

    function markProgrammaticScroll() {
        if (typeof performance === 'undefined') return;
        programmaticScrollUntil = performance.now() + 160;
    }

    function isProgrammaticScrollActive() {
        return typeof performance !== 'undefined' && performance.now() < programmaticScrollUntil;
    }

    function markUserScrollIntent() {
        if (typeof performance === 'undefined') return;
        userScrollIntentUntil = performance.now() + 800;
    }

    function isUserScrollIntentActive() {
        return typeof performance !== 'undefined' && performance.now() < userScrollIntentUntil;
    }

    function interruptCurrentResponse() {
        if (!adapter.getSending()) return;
        currentResponseInterrupted = true;
        autoScrollEnabled.value = false;
        stopLayoutFollow();
    }

    function nowMs() {
        return typeof performance !== 'undefined' ? performance.now() : Date.now();
    }

    function stopLayoutFollow() {
        layoutFollowUntil = 0;
        if (layoutFollowFrame === null) return;
        if (typeof cancelAnimationFrame === 'function') cancelAnimationFrame(layoutFollowFrame);
        else clearTimeout(layoutFollowFrame);
        layoutFollowFrame = null;
    }

    function scheduleLayoutFollow(durationMs = 0) {
        if (!adapter.getSending() || currentResponseInterrupted || !autoScrollEnabled.value) return;
        layoutFollowUntil = Math.max(layoutFollowUntil, nowMs() + Math.max(0, durationMs));
        if (layoutFollowFrame !== null) return;

        const schedule = typeof requestAnimationFrame === 'function'
            ? requestAnimationFrame
            : (callback: FrameRequestCallback) => window.setTimeout(() => callback(nowMs()), 16);
        const follow = () => {
            layoutFollowFrame = null;
            if (!adapter.getSending() || currentResponseInterrupted || !autoScrollEnabled.value) {
                layoutFollowUntil = 0;
                return;
            }
            applyScrollToBottom();
            if (nowMs() < layoutFollowUntil) {
                layoutFollowFrame = schedule(follow);
            } else {
                layoutFollowUntil = 0;
            }
        };
        layoutFollowFrame = schedule(follow);
    }

    /** 为滚动容器绑定 scroll 事件，检测用户上滚 */
    function bindScrollListeners() {
        if (!scrollBindingActive) return;
        // 先清理旧监听
        removeScrollListeners();
        const refs = [listRef, mobileListRef];
        const boundElements = new Set<HTMLElement>();
        for (const sourceRef of refs) {
            const el = resolveEl(sourceRef) as HTMLElement | undefined;
            if (!el || boundElements.has(el)) continue;
            boundElements.add(el);
            lastKnownScrollTop.set(el, el.scrollTop);
            const handler = () => {
                const previousScrollTop = lastKnownScrollTop.get(el) ?? el.scrollTop;
                const currentScrollTop = el.scrollTop;
                const movedUp = currentScrollTop < previousScrollTop - 1;
                const userIntentActive = isUserScrollIntentActive();
                const programmaticScrollActive = isProgrammaticScrollActive();
                lastKnownScrollTop.set(el, currentScrollTop);

                // 明确的向上滚动优先于“接近底部”阈值：即使只离底部几像素，
                // 也必须尊重用户的阅读位置，不能被后续布局更新拉回底部。
                if (userIntentActive && movedUp) {
                    if (adapter.getSending()) {
                        interruptCurrentResponse();
                    } else {
                        autoScrollEnabled.value = false;
                    }
                    return;
                }

                if (
                    adapter.getSending()
                    && userIntentActive
                    && !isNearBottom(el)
                ) {
                    interruptCurrentResponse();
                    return;
                }
                if (programmaticScrollActive && !userIntentActive) return;
                if (isNearBottom(el)) {
                    currentResponseInterrupted = false;
                    autoScrollEnabled.value = true;
                    return;
                }
                // 流式期间，编辑截断和推理块展开等布局变化也会触发 scroll；
                // 没有明确滚动手势时不能把它们当成用户上滚。
                if (adapter.getSending()) return;
                if (!autoScrollEnabled.value) return;
                autoScrollEnabled.value = false;
            };
            el.addEventListener('scroll', handler, { passive: true });
            scrollListeners.push({ el, handler });

            const intentHandler = (event: Event) => {
                if (event.type === 'pointermove' && Number((event as PointerEvent).buttons || 0) === 0) return;
                markUserScrollIntent();
                if (event.type === 'wheel' && Number((event as WheelEvent).deltaY) < 0) {
                    // wheel 事件先于 scroll 事件到达；先关闭自动跟随，避免小幅上滚
                    // 仍落在底部阈值内时被后续 ResizeObserver/history watcher 拉回。
                    autoScrollEnabled.value = false;
                    if (adapter.getSending()) {
                        interruptCurrentResponse();
                    }
                }
            };
            el.addEventListener('wheel', intentHandler, { passive: true });
            el.addEventListener('touchmove', intentHandler, { passive: true });
            el.addEventListener('pointermove', intentHandler, { passive: true });
            intentListeners.push(
                { el, type: 'wheel', handler: intentHandler },
                { el, type: 'touchmove', handler: intentHandler },
                { el, type: 'pointermove', handler: intentHandler },
            );

            const layoutFollowHandler: EventListener = (event) => {
                const detail = (event as CustomEvent<ChatLayoutFollowDetail>).detail;
                // 用户主动翻看过程时，展开动画引起的高度变化不能把视口拽回末尾。
                if (detail?.intent === 'inspect') {
                    autoScrollEnabled.value = false;
                    interruptCurrentResponse();
                    return;
                }
                if (detail?.intent === 'latest') {
                    scrollToBottom(true);
                    return;
                }
                scheduleLayoutFollow(Number(detail?.durationMs || 0));
            };
            el.addEventListener(CHAT_LAYOUT_FOLLOW_EVENT, layoutFollowHandler);
            layoutFollowListeners.push({ el, handler: layoutFollowHandler });

            // 消息内容的高度变化不一定伴随 history 变化（例如思考块首次展开、延迟 Markdown
            // 渲染或工具详情展开），因此观察内容层并在布局稳定后继续跟随底部。
            if (typeof ResizeObserver !== 'undefined') {
                const content = el.querySelector?.('.chat-list-content') as HTMLElement | null;
                if (content) {
                    const observer = new ResizeObserver(() => {
                        if (
                            currentResponseInterrupted
                            || !autoScrollEnabled.value
                        ) return;
                        if (resizeScrollFrame !== null) return;
                        const schedule = typeof requestAnimationFrame === 'function'
                            ? requestAnimationFrame
                            : (callback: FrameRequestCallback) => window.setTimeout(() => callback(Date.now()), 0);
                        resizeScrollFrame = schedule(() => {
                            resizeScrollFrame = null;
                            scrollToBottom();
                        });
                    });
                    observer.observe(content);
                    contentResizeObservers.push(observer);
                }
            }
        }
    }

    /** 移除所有 scroll 事件监听 */
    function removeScrollListeners() {
        for (const { el, handler } of scrollListeners) {
            el.removeEventListener('scroll', handler);
        }
        scrollListeners = [];
        for (const { el, type, handler } of intentListeners) {
            el.removeEventListener(type, handler);
        }
        intentListeners = [];
        for (const { el, handler } of layoutFollowListeners) {
            el.removeEventListener(CHAT_LAYOUT_FOLLOW_EVENT, handler);
        }
        layoutFollowListeners = [];
        stopLayoutFollow();
        for (const observer of contentResizeObservers) observer.disconnect();
        contentResizeObservers = [];
        if (resizeScrollFrame !== null) {
            if (typeof cancelAnimationFrame === 'function') cancelAnimationFrame(resizeScrollFrame);
            else clearTimeout(resizeScrollFrame);
            resizeScrollFrame = null;
        }
    }

    // 延迟绑定：等 listRef 对应的 DOM 挂载后再绑定
    onMounted(() => {
        scrollBindingActive = true;
        nextTick(() => {
            bindScrollListeners();
            scrollToBottom(true);
        });
    });

    // 浮窗和移动抽屉会延迟挂载消息列表；流可能早于列表出现，必须在真实 DOM 就绪后补绑。
    watch(
        () => [resolveEl(listRef), resolveEl(mobileListRef)],
        (elements, previousElements) => nextTick(() => {
            bindScrollListeners();
            const hasNewList = elements.some((el, index) => el && el !== previousElements?.[index]);
            if (hasNewList) scrollToBottom(true);
        }),
        { flush: 'post' },
    );

    const lastMessageIsAssistant = computed(() => {
        const history = adapter.getHistory?.() || [];
        if (!history.length) return false;
        return history[history.length - 1]?.role === 'assistant';
    });

    function resolveEl(sourceRef: RefLike<unknown>) {
        let el = (sourceRef as { value?: unknown })?.value as { listRef?: unknown; scrollHeight?: number; scrollTop?: number } | undefined;
        if (el && el.listRef) el = el.listRef as typeof el;
        if (el && el.listRef) el = el.listRef as typeof el;
        return el;
    }

    function applyScrollToBottom() {
        if (adapter.getSending() && currentResponseInterrupted) return;
        if (!autoScrollEnabled.value) return;
        markProgrammaticScroll();
        const desktopEl = resolveEl(listRef);
        if (desktopEl && desktopEl.scrollHeight !== undefined && desktopEl.scrollTop !== undefined) {
            desktopEl.scrollTop = desktopEl.scrollHeight;
            if (desktopEl instanceof HTMLElement) lastKnownScrollTop.set(desktopEl, desktopEl.scrollTop);
        }
        const mobileEl = resolveEl(mobileListRef);
        if (mobileEl && mobileEl.scrollHeight !== undefined && mobileEl.scrollTop !== undefined) {
            mobileEl.scrollTop = mobileEl.scrollHeight;
            if (mobileEl instanceof HTMLElement) lastKnownScrollTop.set(mobileEl, mobileEl.scrollTop);
        }
    }

    function scrollToBottom(force = false) {
        if (force) {
            currentResponseInterrupted = false;
            autoScrollEnabled.value = true;
        }
        nextTick(() => {
            applyScrollToBottom();
            // 面板进入、思考块展开等场景可能在当前 tick 之后才完成布局，再补一帧。
            if (typeof requestAnimationFrame === 'function') requestAnimationFrame(applyScrollToBottom);
            else window.setTimeout(applyScrollToBottom, 0);
        });
    }

    function formatObject(v: unknown) {
        try {
            return JSON.stringify(v, null, 2);
        } catch {
            return String(v);
        }
    }

    function cancelEdit() {
        editingMessageId.value = null;
        editingContent.value = '';
    }

    watch(() => adapter.getSending(), (isSending) => {
        if (isSending) {
            thinkingSeconds.value = 0;
            thinkingTimer = setInterval(() => {
                thinkingSeconds.value++;
            }, 1000);
            // AI 开始新回复时恢复自动下滑
            currentResponseInterrupted = false;
            autoScrollEnabled.value = true;
            scrollToBottom(true);
            // 延迟重新绑定 scroll 监听（DOM 可能刚挂载）
            nextTick(() => bindScrollListeners());
            return;
        }
        if (thinkingTimer) {
            clearInterval(thinkingTimer);
            thinkingTimer = null;
        }
        thinkingSeconds.value = 0;
    });

    watch(
        () => (typeof getEditScopeKey === 'function' ? String(getEditScopeKey() || '') : ''),
        () => {
            cancelEdit();
        }
    );

    watch(
        () => adapter.getHistory?.(),
        (history) => {
            const editingId = editingMessageId.value;
            if (editingId === null || editingId === undefined) return;
            const list = Array.isArray(history) ? history : [];
            const exists = list.some(item => {
                const itemId = getMutableMessageId(item);
                return hasPersistedMessageId(itemId) && String(itemId) === String(editingId);
            });
            if (!exists) {
                cancelEdit();
            }
        }
    );

    function onDraftKeydown(e: KeyboardEvent) {
        if (e.key === 'Enter' && (e.shiftKey || e.ctrlKey) && !e.altKey && !e.metaKey) {
            e.preventDefault();
            send();
        }
    }

    async function send() {
        if (adapter.getSending?.()) return;
        const msg = draft.value;
        if (!msg.trim()) return;
        draft.value = '';
        await adapter.send(msg);
        await nextTick();
        scrollToBottom();
    }

    async function stop() {
        if (!adapter.stop) return;
        await adapter.stop();
    }

    async function clear() {
        if (adapter.getSending?.()) {
            bus.emit('toast', { type: 'info', message: '请等待当前回复完成后再清空' });
            return;
        }
        cancelEdit();
        await adapter.clear();
    }

    function startEdit(message: ChatLikeMessage) {
        if (adapter.getSending?.()) {
            bus.emit('toast', { type: 'info', message: '请等待当前回复完成后再编辑' });
            return;
        }
        const messageId = getMutableMessageId(message);
        if (!hasPersistedMessageId(messageId)) {
            bus.emit('toast', { type: 'info', message: '消息标识无效，暂时无法编辑' });
            return;
        }
        editingMessageId.value = messageId;
        editingContent.value = String(message?.content || '');
    }

    function onEditKeydown(e: KeyboardEvent, id: MessageId | null | undefined) {
        if (e.key === 'Enter' && (e.shiftKey || e.ctrlKey) && !e.altKey && !e.metaKey) {
            e.preventDefault();
            void saveEdit(id);
        } else if (e.key === 'Escape') {
            cancelEdit();
        }
    }

    async function saveEdit(id: MessageId | null | undefined) {
        if (adapter.getSending?.()) {
            bus.emit('toast', { type: 'info', message: '请等待当前回复完成后再保存编辑' });
            return;
        }
        if (!hasPersistedMessageId(id)) {
            bus.emit('toast', { type: 'warning', message: '该消息标识无效，暂时无法编辑' });
            return;
        }

        const content = editingContent.value;
        if (!content.trim()) return;

        editingMessageId.value = null;
        editingContent.value = '';

        try {
            await runEditedMessage(id, content);
        } catch (error: unknown) {
            editingMessageId.value = id;
            editingContent.value = content;
            throw error;
        }
    }

    async function deleteMsg(id: MessageId | null | undefined) {
        if (!hasPersistedMessageId(id)) {
            bus.emit('toast', { type: 'info', message: '消息标识无效，暂时无法删除' });
            return;
        }
        await adapter.deleteMessage(id);
    }

    /** 重试：用原内容重新发送，触发重新生成 */
    async function retryMsg(id: MessageId | null | undefined, content: string) {
        if (adapter.getSending?.()) {
            bus.emit('toast', { type: 'info', message: '请等待当前回复完成后再重试' });
            return;
        }
        if (!hasPersistedMessageId(id)) {
            bus.emit('toast', { type: 'info', message: '消息标识无效，暂时无法重试' });
            return;
        }
        if (!content?.trim()) return;
        // 通过 editMessage 触发重新生成（保持原内容不变），并立即恢复自动跟随。
        await runEditedMessage(id, content);
    }

    async function runEditedMessage(id: MessageId, content: string) {
        const request = adapter.editMessage(id, content);
        // editMessage 会在 Promise 完成前删除旧回复并创建新回复占位，
        // 请求启动后立即恢复本轮自动跟随，不能等整段重新生成结束。
        scrollToBottom(true);
        await request;
    }

    onUnmounted(() => {
        scrollBindingActive = false;
        if (thinkingTimer) {
            clearInterval(thinkingTimer);
        }
        removeScrollListeners();
    });

    return {
        draft,
        editingMessageId,
        editingContent,
        thinkingSeconds,
        lastMessageIsAssistant,
        scrollToBottom,
        formatObject,
        onDraftKeydown,
        send,
        stop,
        clear,
        startEdit,
        cancelEdit,
        onEditKeydown,
        saveEdit,
        deleteMsg,
        retryMsg,
    };
}
