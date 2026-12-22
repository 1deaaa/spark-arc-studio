import { afterEach, describe, expect, it, vi } from 'vitest';

async function loadFreshRouter(options: { token?: string } = {}) {
  vi.resetModules();
  vi.unstubAllGlobals();
  localStorage.clear();
  localStorage.setItem('spark_locale', 'zh-CN');
  if (options.token) {
    localStorage.setItem('spark_session_token', options.token);
  }
  window.history.replaceState(null, '', '/');
  Object.defineProperty(window, 'matchMedia', {
    writable: true,
    value: vi.fn().mockImplementation((query: string) => ({
      matches: false,
      media: query,
      onchange: null,
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
      addListener: vi.fn(),
      removeListener: vi.fn(),
      dispatchEvent: vi.fn(),
    })),
  });

  const fetchSpy = vi.fn();
  vi.stubGlobal('fetch', fetchSpy);

  const { default: router } = await import('../router');
  return { router, fetchSpy };
}

afterEach(() => {
  vi.unstubAllGlobals();
  vi.resetModules();
  localStorage.clear();
});

describe('router 认证守卫', () => {
  it('有本地 token 时直接放行受保护路由，不阻塞等待用户信息接口', async () => {
    const { router, fetchSpy } = await loadFreshRouter({ token: 'session-token' });

    await router.push('/synopsis');

    expect(router.currentRoute.value.path).toBe('/synopsis');
    expect(fetchSpy).not.toHaveBeenCalled();
  }, 15_000);

  it('游客从根地址直达公开首页，再试写样例无需登录', async () => {
    const { router, fetchSpy } = await loadFreshRouter();
    await router.push('/');
    expect(router.currentRoute.value.name).toBe('ProductHome');
    await router.push('/demo/fog-harbor?edit=1');
    expect(router.currentRoute.value.name).toBe('FogHarbor');
    expect(localStorage.getItem('postLoginUrl')).toBeNull();
    expect(fetchSpy).not.toHaveBeenCalled();
  });

  it('带项目参数的根地址仍保留登录后的返回位置', async () => {
    const { router } = await loadFreshRouter();
    await router.push('/?project=demo');
    expect(router.currentRoute.value.path).toBe('/login');
    expect(localStorage.getItem('postLoginUrl')).toBe('/?project=demo');
  });

  it('没有本地 token 时跳转登录页并记录原目标', async () => {
    const { router, fetchSpy } = await loadFreshRouter();

    await router.push('/synopsis');

    expect(router.currentRoute.value.path).toBe('/login');
    expect(localStorage.getItem('postLoginUrl')).toBe('/synopsis');
    expect(fetchSpy).not.toHaveBeenCalled();
  });
});
