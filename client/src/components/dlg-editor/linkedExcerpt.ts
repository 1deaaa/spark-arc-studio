import type { InjectionKey } from 'vue';
import type { PassageImpact } from '@/services/excerptDrafts';

export type LinkedUse = PassageImpact['uses'][number];
export type OpenLinkedExcerpt = (project: string, use: LinkedUse, host: HTMLElement, signal: AbortSignal) =>
  Promise<'returned' | 'cancelled' | 'stale'>;

export const linkedExcerpt: InjectionKey<OpenLinkedExcerpt> = Symbol('linkedExcerpt');
