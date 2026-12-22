/** 从同一组件构建可通过 file 协议打开的独立教学副本。 */
import assert from 'node:assert/strict';
import { JSDOM } from 'jsdom';
import { mkdir, readFile, writeFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { build } from 'vite';
import vue from '@vitejs/plugin-vue';

const src = fileURLToPath(new URL('../src', import.meta.url));
const routes = JSON.parse(await readFile(new URL('../src/examples/fog-harbor/routes.json', import.meta.url), 'utf8'));
const textOnly = process.argv.includes('--text-only');
const result = await build({
  configFile: false,
  publicDir: false,
  plugins: [vue(), {
    name: 'optional-demo-art',
    enforce: 'pre',
    load(id) {
      if (textOnly && id.includes('/fog-harbor/') && id.endsWith('.svg?url')) return 'export default undefined';
    },
  }],
  resolve: { alias: { '@': src } },
  define: { 'process.env.NODE_ENV': JSON.stringify('production') },
  build: {
    write: false,
    lib: {
      entry: 'src/examples/fog-harbor/offline.ts',
      name: 'SparkArcDemo',
      formats: ['iife'],
    },
  },
});
const output = [result].flat().flatMap(o => o.output);
const script = output.find(o => o.type === 'chunk');
const style = output.find(o => o.fileName.endsWith('.css'));
if (output.length !== 2 || !script || !style || script.imports.length || script.dynamicImports.length) {
  throw new Error('离线包存在未内联的依赖');
}
const html = `<!doctype html>
<html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>雾港来信 · SparkArc</title>
<style>body{margin:0}${String(style.source).replace(/<\/style/gi, '<\\/style')}</style>
<div id="app"></div><script>${script.code.replace(/<\/script/gi, '<\\/script')}</script></html>`;
// 在不加载外部资源且没有本地存储的环境，验证发布文件本身可用。
const dom = new JSDOM(html, { url: 'file:///fog-harbor.html', runScripts: 'dangerously' });
try {
  const doc = dom.window.document;
  const language = doc.querySelector('select');
  assert.equal(language.options.length, 4);
  language.value = 'zh-CN';
  language.dispatchEvent(new dom.window.Event('change'));
  await Promise.resolve();
  doc.querySelector('header button').click();
  await Promise.resolve();
  const draft = doc.querySelector('textarea');
  assert.ok(draft.value.length);
  const initial = draft.value;
  doc.querySelector('.actions button').click();
  await Promise.resolve();
  assert.notEqual(draft.value, initial);
  assert.equal(doc.querySelectorAll('.conflict').length, routes.filter(route => !route.expected.nanxing).length);
  doc.querySelector('.actions button:last-child').click();
  await Promise.resolve();
  assert.equal(draft.value, initial);
  assert.equal(doc.querySelectorAll('.valid').length, routes.length);
} finally {
  dom.window.close();
}
await mkdir('dist-demo', { recursive: true });
const target = textOnly ? 'dist-demo/fog-harbor-text.html' : 'dist-demo/fog-harbor.html';
if (textOnly) assert.ok(!html.includes('data:image/svg'));
await writeFile(target, html);
console.log(target, Buffer.byteLength(html), 'bytes');
