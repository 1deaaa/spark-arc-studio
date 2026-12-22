/** 从同一组件构建可通过 file 协议打开的独立教学副本。 */
import assert from 'node:assert/strict';
import { JSDOM } from 'jsdom';
import { mkdir, readFile, writeFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { build } from 'vite';
import vue from '@vitejs/plugin-vue';

const src = fileURLToPath(new URL('../src', import.meta.url));
const routes = JSON.parse(await readFile(new URL('../src/examples/fog-harbor/routes.json', import.meta.url), 'utf8'));
const manifest = JSON.parse(await readFile(new URL('../src/examples/fog-harbor/manifest.json', import.meta.url), 'utf8'));
const reader = process.argv.includes('--reader');
const textOnly = process.argv.includes('--text-only');
if (reader) {
  const story = await readFile(new URL('../src/examples/fog-harbor/story.arc', import.meta.url), 'utf8');
  assert.doesNotMatch(story, /<conception\b/i, '请先移除作者构思再制作公开样例');
}
const result = await build({
  configFile: false,
  publicDir: false,
  plugins: [vue(), {
    name: 'optional-demo-art',
    enforce: 'pre',
    load(id) {
      if (reader && id.endsWith('/fog-harbor/manifest.json')) {
        const { title, license, characters, backgrounds } = manifest;
        return JSON.stringify({ title, license, characters, backgrounds });
      }
      if (textOnly && id.includes('/fog-harbor/') && id.endsWith('.svg?url')) return 'export default undefined';
    },
  }],
  resolve: { alias: { '@': src } },
  define: { 'process.env.NODE_ENV': JSON.stringify('production') },
  build: {
    write: false,
    lib: {
      entry: reader ? 'src/examples/fog-harbor/reader.ts' : 'src/examples/fog-harbor/offline.ts',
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
async function verifyReader(doc) {
  assert.equal(doc.querySelector('textarea'), null);
  for (const route of routes) {
    let choice = 0;
    const lines = [];
    for (let i = 0; i < 128; i++) {
      const line = doc.querySelector('article p');
      if (!line) break;
      lines.push(line.textContent);
      const next = doc.querySelector('article .primary') ??
        [...doc.querySelectorAll('article button')].find(button => button.textContent === route.choices[choice]);
      assert.ok(next, route.id);
      if (!next.classList.contains('primary')) choice++;
      next.click();
      await Promise.resolve();
    }
    assert.equal(choice, route.choices.length);
    assert.ok(lines.join('').includes(route.ending));
    assert.equal(doc.querySelector('h2')?.textContent, '终章');
    doc.querySelector('footer button:last-child').click();
    await Promise.resolve();
  }
}

// 在不加载外部资源且没有本地存储的环境，验证发布文件本身可用。
const dom = new JSDOM(html, { url: 'file:///fog-harbor.html', runScripts: 'dangerously' });
try {
  const doc = dom.window.document;
  const language = doc.querySelector('select');
  assert.equal(language.options.length, 4);
  language.value = 'zh-CN';
  language.dispatchEvent(new dom.window.Event('change'));
  await Promise.resolve();
  if (reader) {
    assert.ok(!Object.keys(script.modules).some(id => /\/(routes\.json|workshop\.ts)$/.test(id)));
    for (const marker of [manifest.exercise.rule, manifest.exercise.replacement, ...Object.values(manifest.evidence)]) {
      assert.ok(!html.includes(marker), '读者包混入教学标注');
    }
    await verifyReader(doc);
  } else {
    doc.querySelector('header button').click();
    await Promise.resolve();
    const draft = doc.querySelector('textarea');
    assert.ok(draft.value.length);
    const initial = draft.value;
    doc.querySelector('.actions button').click();
    await Promise.resolve();
    assert.notEqual(draft.value, initial);
    const visits = list => list.reduce((sum, route) => sum + route.visits, 0);
    assert.equal(doc.querySelectorAll('.conflict').length, visits(routes.filter(route => !route.expected.nanxing)));
    doc.querySelector('.actions button:last-child').click();
    await Promise.resolve();
    assert.equal(draft.value, initial);
    assert.equal(doc.querySelectorAll('.valid').length, visits(routes));
  }
} finally {
  dom.window.close();
}
await mkdir('dist-demo', { recursive: true });
const target = `dist-demo/fog-harbor${reader ? '-reader' : ''}${textOnly ? '-text' : ''}.html`;
if (textOnly) assert.ok(!html.includes('data:image/svg'));
await writeFile(target, html);
console.log(target, Buffer.byteLength(html), 'bytes');
