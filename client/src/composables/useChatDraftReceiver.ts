import {onMounted,onBeforeUnmount,type Ref} from 'vue';
import bus,{type ChatDraftRequest} from '@/eventBus';
import {useChatStore} from '@/components/stores/chatStore';
import {useProjectStore} from '@/components/stores/projectStore';

// 停靠栏与悬浮窗各自持有输入框，只允许当前可见的载体接收委托。
export function useChatDraftReceiver(
  actions:{draft:Ref<string>;editingMessageId:Readonly<Ref<unknown>>},
  available:()=>boolean,
  reveal:()=>void,
) {
  const chat=useChatStore();
  const projectStore=useProjectStore();
  function prepareDraft(request:ChatDraftRequest) {
    if (!available() || request.project!==projectStore.currentProject ||
        (chat.activeProjectName && chat.activeProjectName!==request.project) ||
        request.agent!==chat.currentAgentId || chat.sending || chat.loading || actions.editingMessageId.value!=null ||
        chat.runningAgentIds.has(request.agent) || actions.draft.value || !request.text.trim()) return;
    actions.draft.value=request.text;
    reveal();
    request.accept();
  }
  onMounted(()=>bus.on('prepare-chat-draft',prepareDraft));
  onBeforeUnmount(()=>bus.off('prepare-chat-draft',prepareDraft));
}
