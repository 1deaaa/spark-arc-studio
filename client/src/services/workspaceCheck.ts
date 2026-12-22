import { fetchWithAuth, isAuthError } from './apiClient';
import { revision } from '@/examples/fog-harbor/manifest.json';

const fields = {
  storage: ['ready', 'new', 'readonly', 'invalid'],
  sample: ['ready', 'missing', 'invalid', 'mismatch'],
  model: ['configured', 'missing', 'unknown'],
} as const;
type Checks = { [K in keyof typeof fields]: typeof fields[K][number] };
export type Diagnosis = ({ service: 'ready' } & Checks) | { service: 'auth' | 'offline' | 'unavailable' };

export async function diagnose(project: string): Promise<Diagnosis> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 6000);
  try {
    const response = await fetchWithAuth('/api/workspace-check/' + encodeURIComponent(project)
      + '?revision=' + encodeURIComponent(revision), { signal: controller.signal, cache: 'no-store' });
    if (response.status === 403) return { service: 'auth' };
    if (!response.ok) return { service: 'unavailable' };
    const body = await response.json();
    // 仅接受白名单字段和枚举，不透传响应对象或服务端错误文本。
    for (const [key, values] of Object.entries(fields)) {
      if (!(values as readonly string[]).includes(body?.[key])) return { service: 'unavailable' };
    }
    return { service: 'ready', sample: body.sample, model: body.model, storage: body.storage };
  } catch (error) {
    return { service: isAuthError(error) ? 'auth' : error instanceof SyntaxError ? 'unavailable' : 'offline' };
  } finally {
    clearTimeout(timer);
  }
}
