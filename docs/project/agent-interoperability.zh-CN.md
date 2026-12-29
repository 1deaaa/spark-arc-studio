# 外部 Agent 和原生导演如何共用同一部作品

**架构决策**　以单 Agent、无内置付费模型、作者可以随时接管为最低设计目标。首选把稳定业务操作交给 SparkArc，把任务如何拆解交给用户选定的执行者。所有权、事实来源、额度许可、版本、审批、回执与中断恢复由服务端核验。产品不依赖某个厂商持续提供某个模型、订阅方式或多智能体功能。

本文记录目标架构和淘汰条件。可用能力以 [CLI 文档](cli.zh-CN.md)、运行时实际发现结果和[验收记录](roadmap-progress.zh-CN.md)为准。

## 1. 三种关系，先满足最常用的两种

| 意图 | 入口和责任 | 缺少能力时 |
|---|---|---|
| 作者在 Studio 里创作 | 手动操作直接进业务服务。选择原生模型后，由原生专家或导演消费同一命令。保留现有模型中心、三模态、任务进度和成本控制 | 无模型仍能写作、查看前文、预览、验证、导入导出。需要模型的步骤保留为待办 |
| 作者已经在 Codex、Claude Code、Antigravity、OpenCode 或 Pi 中 | 宿主负责会话和计划。优先发现 Skills 后调用 CLI，只有 MCP 的环境使用经过授权的工具。禁止默认再次调用原生导演。用户指定专业代办且同意来源和成本时才转交 | 无 Skills 通过命令帮助、任务说明或 MCP 只读帮助工具。无子 Agent 按序执行。无授权只读公开样例。缺少相应写接口时保留草稿交给作者 |
| 作者需要在 Studio 内主动启动外部执行器 | 单独适配执行器。先实测 [ACP](https://agentclientprotocol.com/get-started/introduction) 的宿主覆盖、取消和审批；需要特有能力时再考虑 [Codex App Server](https://learn.chatgpt.com/docs/app-server) 或 [Pi RPC](https://github.com/earendil-works/pi/blob/main/packages/coding-agent/docs/rpc.md) | 不支持观测或取消时显示真实能力。断线后只核验已提交结果。授权失效时不切换付费来源 |

MCP 是向外提供能力的一条途径。ACP 处理编辑器与 Agent 之间的交互。前者连通不能推导后者已可用。跨组织长期任务只有出现明确的独立委派需求才评估 [A2A](https://a2a-protocol.org/latest/topics/key-concepts/)。这些协议都不能代替作品层的稳定引用和变更记录。

## 2. 哪些内容只维护一份

| 资产 | 真相源与消费者 | 禁止复制的部分 |
|---|---|---|
| 业务行为 | 各领域应用服务执行查询、创建提案、校验与提交。命令层定义输入、结果、副作用、可用范围与错误。终端只处理参数、输入流、认证和展示 | UI、MCP、工具和 CLI 不独立实现保存或重试。高频预览帧、鉴权握手、模型内部工具消息仍由各自协议维护 |
| 能力可见性 | 工具分组与 Agent 绑定沿用 tools/registry.py 和 agent_tools.py。已有命令通过明确投影接入。有效范围取服务端允许、身份、项目授权、宿主能力和本次任务范围的交集 | 禁止注册命令时自动授予旧凭证。目录过滤后仍逐次检查调用与结果读取。CLI 本地文件路径不得出现在服务端处理器 |
| 创作知识 | 官方标准 SKILL.md 描述何时使用、输入、方法、证据与验收，references 放分域长资料。原生加载器复用同一专业正文。CLI 参数和结构以实际 schema 为准 | 不把角色身份、输出解析器、工具协议、整轮预算或当前作品嵌入所有 Skills。不同宿主只生成安装映射和可选角色配置 |
| 角色和工作流 | 专家是职责、任务能力和所需工具的组合。流程描述每一步的输入引用、依赖、完成证据和恢复策略。运行时选择单 Agent、多 Agent 或人工作业 | 不把每个 Skill 注册成常驻 Agent。不维护三套剧本、小说、游戏流程引擎。可并行读，写入按版本汇合 |
| 稿件和存档 | 人物与资源共享稳定身份。每种稿件独立修订，显式建立来源关系。游戏运行态按存档和路线分开。导出记录绑定源版本及目标能力 | 禁止用角色全局档案泄漏未揭密事实。运行时副作用只能由获准的目标引擎执行。重放与网页演示不得写真实任务进度 |

## 3. Skills 的兼容边界

依据 [Agent Skills 标准](https://agentskills.io/specification) 和[接入指南](https://agentskills.io/client-implementation/adding-skills-support)，只依赖名称、描述、正文和相对参考文件。先发现目录，任务匹配后才加载正文，参考文件按需读。allowed-tools 属实验字段，不能承担服务端授权。官方包初期只发布文本，必要的确定性操作走已安装的命令。社区内容继续沿用现有不可信参考路径，不能声明自己是官方包。

| 宿主 | 项目发现位置 | 实施取舍 |
|---|---|---|
| [Codex](https://learn.chatgpt.com/docs/build-skills)、[Antigravity](https://antigravity.google/docs/skills/) | .agents/skills | 共用同一副本。子 Agent 调用方式、模型选择和授权分别适配 |
| [Claude Code](https://code.claude.com/docs/en/skills) | .claude/skills | 从同一源生成。默认能在当前会话执行。可选的 context: fork 需要独立任务资料，不依赖完整父对话 |
| [OpenCode](https://opencode.ai/docs/skills/) | .opencode/skills，也兼容 .agents/skills 和 .claude/skills | 先查已有安装，避免重复注册。权限拒绝时报告实际缺失 |
| [Pi](https://github.com/earendil-works/pi/blob/main/packages/coding-agent/docs/skills.md) | 支持 .agents/skills | 先用标准技能和命令实测。长期 Fork 仅在上游扩展、RPC 都无法满足明确需求且有维护人时重评 |
| 原生导演和专家 | 服务端随包发布的受信路径 | 稳定协议前缀只含必要索引，任务资料置于动态尾部。迁移一项方法就对照原生专有工作、聊天、委派、预算和写入回执 |

安装先给清单和摘要，用户选择目标目录后执行。跨目录链接、冲突文件、升级时人工修改都停止覆盖。卸载只能处理本工具安装且摘要未变的文件。工具缺失时保留手工安装。宿主一次加载多个兼容目录时提示去重，不能默默删掉其他客户端需要的副本。

**仅 MCP 的客户端。** [Tools](https://modelcontextprotocol.io/specification/latest/server/tools) 提供按授权筛选且顺序稳定的查询、提案、状态与任务工具。把可选说明放入 [Prompts](https://modelcontextprotocol.io/specification/latest/server/prompts) 和 [Resources](https://modelcontextprotocol.io/specification/latest/server/resources)，同时保留工具描述和可查询指南，避免客户端缺少其中一种交互时无法工作。按协商版本使用能力，不靠最新规范推断所有客户端均支持。

## 4. 试金石与故障切换

作者要求“让南星只在听过口令后说出它，别动配音和开灯”。先查作品清单和目标稿件，按角色、时间与路线构建有界资料。只读取证据原文。执行器提出变更，底座校验目标版本和保护范围，展示可选对白与受影响路线。批准后记录具体写入项、未选项和派生索引状态。按原选项重跑，比较动作次数、存档和台词。等级从文件检查、数据库导出、SDK 加载到引擎行为逐项报告。

| 断点 | 继续依据 | 验收 |
|---|---|---|
| 单 Agent 改到一半额度用尽 | 任务编号、意图、步骤、输入版本和未提交提案 | 换宿主后无需拷贝私有聊天记录，无静默改用原生模型 |
| 两个子 Agent 交叉提交 | 原稿版本、选中差异和请求编号 | 后写看见冲突，同请求重试不重复生效，禁止替作者审批 |
| 站长实例撤权或同名项目重建 | 用户身份、作品实例、任务归属和现行授权 | 旧客户端不能读到新项目结果。远端运行外部 Agent 不接收站长的模型密钥 |
| 协议升级 | 客户端与服务端能力交集、版本化 schema 和旧 MCP 别名 | 保留旧查询回归；旧端看不懂的操作显式拒绝，未知字段不得被覆盖 |

**维护门槛。** 新增能力需陈述真实用户动作、复用服务、公开范围、缺失时行为和跨入口测试。新增执行器必须用相同样例补齐上述对照，证明至少一项用户收益，并声明升级责任。无测量收益的适配保留为可卸载实验。核心代码不按厂商品牌分支。

## 本机握手的验证边界

按 [ACP 初始化协议](https://agentclientprotocol.com/protocol/v1/initialization) 用标准输入输出发送 initialize。通过沙盒外的本地程序启动时，临时目录只减少配置继承。绝不能把它当成隔离工具权限的保障。执行端仍需按[任务与取消协议](https://agentclientprotocol.com/protocol/v1/prompt-turn)核验真实任务的终态。参见[连接检查](cli.zh-CN.md#本机外部助手连接检查)。
