import {createPinia,setActivePinia} from 'pinia';
import {afterEach,expect,it,vi} from 'vitest';
import * as messages from '@/i18n';
import {useLocaleStore} from '../localeStore';
import bus from '@/eventBus';

afterEach(()=>{
  vi.restoreAllMocks();
  localStorage.clear();
  messages.i18n.global.locale.value='zh-CN';
  document.documentElement.lang='zh-CN';
});

it('语言和引导同时就绪，较早的加载结果不能盖过后来选择',async()=>{
  setActivePinia(createPinia());
  const store=useLocaleStore();
  let finish!:()=>void;
  const wait=new Promise<void>(resolve=>{finish=resolve;});
  vi.spyOn(messages,'ensureLocale').mockImplementationOnce(()=>wait);
  const first=store.setLocale('ja');
  await store.setLocale('ko');
  finish();
  await first;
  expect(store.locale).toBe('ko-KR');
  expect(document.documentElement.lang).toBe('ko-KR');
  expect(localStorage.getItem('spark_locale')).toBe('ko-KR');
  expect(messages.i18n.global.te('loadingArt.busy','ko')).toBe(true);
  expect(messages.i18n.global.te('onboarding.common.replayPageGuide','ko-KR')).toBe(true);
});

it('失败时沿用当前语言并允许重试，不覆盖偏好',async()=>{
  setActivePinia(createPinia());
  const store=useLocaleStore();
  await store.setLocale('zh');
  const notice=vi.spyOn(bus,'emit');
  vi.spyOn(messages,'ensureLocale').mockRejectedValueOnce(new Error('offline'));
  await store.setLocale('en');
  expect(store.locale).toBe('zh-CN');
  expect(localStorage.getItem('spark_locale')).toBe('zh-CN');
  expect(notice).toHaveBeenCalledWith('toast',expect.objectContaining({type:'error'}));
  await store.setLocale('en');
  expect(store.locale).toBe('en-US');
});
