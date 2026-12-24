import { shallowReactive } from 'vue';
type Tone = 'warning' | 'success' | 'error' | 'info';
type Confirmation = {
  title?: string;
  content?: any;
  positiveText?: string;
  negativeText?: string;
  onPositiveClick?: () => unknown;
  onNegativeClick?: () => unknown;
  onClose?: () => unknown;
  [key: string]: any;
};
let sequence = 0;
export const prompts = shallowReactive(new Map<number, Confirmation>());
export const notices = shallowReactive(new Map<number, { tone: Tone; content: any }>());
const ask = (p: Confirmation) => {
  const id = ++sequence;
  prompts.set(id, p);
  return { destroy: () => prompts.delete(id) };
};
const notify = (tone: Tone) => (content: any, options?: { duration?: number; [key: string]: any }) => {
  const id = ++sequence,
    destroy = () => notices.delete(id);
  notices.set(id, { tone, content });
  if (options?.duration !== 0) setTimeout(destroy, options?.duration ?? 3500);
  return { destroy };
};
export const useDialog = () => ({ warning: ask, success: ask, error: ask, info: ask });
export const useMessage = () => ({
  success: notify('success'),
  warning: notify('warning'),
  error: notify('error'),
  info: notify('info'),
});
