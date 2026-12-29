import {fetchWithAuth} from './apiClient';

// 与本机配对共用同一份已预览的请求，不拼接项目、路径或选中句之外的上下文。
export async function reviewThread(payload:string,signal:AbortSignal) {
  const response=await fetchWithAuth('/api/ai/critic/thread',{
    method:'POST', headers:{'Content-Type':'application/json'},body:payload,signal,
  });
  if(!response.ok) throw Error(String(response.status));
  return response.text();
}
