import { parseBatch, serializeBatch, type ReadingBatch } from './readingBatch';
import { parseReply } from './readingLetter';
import { downloadBlob } from '@/utils/downloadBlob';

// 存盘与从已发信件进入对读共用一次完整校验，旧快照绝不套用当前稿号。
export async function prepareArchive(batch: ReadingBatch, download: boolean) {
  const raw = serializeBatch(batch);
  const checked = await parseBatch(raw);
  if (download) {
    downloadBlob(new Blob([raw], {type:'application/json'}), 'SparkArc-'+checked.version.slice(0,8)+'.batch.json');
  }
  return checked;
}

export async function matchLetters(files: File[], batch: ReadingBatch) {
  if (files.length > 100) throw new Error('limit');
  const known = new Set(batch.replies.map(reply => reply.id));
  const accepted: ReadingBatch['replies'] = [];
  let different = 0, duplicates = 0, invalid = 0;
  for (const file of files) {
    try {
      if (file.size > 16384) throw new Error('size');
      const reply = parseReply(await file.text(), batch.version, batch.copy);
      if (reply.question !== batch.question) different++;
      else if (known.has(reply.id)) duplicates++;
      else {
        known.add(reply.id);
        accepted.push(reply);
      }
    } catch (error) {
      const code = error instanceof Error ? error.message : '';
      if (code === 'different' || code.startsWith('pause:')) different++;
      else invalid++;
    }
  }
  // 超出存档上限时保留上次结果，不能让已导入的回信变成无法下载的集合。
  if (accepted.length) await prepareArchive({...batch, replies:[...batch.replies,...accepted]}, false);
  return {accepted, different, duplicates, invalid};
}
