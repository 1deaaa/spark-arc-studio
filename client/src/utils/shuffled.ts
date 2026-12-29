// 打乱试读顺序，保留每个候选的原始身份和输入次序。
export function shuffled<T>(source: readonly T[]):T[] {
  const rows=source.slice();
  for (let i=rows.length-1;i>0;i--) {
    const j=Math.floor(Math.random()*(i+1));
    [rows[i],rows[j]]=[rows[j],rows[i]];
  }
  return rows;
}
