// JSON 数据节点也会被 HTML 解析器识别结束标签。使用回调，原文中的 $& 等符号保持字面含义。
export function offlineDocument(template: string, payload: object) {
  const json = JSON.stringify(payload).replace(/</g, '\\u003c');
  return template.replace('<!--SPARKARC_DATA-->', () => json);
}
