import { fetchWithAuth, resolveApiUrl } from './apiClient';
import type { ReaderCopy } from './readingLetter';

export interface LinkSnapshot { title:string; question:string; color:string; passage:ReaderCopy }
export interface ReadingLink { id:string; title:string; created?:string; expires:string; expired:boolean; revoked:boolean; reviewed:boolean }
export interface LinkList { disabled:boolean; review:boolean; links:ReadingLink[] }
const path = '/api/reading-links';

async function request<T>(url:string, init?:RequestInit):Promise<T> {
  const response = await fetchWithAuth(url,init);
  if (!response.ok) {
    const detail = (await response.json().catch(() => null))?.detail;
    throw new Error(typeof detail === 'string' ? detail : 'failed');
  }
  return response.json();
}
export function ownLinks() {
  return request<LinkList>(path,{cache:'no-store'});
}
export function ownedLetter(id:string,signal:AbortSignal) {
  return request<LinkSnapshot & {version:string}>(path+'/'+encodeURIComponent(id),{cache:'no-store',signal});
}
export function publishLink(snapshot:LinkSnapshot,days:number) {
  return request<ReadingLink>(path,{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({snapshot,days})});
}
export function withdrawLink(id:string,remove:boolean) {
  return request<{success:boolean}>(path+'/'+encodeURIComponent(id)+(remove?'':'/revoke'),{method:remove?'DELETE':'POST'});
}
export async function publicLetter(id:string, signal:AbortSignal):Promise<LinkSnapshot & {version:string}> {
  const result = await fetch(resolveApiUrl('/api/play/letters/'+encodeURIComponent(id)),
    {signal,credentials:'omit',cache:'no-store'});
  if (!result.ok) throw new Error('missing');
  return result.json();
}
