# 本地订阅与原生导演共存验证

## 产品决定

把用户自己的外部执行器放在导演旁边。原生导演继续按项目绑定调用模型。外部执行器可以发起同一组已公开的作品命令。每次交接明确显示执行者、计费来源、允许的工具和将发送的材料。跨执行者交接只传递审定的作品片段、已提交回执和必要任务状态。当前没有新增真实订阅登录入口。

| 场景 | 判定 | 依据与边界 |
|---|---|---|
| 原有模型中心与兼容 API | 可开放 | 继续走现有 Matchbox 路由和模型绑定。模拟请求验证消息格式、工具 schema 与缓存键。使用用户自己配置的 API 计费来源 |
| 用户自行打开原版 Codex 或 Claude Code，调用 SparkArc CLI 或 MCP | 可开放已发布的工具 | 外部程序负责自己的登录与模型。SparkArc 负责项目鉴权与工具确认。用户须核对外发内容和客户端工具权限。[Codex 认证](https://learn.chatgpt.com/docs/auth)、[Claude Code 使用条件](https://code.claude.com/docs/en/legal-and-compliance) |
| 本机 Codex App Server | 仅实验 | [官方协议](https://learn.chatgpt.com/docs/app-server)允许产品集成。优先本机进程私有 stdio，使用受管账号登录、模型枚举与任务事件。需验证具体版本、账号可用性、审批和撤销后再开放。执行主体是 Codex，不把用户订阅变成导演的通用 API 凭据 |
| 原生导演直接使用 ChatGPT 订阅调用兼容 API | 暂缓 | [官方认证说明](https://learn.chatgpt.com/docs/auth)区分 Codex 订阅和平台 API。现有证据没有建立跨产品任意模型调用授权 |
| 在 SparkArc 内提供 Claude.ai 订阅登录、借用凭证驱动原生导演 | 暂缓 | [Anthropic 认证与使用限制](https://code.claude.com/docs/en/legal-and-compliance)限制第三方应用提供该登录和代用订阅。保留用户在未修改客户端内自行登录的路径 |
| Claude Agent SDK 用独立 API 或获支持的云服务 | 仅实验 | 按 [SDK 说明](https://code.claude.com/docs/en/agent-sdk/overview)和[认证条件](https://code.claude.com/docs/en/legal-and-compliance)单独核对，凭证归属、计费与工作目录隔离各自验证 |
| 共享服务器、远程托管与商业分发 | 暂缓内嵌订阅 | Anthropic 对托管原版程序和产品内登录分别设限。按具体部署复核用户独立认证、费用归属、程序分发、数据隔离和厂商条款。Codex 本机协议可用也不足以证明转售或共享额度获准。禁止多人共用维护者订阅 |

## 接入门槛

1. **身份**　以 Codex 为例，通过 account/read 确认账号状态。用户选择登录时由官方程序发起 account/login/start，等 account/login/completed 再读账号。账号变化撤销当前运行许可，清空可用模型与额度缓存。退出 SparkArc 项目授权与退出官方账号要分别说明，后者由用户明确选择。
2. **额度**　用 model/list 获取实际可选项，分页完整后才能声明列表完整。account/rateLimits/read 与更新通知仅供展示和准入，不能推导单次费用。用户单独同意本次使用订阅，未知、失效、已用尽均停止。无自动购买、重置、切换账号或回退付费 API。
3. **项目**　按当前登录用户、项目实例、授权范围与具体任务取交集。先只读。提案与正式写入分离，写入仍由业务工具执行并校验版本。每次查询、执行、重连、下载与取消重新鉴权。不向外部程序暴露项目根目录、其他用户数据或主密钥。
4. **执行**　将上游事件按任务和轮次转换。工具请求与结果逐项闭合，交接原生导演前重新预算。外部完成事件须核对具体终态。流式文本不代表保存成功。外部连接断开后，展示已有回执并查询原任务，无法核对时标记未知。
5. **撤销**　阻止后续调用和迟到消息，保留已提交范围。恢复时重新选择账号、额度和项目。日志仅含阶段、结果与可公开的错误码，缺少用量显示“未提供”。

## 证据与复现

在 server 目录使用项目解释器执行以下检查。

```text
python -m pytest test/llm/test_external_session.py test/llm/test_openai_compat_gateway.py test/chat/test_tool_call_history.py test/context_budget test/director/test_director_tool_call_protocol.py
```

本次 41 项通过。external_session 接受模拟的已适配事件，验证模型白名单、个人授权与项目分离、增量、过期和撤销、额度、断连、工具闭合和原生导演再预算。它未注册成供应商，无法启动上游客户端或调用付费 API。已有兼容网关通过本地构造请求验证。没有使用真实账号、计费上游或外部程序，未覆盖真实登录往返、额度刷新时序、联网故障及托管环境。开放实验入口需另行验证这些行为。
