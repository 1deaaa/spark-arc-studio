/** 盘点文件在浏览器内对照，只接受固定字段，文件里的文本不作为展示标签。 */
export const databases=['platform','matchbox'] as const;
export const volumes=['site','works','shares','component'] as const;
type Counts = {files:number;bytes:number};
type Volume=Counts & {
  status:'listed'|'missing'|'partial'|'unavailable';
  index_files:number;index_bytes:number;
};
export type Inventory={
  format:'sparkarc.backup-inventory.v1'; checked_at:string; key:'configured'|'not_found'|'unavailable';
} & Record<typeof databases[number],{backend:'sqlite'|'postgresql'|'other'|'unknown';status:'readable'|'inactive'|'unavailable'}>
  & Record<typeof volumes[number],Volume>;

function exact(obj:unknown, keys:string[]):asserts obj is Record<string,unknown> {
  if (!obj || typeof obj!=='object' || Array.isArray(obj) ||
      Object.keys(obj).length!==keys.length || keys.some(k=>!Object.hasOwn(obj,k))) throw Error();
}

function oneOf(value:unknown, choices:string[]) {
  if (typeof value!=='string'||!choices.includes(value)) throw Error();
}

export function parseInventory(value:unknown):Inventory {
  exact(value,['format','checked_at','key',...volumes,...databases]);
  if (value.format!=='sparkarc.backup-inventory.v1' || typeof value.checked_at!=='string' ||
      !/^\d{4}-\d{2}-\d{2}T\d\d:\d\d:\d\d(\.\d+)?(Z|[+-]\d\d:\d\d)$/.test(value.checked_at) ||
      !Number.isFinite(Date.parse(value.checked_at))) throw Error();
  oneOf(value.key,['configured','not_found','unavailable']);
  for (const name of databases) {
    const db=value[name];
    exact(db,['status','backend']);
    oneOf(db.status,['readable','inactive','unavailable']);
    oneOf(db.backend,['sqlite','postgresql','other','unknown']);
  }
  for (const name of volumes) {
    const volume=value[name];
    const counts=['files','bytes','index_files','index_bytes'];
    exact(volume,['status',...counts]);
    oneOf(volume.status,['listed','partial','missing','unavailable']);
    for (const field of counts) {
      const n=volume[field];
      if (typeof n!=='number' || !Number.isSafeInteger(n) || n<0) throw Error();
    }
    const row=volume as Volume;
    if (row.index_files>row.files || row.index_bytes>row.bytes ||
        (name!=='works' && (row.index_files || row.index_bytes))) throw Error();
  }
  return value as Inventory;
}

type Change = {
  name:typeof volumes[number]|typeof databases[number]|'key'|'derived';
  kind:'attention'|'changed'|'lost'|'gain'|'unverified';
  previous?:Counts;
  current?:Counts;
};

function compareCounts(name:Change['name'], previous:Counts, current:Counts):Change[] {
  if (previous.files===current.files && previous.bytes===current.bytes) return [];
  const smaller=current.files<previous.files || current.bytes<previous.bytes;
  return [{name,kind:smaller?'lost':'gain',previous,current}];
}

export function compareInventory(previous:Inventory,current:Inventory):Change[] {
  const rows:Change[]=[];
  for (const name of databases) {
    const a=previous[name], b=current[name];
    if (a.status!=='readable'||b.status!=='readable') rows.push({name,kind:'unverified'});
    else if (a.backend!==b.backend) rows.push({name,kind:'changed'});
  }
  if (previous.key!=='configured'||current.key!=='configured') rows.push({name:'key',kind:'attention'});
  for (const name of volumes) {
    const a=previous[name], b=current[name];
    if (a.status!=='listed'||b.status!=='listed') {
      rows.push({name,kind:b.status==='missing' && a.status==='listed'?'attention':'unverified'});
      continue;
    }
    // 把索引拆出单列，避免重建增长抵消作品文件减少。
    const primary=(v:Volume)=>({files:v.files-v.index_files,bytes:v.bytes-v.index_bytes});
    rows.push(...compareCounts(name,primary(a),primary(b)));
    if (name==='works') {
      const index=(v:Volume)=>({files:v.index_files,bytes:v.index_bytes});
      rows.push(...compareCounts('derived',index(a),index(b)));
    }
  }
  return rows;
}
