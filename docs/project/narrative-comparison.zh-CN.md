# SparkArc 的选择与同类开源项目对照

[返回路线图](sparkarc-roadmap.zh-CN.md) · [查看验收进度](roadmap-progress.zh-CN.md)

同一套人物、设定和素材，写完可以交稿，改成戏可以网页试玩，接入游戏可以验证玩家选择的后果。衡量优势时，给不同工具同一份原稿、同样的变更与验收标准。以下基于项目公开说明，列出值得借鉴的能力和待验证假设。未对竞品做本机计时，表中没有实测排名。

## 值得用户切换或组合使用的原因

| 参照物及一手资料 | 用户已经能得到什么 | SparkArc 要赢的具体任务 | 优先级和验证方法 |
|---|---|---|---|
| [ink](https://github.com/inkle/ink) 和 [Unity 集成](https://github.com/inkle/ink-unity-integration) | 成熟的互动叙事语言，在编辑器里编译、播放和调试 | 小说作者不学习新语法也能找到合流后角色提前知情的原因，并定位原稿 | P0-03 至 P0-06。给出同一处错误，记录首次定位所需步骤、误报和修后复现结果 |
| [Yarn Spinner Unity 命令与函数](https://docs.yarnspinner.dev/yarn-spinner-for-unity/creating-commands-functions) 和 [Godot C# 集成](https://github.com/YarnSpinnerTool/YarnSpinner-Godot) | 将对白与游戏代码连接，已有多引擎集成经验 | 开发者改一个方法参数，编剧在交付前就能找到受影响台词和手工绑定 | P0-03、P1-08。模拟移除、改参、重名和恢复，测漏检、错误定位和重新绑定次数 |
| [Dialogic](https://github.com/dialogic-godot/dialogic) 和 [Godot Dialogue Manager](https://github.com/nathanhoad/godot_dialogue_manager) | 在 Godot 内制作角色、对白、视觉小说或非线性对话 | 复用已有作品与回归样例，把游戏专属逻辑保留在 Godot；有现成运行时优先试桥接 | P1-08、P2-17、P3-06。用同一条开灯事件对照条件、选择、读档与参数类型，报告无法映射项 |
| [Unity MCP](https://github.com/CoplayDev/unity-mcp) | 通用 Agent 能操作 Unity 编辑器中的场景和资产 | Agent 能拿到精确剧情上下文、受影响路线和待验证的动作。编辑器控制交给用户选择的工具 | P0-13、P1-12。禁用多 Agent 和内部模型后，完成查询、提案和复测。拒绝编辑器权限时仍能离线核对 |
| [WebGAL](https://github.com/OpenWebGAL/WebGAL) 与 [Terre](https://github.com/OpenWebGAL/WebGAL_Terre)、[Ren’Py](https://github.com/renpy/renpy) | 成熟的视觉小说创作、编辑或发布体验 | 从一段原稿开始分享可玩片段，玩家反馈带回具体选择，作者只更新一处对白且不破坏手调演出 | P1-06、P1-07、P1-09。测首次可玩、反馈定位、手工演出保留和旧存档兼容。保留纯网页作品的完整发布路径 |
| [MuMuAINovel](https://github.com/xiamuceer-j/MuMuAINovel)、[Novel Codex Writer](https://github.com/damingishere-coder/novel-codex-writer) | AI 小说工作台，以及基于 Codex Skill 的章节审查、长期记忆与多作品管理 | 纯小说作者能无损导入、查带出处的前文、保留个人文风，想改编时才增加场景与游戏映射 | P0-09、P1-05。盲测同名章节、别名、伏笔和未来剧透。记录交稿差异、采纳率和下次续写成功率 |

## Web 演出与 AI 美术对照

[专题调研与验收](web-performance.zh-CN.md)对照 WebGAL 的动画、特效和预览版 UI 插件，NovelForge 与 STORYFORGE 的生成能力，Scrollama 的阅读定位，以及 Ink、Yarn Spinner 的宿主边界。比较时让每个工具完成同一处改动，记录从原文到第一次试演、换图影响确认、手工修正、跨端复测所需的步骤与损失。暂不以可生成特效数量或模型数量判断领先。

## 从竞品功能落到回归用例

| 公开实现 | SparkArc 要补的用户动作 | 判定标准 |
|---|---|---|
| [MuMuAINovel 功能表](https://github.com/xiamuceer-j/MuMuAINovel#readme)列有关系、组织、卡片迁移和伏笔时间线；[Novel Codex Writer](https://github.com/damingishere-coder/novel-codex-writer#readme)按任务读取章节资料 | P0-09、P1-05 在续写处提供“上次出场、待兑现承诺、关联原句”。按读到的章节裁剪，同名人物人工消歧。标注随原文修订提示复查 | 在第五章续写不泄漏第九章真相。交换同名章节顺序后可定位来源。没有模型也能按原文查找 |
| [Yarn Spinner 选段策略](https://docs.yarnspinner.dev/write-yarn-scripts/advanced-scripting/saliency)提供候选选择和多种策略 | P1-02、P1-08、P2-07 给同一 NPC 挂多段对白。显示每个候选条件、优先级、最近触发与淘汰原因。默认策略确定性，随机策略提供可回放输入 | 两个候选同时有效时说明选中理由。缺少外部变量时等待输入。调试时不发奖励 |
| [Dialogic 读写存档](https://docs.dialogic.pro/saving-and-loading.html)支持时间线、缩略图和附加信息；[Dialogue Manager](https://github.com/nathanhoad/godot_dialogue_manager)提供无状态分支运行时 | P1-08、P2-12、P3-06 提供“由游戏持有存档”的明确契约。快照记录作品版本、当前位置和选项轨迹，存档缩略图与私密信息按需排除 | 在嵌套选择前保存，更新非相关台词后读回。删除目标时提供迁移或返回可用检查点，禁止重复结算 |
| [Ren’Py 开发工具](https://www.renpy.org/doc/html/developer_tools.html)区分静态检查、重载和重新执行；[翻译单元](https://www.renpy.org/doc/html/translation.html)支持标识定位 | P1-04、P2-09 为每条对白关联翻译和配音状态，改句后标出需复核的语言和素材，并从上一次选择重新演练 | 只动一条对白，未改行的翻译、配音、镜头和手工锁保持。区分静态检查通过和运行时回放通过 |

## 如何决定投入

1. 用同一套虚构样本，先分别测试纯小说、纯剧本、纯游戏任务。允许使用各工具推荐工作方式，记录工具版本、宿主、人工介入和学习步骤。跨工具组合也参与比较。没有覆盖的任务记为不适用。
2. 再做跨媒介改稿。修改口令、重排章节、保留一条游戏专属结局和一段配音。统计需要人工重录的事实、复制的资料、未按意图改动的资产、从报错到定位的操作数。任何静默丢稿、越权泄露、重复发奖都阻断发布。
3. 实验记录包含任务成功数与总数、参与者背景、失败样例、模型与计费来源、时间中位数及样本量。分开看小说作者、视觉小说作者和开发者。自托管默认不采集，参测者主动提供脱敏报告。
4. 如果纯写作者因游戏选项而更难完成第一章，收起无关控件。如果编剧必须复制项目才能改编，优先修引用模型。如果绑定失败无法追溯到原句，先补诊断。如果原有引擎工具完成得更好，输出兼容清单、测试和回执，保留用户的原工具。
5. 发布故事案例时同时给出源稿、可玩版、复现指令和真实引擎报告。以成功交稿、再次续写、有效试玩反馈、重复导出和用户复用为目标。用户选择一直写小说也算成功，不以向游戏转化作为唯一留存指标。
