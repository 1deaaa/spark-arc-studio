import mitt from 'mitt';
import type { InspirationBindChangedPayload } from '@/services/aiContracts';

// 统一应用内事件：
// 'scene-selected' | 'ai-append-text'
export type CancelLoadingPayload = {
	scope?: string;
	target?: string;
	reason?: string;
};

export type GlobalLoadingPayload = {
	show: boolean;
	scope?: string;
	target?: string;
	text?: string;
	canCancel?: boolean;
	progress?: string;
	statsEnabled?: boolean;
	secondaryText?: string;
	secondaryVisible?: boolean;
	secondaryMode?: 'output' | 'elapsed' | 'tool_elapsed' | string;
	statsChars?: number;
	statsSpeed?: number;
	statsLabel?: string;
} & Record<string, unknown>;

export type ChatDraftRequest = {
  project:string;
  agent:string;
  text:string;
  accept:()=>void;
};

type AppEventMap = {
  'worldview-reviewed': { project:string };
  'character-reviewed': { project: string; id: string };
  'prepare-chat-draft': ChatDraftRequest;
	'cancel-loading': CancelLoadingPayload;
	'global-loading': GlobalLoadingPayload;
	'inspiration-bind-changed': InspirationBindChangedPayload;
	[key: string]: unknown;
};

export const bus = mitt<AppEventMap>();

export default bus;
