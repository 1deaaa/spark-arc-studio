// 配对码只在内存里用于双方验证，不进 URL、工作台账号或项目存档。
export function linkPort(code:string) {
  const match=/^([1-9]\d{3,4})-[a-f0-9]{32}$/.exec(code);
  if (!match || +match[1]>65535 || +match[1]<1024) return null;
  return +match[1];
}

function hex(data:Uint8Array) {
  return Array.from(data,n=>n.toString(16).padStart(2,'0')).join('');
}

export async function linkProof(code:string,challenge:string) {
  if (!linkPort(code) || !/^[a-f0-9]{32}$/.test(challenge)) throw new Error('invalid');
  const secret=Uint8Array.from(code.split('-')[1].match(/../g)!,n=>parseInt(n,16));
  const key=await crypto.subtle.importKey('raw',secret,{name:'HMAC',hash:'SHA-256'},false,['sign','verify']);
  const nonce=hex(crypto.getRandomValues(new Uint8Array(16)));
  const bytes=(role:string)=>new TextEncoder().encode(role+':'+challenge+nonce);
  const answer=nonce+hex(new Uint8Array(await crypto.subtle.sign('HMAC',key,bytes('client'))));
  return {answer, verify:(value:string)=>/^[a-f0-9]{64}$/.test(value) &&
    crypto.subtle.verify('HMAC',key,Uint8Array.from(value.match(/../g)!,n=>parseInt(n,16)),bytes('server'))};
}
