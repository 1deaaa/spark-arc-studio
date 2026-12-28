import {fetchWithAuth} from './apiClient';
import type {ImageUse} from './imageUse';

// 仅向本项目的素材路由发送凭据。外链、其他项目、查询参数和跳转均不跟随。
function localImage(url:string,project:string) {
  if (!url.startsWith('/api/presentation/') || /[?#\\]/.test(url)) return false;
  const [, , , name, directory, ...parts]=url.split('/');
  try {
    return !!name && decodeURIComponent(name)===project && directory==='assets' && parts.length>0 &&
      parts.every(part=>{
        const value=decodeURIComponent(part);
        return !!value && value!=='.' && value!=='..' && !/[\\/]/.test(value);
      });
  } catch { return false; }
}

async function loadImage(url:string,signal:AbortSignal) {
  const response=await fetchWithAuth(url,{signal,redirect:'error',cache:'no-cache'});
  if (!response.ok) return false;
  const source=URL.createObjectURL(await response.blob());
  try {
    const image=new Image();
    image.src=source;
    await image.decode();
    return true;
  } finally { URL.revokeObjectURL(source); }
}

export async function checkStageImages(rows:ImageUse[],project:string,signal:AbortSignal,
  progress:(completed:number,total:number)=>void) {
  const urls=new Set(rows.map(row=>row.url).filter(Boolean));
  const queue=[...urls].filter(url=>localImage(url,project));
  const total=queue.length;
  const failed=new Set<string>();
  let completed=0;
  progress(0,total);
  async function worker() {
    while (queue.length) {
      signal.throwIfAborted();
      const url=queue.pop()!;
      try {
        if (!await loadImage(url,signal)) failed.add(url);
      } catch { failed.add(url); }
      signal.throwIfAborted();
      progress(++completed,total);
    }
  }
  await Promise.all([worker(),worker()]);
  return {failed,total,skipped:urls.size-total};
}
