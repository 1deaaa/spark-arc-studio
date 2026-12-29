// 按作者填写的同一种计价单位计算，整数运算避免 0.3 / 0.1 少算一张。
function amount(text:string) {
  const match=/^(\d{1,9})(?:[.,](\d{1,4}))?$/.exec(text.trim());
  if (!match) return null;
  const value=Number(match[1])*10000+Number((match[2]??'').padEnd(4,'0'));
  return value>0 ? value : null;
}

export function spriteBudget(cap:string, unit:string, spend:string, copies:number) {
  const count=cap.trim();
  const maximum=count ? (/^[1-9]\d{0,3}$/.test(count)?Number(count):0) : Infinity;
  const price=amount(unit);
  const budget=amount(spend);
  if (!maximum || (unit.trim() && !price) || (spend.trim() && (!budget || !price))) {
    return {error:'badBudget',roles:0,price:null} as const;
  }
  const allowance=Math.min(maximum,price && budget ? Math.floor(budget/price) : Infinity);
  const roles=Math.floor(allowance/copies);
  return {error:roles ? null : 'tooSmall',roles,price} as const;
}

export function estimateCost(price:number,count:number) {
  const total=BigInt(price)*BigInt(count);
  const fraction=String(total%10000n).padStart(4,'0').replace(/0+$/,'');
  return String(total/10000n)+(fraction?'.'+fraction:'');
}
