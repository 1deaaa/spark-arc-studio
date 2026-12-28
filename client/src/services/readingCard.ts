import { questions,format,type ReadingQuestion } from '../i18n/readingQuestions';
export { questions,type ReadingQuestion };

// 跨语言共享的是问题编号，绝不从导入文件读取指令、旧稿、模型或授权。
export function readCard(data:unknown):ReadingQuestion[] {
  if (!data || typeof data!=='object' || Object.keys(data).length!==2 ||
      !Object.hasOwn(data,'format') || !('format' in data) || data.format!==format ||
      !Object.hasOwn(data,'questions') || !('questions' in data) || !Array.isArray(data.questions) ||
      !data.questions.length || data.questions.length>questions.length ||
      !data.questions.every(id=>questions.includes(id)) ||
      new Set(data.questions).size!==data.questions.length) throw new Error('invalid_reading_card');
  const selected=data.questions;
  return questions.filter(id=>selected.includes(id));
}

export function writeCard(selected:ReadingQuestion[]) {
  return JSON.stringify({format,questions:readCard({format,questions:selected})},null,2);
}

export function withQuestions(text:string,selected:ReadingQuestion[],translate:(key:string)=>string) {
  if (!selected.length) return text;
  const existing=new Set(text.split(/\r?\n/).map(line=>line.trim()));
  const lines=[...questions.filter(id=>selected.includes(id)),'evidence']
    .map(id=>translate('readingCard.'+id)).filter(line=>!existing.has(line));
  return lines.length ? [text,...lines].filter(Boolean).join('\n') : text;
}
