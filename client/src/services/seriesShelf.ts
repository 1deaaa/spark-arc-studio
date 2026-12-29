import { fetchWithAuth } from './apiClient';
import { parseSeriesWorld } from './seriesWorld';

const root = '/api/series-shelf';
export type Edition = { id:string; series:string; edition:string; count:number };

async function request(path:string, options:RequestInit) {
  const res = await fetchWithAuth(path, {cache:'no-store', ...options});
  if (!res.ok) throw new Error(String(res.status));
  return res;
}

export async function shelfCatalog():Promise<Edition[]> {
  return (await request(root, {})).json();
}
export async function publishWorld(raw:string):Promise<Edition[]> {
  return (await request(root, {method:'POST',headers:{'Content-Type':'application/json'},body:raw})).json();
}
export async function readEdition(id:string) {
  return parseSeriesWorld(await (await request(root+'/'+encodeURIComponent(id), {})).text());
}
export async function withdrawWorld(id:string):Promise<Edition[]> {
  return (await request(root+'/'+encodeURIComponent(id), {method:'DELETE'})).json();
}
