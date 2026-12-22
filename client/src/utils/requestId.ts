// 局域网 HTTP 也可用。一次写入意图生成一个编号，网络重试沿用原编号。
export function newRequestId(): string {
  return Array.from(crypto.getRandomValues(new Uint8Array(16)), b => b.toString(16).padStart(2, '0')).join('');
}
