import {validClipTime,type LocalClip,type TakeFields,type recordingRows} from './recordingSheet';

type Rows=ReturnType<typeof recordingRows>;
export function matchesClip(clip:LocalClip,row:Rows[number],track:string) {
  return clip.track===track && clip.source===row.source && clip.speaker===row.speaker;
}

export function rehearsalClips(rows: Rows, track: string, clips: Map<string, LocalClip>) {
  return rows.map(row => {
    const take = row.key && clips.get(row.key);
    return take && !row.stale && matchesClip(take, row, track) ? take.file : undefined;
  });
}

// 用录音的结束事件换句。切换分支时旧播放器迟到的事件不能推进新路线。
export function playLocalTake(file: File, advance: () => void, failed: () => void) {
  const player = new Audio();
  const url = URL.createObjectURL(file);
  let active = true;
  function stop() {
    if (!active) return;
    active = false;
    clearTimeout(timer);
    player.onended = player.onerror = player.onloadedmetadata = null;
    player.pause();
    player.removeAttribute('src');
    URL.revokeObjectURL(url);
  }
  function fail() {
    if (!active) return;
    stop();
    failed();
  }
  let timer = setTimeout(fail, 10000);
  player.onloadedmetadata = () => {
    if (!validClipTime(Math.round(player.duration * 1000))) return fail();
    clearTimeout(timer);
    timer = setTimeout(fail, Math.ceil(player.duration * 1000) + 10000);
  };
  player.onended = () => {
    if (!active) return;
    stop();
    advance();
  };
  player.onerror = fail;
  player.src = url;
  player.play().catch(fail);
  return stop;
}

export function untimedClips(rows:Rows,track:string,clips:Map<string,LocalClip>,edits:Record<string,TakeFields>) {
  return rows.flatMap((row,index)=>{
    const key=row.key;
    if(!key || row.stale || row.take?.duration_ms!=null || edits[key]?.duration_ms!=null)return [];
    const clip=clips.get(key);
    if(!clip || !matchesClip(clip,row,track))return [];
    return [{key,index,clip}];
  });
}

// 同时只读一份本地元数据，切换片段时立即释放，损坏的文件不阻塞后续录音。
export function readClipTime(file:File,signal:AbortSignal):Promise<number|null>{
  if(signal.aborted)return Promise.resolve(null);
  return new Promise(resolve=>{
    const audio=new Audio();
    const url=URL.createObjectURL(file);
    const stop=()=>finish(null);
    const timer=setTimeout(stop,8000);
    function finish(ms:number|null){
      clearTimeout(timer);
      signal.removeEventListener('abort',stop);
      audio.onloadedmetadata=audio.onerror=null;
      audio.removeAttribute('src');
      URL.revokeObjectURL(url);
      resolve(validClipTime(ms)?ms:null);
    }
    signal.addEventListener('abort',stop,{once:true});
    audio.onloadedmetadata=()=>finish(Math.round(audio.duration*1000));
    audio.onerror=stop;
    audio.preload='metadata';
    audio.src=url;
  });
}
