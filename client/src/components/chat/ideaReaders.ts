// 此处只定义开场委托对应的任务。名称、可见性、在用状态都由原会话入口提供。
export const ideaReaders = [
  ['agent_director','whole'], ['agent_muse','seed'],
  ['agent_scriptwriter','rewrite'], ['agent_critic','review'],
] as const;

export interface Reader {
  id:string;
  task:typeof ideaReaders[number][1];
  name:string;
  disabled:boolean;
}
