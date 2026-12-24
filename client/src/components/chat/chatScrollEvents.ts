export const CHAT_LAYOUT_FOLLOW_EVENT = 'spark-chat-layout-follow';

export interface ChatLayoutFollowDetail {
  durationMs?: number;
  intent?: 'inspect' | 'latest';
}
