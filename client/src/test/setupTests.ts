import { config } from '@vue/test-utils';

type GlobalWithOptionalDomException = typeof globalThis & {
  DOMException?: typeof DOMException;
};

try {
  localStorage.setItem('spark_locale', 'zh-CN');
} catch {
  // jsdom normally provides localStorage; keep tests resilient in leaner DOM shims.
}

if (!globalThis.requestAnimationFrame) {
  globalThis.requestAnimationFrame = (cb) => setTimeout(cb, 0);
}

if (!globalThis.cancelAnimationFrame) {
  globalThis.cancelAnimationFrame = (id) => clearTimeout(id);
}

if (!globalThis.DOMException) {
  const testGlobal = globalThis as GlobalWithOptionalDomException;
  testGlobal.DOMException = class DOMException extends Error {
    constructor(message = '', name = 'Error') {
      super(message);
      this.name = name;
    }
  } as unknown as typeof DOMException;
}

config.global.stubs = {
  transition: false,
};

// jsdom 没有排版引擎。保留选区 API，让编辑器在弹窗关闭后能恢复焦点。
if (typeof Range!=='undefined' && !Range.prototype.getBoundingClientRect) {
 Range.prototype.getBoundingClientRect = () => new DOMRect()
}
