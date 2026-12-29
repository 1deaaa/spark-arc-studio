# 一份《雾港来信》，两个游戏引擎

这是可运行的跨引擎样例，目标是让游戏只需处理输入、显示、保存和动作。编剧继续编辑[同一份 ARC](../../client/src/examples/fog-harbor/story.arc)。编译器统一决定嵌套选择如何返回、显式跳转到哪里、哪些动作会发生、何时标记场景完成。引擎适配器不解析 ARC，不需要 Python 服务、网络或模型。

## 先用自己的故事

在「试演灵感 → 游戏」或小说选段改编里展开「选择之后」，点「写下后续」。例如选择交出船票，让玩家等到渡船靠岸，再看见对岸的灯，交出船票、得到回信。没有变化的字段可以留空。试演时先选分支，点模拟事件，再点「看看得失」。每条路线都从同样的物品开始。把交接单交给开发 Agent 即可，真实游戏的库存与到站事件仍需游戏端连接。

如果选择结果已经写成多行，点「让后几句晚点出现」，挑出第一句需要延后的台词。例如把“她拿出钥匙”留在选择之后，把“屋里没人”移到“锁已解开”事件之后。移动的台词接在原有后续之前，灯光随第一句后续出现。点「对照发生前后」可以检查等待时能读到哪一句。交接单同时提供正常抵达和未收到事件时的验证路线。

需要一套已放好资源的工程时，在 server 运行 `python -m commands game init --output ../.tmp/story-demo --json`。打开输出的 Godot/project.godot 或将 Unity/Assets 导入空工程。修改 source 后用 `python -m commands game sync --directory ../.tmp/story-demo --json` 预览[增量更新](../../docs/project/cli.zh-CN.md#更新已有交付)。若实际游戏在其他目录，仍需把更新过的剧情资源同步到游戏中。可将[接入 Skill](../../server/skills/sparkarc-game/SKILL.md)交给开发 Agent。

在聊天首页点「试演灵感」。输入框留空会载入可编辑的来信样例。切到「游戏」可选择进入哪条分支时发送一次 `light:main`。先编译查看选项去向，再下载 `story.json`。也可以从小说的选段试玩中编译当前改编。编译只把当前 ARC 发给本站，不保存项目或请求模型。若已选择附带原文引用，游戏包也会包含对应的稿件标识、摘要与范围。

把文件按下表放入样例工程即可手动试玩。验收用的 `routes.json` 只适用于与之对应的剧本，自编剧本不能沿用雾港的测试答案。改变台词、选择或动作后重新编译。网页专属画面只留在 ARC，编译摘要列出省略数。

## 生成一次

在仓库的 server 目录使用项目解释器运行以下命令。工作目录选一个新的空目录作为输出，已存在的文件会被拒绝覆盖。

```text
python -m commands game build --file ../client/src/examples/fog-harbor/story.arc --output ../.tmp/game-demo/story.json --json
python -m commands game check --source ../client/src/examples/fog-harbor/story.arc --package ../.tmp/game-demo/story.json --manifest ../presenter/Portable/actions.json --routes ../client/src/examples/fog-harbor/routes.json --json
```

检查器复算内容版本，检查入口与出口、动作名、参数数量与类型。可替换成 Unity SDK 的 spark_actions.manifest.json，或提供同结构的跨引擎清单。清单以 act_name 匹配，重名需先处理。退出码 2 表示输入无效，5 表示完成检查且发现交付问题。line_index 是包内从零开始的节点位置。检查结果不涵盖场景对象是否实际注册，仍需运行引擎验证。

### 从报错回到原稿

例如检查器报告 missing_action 时，先看 source_check。若为 verified，打开传给 --source 的文件，跳到 source_line 对应的行（从 1 开始）。动作错误指向 @act 声明，路线问题通常指向台词。没有对白的节点指向说话人标记。遇到同名选项，可在包内查看 source_map.locations[line_index].choices，按选项顺序核对每个 <opt> 标签的行号。

使用「重编剧本」导出的 ZIP 时，解压后给 game check 加上 `--source story.arc --origins sources.json`。检查器核对剧情包、重编稿摘要和场景边界，在可定位的问题中附带 origin。用其中的 unit_id 回查项目内原稿，核对当时的 revision 再查看 line。origins_mismatch 表示不能沿用这份来源清单，报告中不提供原稿行号。离线核对无法证明清单中的原稿身份和版本真实，使用可信的作者导出文件。

启用稿内引用后，位置记录可附带 refs。scene 是场景标识，choices 按选项顺序对应，actions 和 shows 按声明键查询。未设置的场景或选项为 null，未设置的动作和演出不列出。配合原稿的 unit_id 可用 work objects 查询最新位置。包不携带稿件身份，调用方需保留项目与稿件对应关系。补标识只更新来源映射，运行内容不变时旧存档继续可用。

若作者在选段改编下载时勾选出处，编译器会将场景的 `@meta passage` 写入 `source_map.passages[场景名]`。这里的 unit_id 指向原小说章节，和剧本自身的稿件身份不同。把四个字段传给原项目的 work passage 可核对选段。该声明只描述作者指定的改编来源，编译器不会访问小说库，也无法判定台词是否忠实于原文。发布前如需移除关联，请去掉 ARC 中对应的元数据并重新编译，直接改动映射会导致校验失败。

| source_check | 可以确认什么 |
|---|---|
| verified | 用指定原稿重编译后的运行内容、原稿摘要和位置映射都与交付包一致 |
| runtime_only | 旧包没有原稿映射，只能确认运行内容一致。行号来自本次传入的稿件 |
| mismatch | 交付包与指定原稿不符，报告 source_mismatch 并隐藏不可靠的行号 |
| not_checked | 未传 --source。新包可显示构建时的行号，旧包只有节点编号 |

source_revision 是去掉 UTF-8 BOM 后原稿的 SHA-256，包含原始换行和构思。包内只附摘要和位置，不附本机路径或构思正文。映射校验用于发现错配，不能证明来源可信。存档使用独立的运行内容 revision，改动空行或构思且播放内容不变时无需废弃存档。旧版严格检查器若拒绝新增的 source_map 字段，请升级检查器，运行时无需解析映射。

加 `--save 存档.json` 可检查存档版本、位置和标记。两端统一使用字符串数组 marks，at 为整数，-1 表示结束。继续游戏使用 Unity 的 `OpenPackage(source, saved)` 或 Godot 的 `open_package(source, saved)`，跳过开场动作。

把生成的 story.json 和[验收用 routes.json](../../client/src/examples/fog-harbor/routes.json) 放到下列各自的位置。routes.json 包含答案，仅用于开发测试，发行时移除。样例只有一份原稿和一份路线清单，两端不要分别手改 JSON。

| 环境 | 两份文件的位置 | 启动办法 |
|---|---|---|
| Godot 标准版 | 复制本目录下的 Godot 文件夹到独立工程，两份 JSON 放在 project.godot 旁边 | 用 Godot 打开工程并运行主场景，或在该目录运行 godot --path . |
| Unity | 把 Unity 目录下的文件连同 Editor 子目录复制到空工程 Assets/SparkArcPortable，两份 JSON 放在 Assets 根目录 | 先保存或关闭未命名场景，选 SparkArc → Create Playable Scene，打开 Assets/SparkArcPreview.unity，按 Play。手工接入时可在空物体挂载 FogHarborSample，拖入 story.json，可选绑定 Light |

Unity 试玩时用鼠标滚动、点击，或用 PgUp / PgDn 翻页、上下键选路、回车或空格确认。当前选项在屏幕外时，第一次确认只定位。需要独立 Windows 试玩包时，请开发 Agent 按 sparkarc-game 的「Unity 独立试玩」构建并试走路线。运行时保留 exe 旁边的目录和库。

Unity 自动建场景使用已导入的 Assets/story.json，保存后重新打开核对。目标或同名 .meta 已存在会拒绝创建。核对已有演练场景时先关闭该场景，再选 SparkArc → Verify Playable Scene。两者均不修改构建列表。仅在可信的独立工程中使用。

Godot 侧使用标准 GDScript。样例附带 Windows x86_64 导出预设，包含 story.json、主场景和四个运行脚本。自有工程请合并必要资源，保留自己的预设。Unity 使用 TextAsset、JsonUtility 和 IMGUI。使用精简工程时启用 com.unity.modules.jsonserialize 和 com.unity.modules.imgui。该示例不依赖原有 SQLite SDK。中文显示需要有相应字形的字体。

### 关掉游戏，回来接着玩

Godot 样例支持滚动阅读长台词，多行选择会自动增高。用 Tab 切换焦点、回车确认。优先使用系统已安装的霞鹜文楷，未随包分发字体。

Unity 样例先打开「本机书签」，Godot 样例可直接操作。点「留下书签」，下次启动相同版本后点「回到书签」。书签保存剧情位置、当前是否等待、灯和通知等样例状态。读档不会重复发放之前的奖励。书签按剧情文件内容分目录，修改剧情后旧书签仍留在旧目录。最近一份损坏时回退并提示。没有自动存档，读档会放弃当前未留书签的进度。

选过分支后，可点「回到上个选择」尝试另一条路。只记本局最近一次抉择，灯、通知和资源一并回退，不改书签。重新开始或成功读取书签后清空这次回溯。正式游戏中的外部奖励等副作用不在样例回退范围内。

手动保存会在 Godot 的 `user://sparkarc-preview/` 下追加一份文件，不自动删除旧记录。仅用于本地样例。正式游戏请使用宿主存档服务，不能把玩家能自行修改的文件作为奖励凭据。

### 交给没有编辑器的 Windows 玩家

请开发 Agent 按[游戏接入指南](../../server/skills/sparkarc-game/SKILL.md#导出-godot-试玩包)操作。使用同版本官方导出模板，把导出的同名 exe 和 pck 放在一起。玩家运行 exe 即可，不需要安装引擎。单独的 pck 不能直接运行。不要把整个开发工程或验收路线发给玩家。包内故事包含所有分支，不能当作保密手段。

Godot 4.8 stable 标准版已在 Windows 隔离样例导出并无界面启动。验证脚本检查包内剧情版本、运行脚本、主场景、首个存档重载和开发文件排除。它不代替全部路线回放、图形设备测试或正式游戏存档。其他平台和引擎版本需单独验收。

## 一致性验收

可选的 `--routes` 让 CLI 在交给引擎前先沿剧情包逐条回放。替换故事时，同一份路线文件可以交给三个验证器。示例路线如下。

```json
[
  {
    "id": "回到站台",
    "choices": ["打开闸门", "回站台"],
    "ending": "最后一班列车到了",
    "actions": [{ "name": "gate", "args": ["2"] }],
    "marks": ["station_done"]
  }
]
```

每条路线从入口开始，按顺序精确匹配选择文本。当前节点有多个同名选项时停止，玩家按下标选择的运行方式保持不变。`ending` 是沿途必须在一条对白中出现的非空片段，之后还要走到实际终点。`actions` 按派发顺序逐一比对动作名和文本参数，`marks` 按最终完成标记集合比对，均可为空数组。旧雾港测试数据的 `lights` 次数已改为对应数量的 `light` 动作及参数 `["main"]`，另填 `marks: ["fog_final"]`。请同步更新两端的验证脚本和路线文件，游戏包与存档格式不变。

CLI 接受 1 至 128 条不同编号的路线，每条最多推进 4096 步。结果中的 `routes` 列出已核对的选择、动作数和经过的完成标记。`issues` 按路线报告首个差异，`route_id` 为路线编号，`step` 从 1 开始，`line_index` 指向包内节点。单条失败不影响其他路线继续检查。动作绑定仍由清单单独检查。样例中的 `visits` 和 `expected` 由剧情诊断使用，游戏包回放不验证角色知情事实。

- 在 Godot 示例目录运行 `godot --headless --path . --script verify.gd`，失败退出 1。程序读取每个选择的文本，检查结局、终态标记和开灯次数。
- Unity 编辑器菜单选择 **SparkArc → Verify Fog Harbor**。批处理可用 `Unity -batchmode -nographics -projectPath <工程> -executeMethod SparkArc.Portable.FogHarborVerification.Run -quit -logFile <日志>`。检查进程退出码和四条结果。
- 两端每句都序列化并恢复游标，尝试过期存档与无效选项。恢复不派发动作。A、B1 各开灯一次，B2、C 不开灯，B2 返回塔门后仍可离开，四条路线都有 fog_final 标记。游戏自己保存灯和道具等世界状态，按同一检查点与剧情存档一起还原。
- 实测环境为 Godot 4.8 stable 标准版无界面回放及主场景启动，Unity 7000.0.0b2 编辑器批处理回放。此处的动作是测试监听器，实际游戏的灯、配音和镜头要在目标工程复核。没有进行移动端或 Web 构建验证。

## 新版发出之前

开发 Agent 在 game sync 预览读取 check.save_review。也可离线执行，输入为 SparkStory 的剧情存档部分。整份宿主存档始终由游戏保管。

~~~sh
python -m commands game check --package new/story.json --previous-package old/story.json --manifest actions.json --save old/story-save.json --json
~~~

| save_review.recommendation | 如何处理 |
|---|---|
| compare | 没有指定旧档，只比较两个运行版本 |
| keep | 运行内容一致，所给剧情存档通过当前格式检查 |
| test_copy | 仅对白正文变化，记录原位置 candidate_at。用独立槽和配套游戏状态复测，仍需作者核对情节含义 |
| new_slot | 结构、人物、选择、条件、标记或动作变化。保留旧版和旧档，提供新版新局入口 fresh_entry |
| blocked | 有其他问题或旧档不属于所给旧包，先修复再核对 |

旧档与当前包不符仍会报告 stale_save 并返回 5。建议不代表读档成功，不会写新存档。跨版恢复需要游戏侧显式迁移和验证。带上版交接单的 game report 会给作者端返回 same、dialogue 或 structure，不带玩家档案。

## 游戏持有背包和存档

两端都有两个接入层次。直接播放用 SparkStory。带存档的 [Unity 样例](Unity/FogHarborSample.cs) 和 [Godot 样例](Godot/main.gd) 使用 SparkSession。把对应的 Story 和 Session 文件成对引入。旧工程请在隔离副本升级，game sync 保留自有代码，不替换脚本。

每个游戏存档槽创建一个会话。新局从游戏读取起始库存。读档用 Load 或 load_slot 直接恢复，不能同时传入起始库存。会话沿用原来的进入、事件与离场判定，先在候选游标上推进，再让游戏同步处理旧版本号、候选存档与这一刻的动作。提交失败保留原游标。未提交前不要做不可撤销的外部操作。游戏负责版本冲突、存储事务和动作幂等。详情见[开发 Agent 接入指南](../../server/skills/sparkarc-game/SKILL.md#接到已有游戏的存档)。

可运行的[公会示例（Unity）](examples/clocktown/GuildHost.cs)与[公会示例（Godot）](examples/clocktown/guild_host.gd)演示两个会话争用同一份存档。引擎验证脚本还会逐步拒写一次、重试并比较动作、库存与任务进度。以随包的 `presenter/Portable/examples/clocktown` 目录作为 game init 的源，会额外带上这两份脚本。脚本在隔离工程自己的 .sparkarc-guild 目录逐版本保存世界和剧情，临时文件读回一致后才发布。默认演练还会在奖励写入成功后丢弃一次回执。旧会话重放必须被拒，重新读盘后任务已结算且奖励只到账一次。确认重读与防重放成功后，日志另附 `SparkArc.LostAck.v1 <引擎名> <剧情摘要>`。`game report` 将其记入可选的 `lost_ack` 引擎列表。旧日志缺少这项时只展示原有记录。两端默认播放器都可手动留本机书签，书签不跨引擎。

按[开发 Agent 接入指南](../../server/skills/sparkarc-game/SKILL.md#接到已有游戏的存档)分别启动交信、结算和核账三个进程。核账可反复执行，不应再次扣信件或发银币。另有单次故障演练，在独立临时槽模拟写入失败、重试和损坏记录。出现异常请保留现场。此演练仅供本地单写者使用，不负责硬件故障恢复、并行事务、归档清理或游戏正式存档。

### 让过场结束通知只推进原来的等待

在等待事件时点「两秒后通知」，马上点「模拟事件」或「重新开始」。即使下一扇门也等同名信号，先前安排的通知也不会打开它。仅等待两秒则正常进入后续。两端样例都可以这样试。

动画、战斗或联网任务开始时，向当前会话索取这次等待的对象。收到通知后，在主线程取回宿主**此刻使用的会话**，用原对象和实际信号恢复。若切换了槽、重新读档或提交过新状态，旧对象无效。提交失败且会话没有变化时可以重试。等待对象只在内存中使用，不进存档。宿主仍须校验事件来源和游戏条件。

| 操作 | Unity | Godot |
|---|---|---|
| 启动异步工作前记录当前等待 | `var wait = session.CaptureWait();` | `var wait = session.capture_wait()` |
| 通知到达后，尝试推进当前会话 | `currentSession.ResumeWait(wait, signal)` | `current_session.resume_wait(wait, event)` |

未等事件时第一步返回空。第二步返回 false 时不发奖、不强制跳转，也不能改用新的等待对象重投这条旧通知。原有同步 Resume 和 resume 保留。升级已有工程时同步更新 Session 和调用方，game sync 不覆盖宿主脚本。

## 任意剧情包的重开演练

生成新工程后，在各自工程内用两个独立进程写档、读档。Unity 验收入口由 Run 改为 SaveRoutes 和 RestoreRoutes，Godot 用 `--script verify.gd -- save` 和 `--script verify.gd -- restore`。两阶段自动比较每条路线的剧情存档，读档后继续播放并核对结果，停留在首步的路线直接核对停留状态。默认验收不落盘。试演档 .sparkarc-replay.json 仅供隔离工程使用，不提交、不发布。双阶段日志配对见[作者回执](../../docs/project/cli.zh-CN.md#让作者看清重开后能否接续)。

## 扩展一个引擎

1. 使用 [game_package.py](../../server/story/game_package.py) 的 GamePackage 为唯一编译输出定义。按 format 区分 v1 与 v2，拒绝未知版本。revision 绑定该次编译的可运行内容，用于检查存档兼容，不代表授权。entry 是首句在 lines 里的编号，不能假设为零。
2. 进入一句时显示 scene、speaker 和 text，把 actions 的 name、args 发往游戏显式绑定的处理器。不要通过字符串执行任意脚本。重绘、恢复和无效输入都不再次派发动作。
3. 有 choices 时等待玩家选择一个合法下标，否则走 advance。沿边先记录非空 mark，再进入 to。-1 表示结束。标记只是完成记录，不推导重复进入权限。不要自己猜后继场景。循环必须由输入推进。
4. 游戏存档带 revision、at 和 marks。目标版本或编号无效时返回失败并保持现状。游戏需要自行管理玩家身份、存档真实性和跨版本迁移。接收可信构建产物，禁止直接执行网络上传的未审核作品。
5. 接受同一 routes.json，并验证新增特性可在各适配器运行。增加内容类型前优先判断能否在编译期转成已有的对白、出口和动作。只有引擎确实需要新行为时才协商新能力或格式版本。

## 可玩任务《最后一张船票》

在 server 运行 `python -m commands game init --source ../presenter/Portable/examples/ferry --output ../.tmp/ferry --json`。独立包中的示例目录相对包根为 presenter/Portable/examples/ferry。玩家把唯一的船票交给妹妹或留给自己。检票后船票归零，等待靠岸，再决定是否看见对岸的灯。样例里的模拟事件按钮代替真实游戏的渡船到站通知。

### v2 的进入、结算与存档

含 conditions、effects 或 trigger_event 的剧本自动使用 sparkarc.game.v2。编译器把场景规则汇总到 rules，各项 entry 指向场景首句。只有前往场景入口或结束时结算，嵌套选项回到父级的下一句不结算。动作只在进入可播放台词时触发。

- 最多 32 个有符号 32 位整数计数器。conditions 支持单条比较或一层 all，缺值暂停。effects 支持 set、add、unset，add 对缺值从零开始。结算越界或超出容量时整组放弃，标记和位置均不推进。组内最多 64 项。
- 先结算离开的场景并记录 once_key，再检查下一场是否已完成、条件与事件。等待时 Current 为空，须区分 Pending 和结束。宿主用 SetCounter / set_counter 同步游戏变量，再调用 Resume / resume 并传入匹配的事件名，无事件时使用空参数。失败时禁止派发动作。一次性场景重复进入会停在入口，宿主可结束对话。
- 存档增加 pending 和 counters，包含等待中的目标位置。恢复不会重新结算或重放当前动作。routes.json 中 events 按到达时序排列，counters 列出预期最终的全部 key、value 对，缺省均为空。v2 新局可用 initial 注入最多 32 个不同键的整数，结构同 counters。读档时不传初值。

### 停钟之夜

作者可直接在引火的「试演灵感 → 打开作品」打开 [story.arc](examples/clocktown/story.arc)。要按预设路线体验，请让开发 Agent 生成[多场交接单](../../docs/project/cli.zh-CN.md#多场剧本交给作者试玩)。试演允许从旧分岔改选、修改当前台词并下载，游戏中的动作只显示提示。

把上述 ferry 换成 [clocktown](examples/clocktown/story.arc)，即可试跑六种玩法的 [11 条路线](examples/clocktown/routes.json)。样例可模拟补入缺少的计数器、触发游戏事件，展示计数与 notice 通知。示例值取自比较阈值，实际判断仍依赖比较运算符。正式游戏须从自己的系统取值。

要验证玩家无法进入某场景，用 `"stop":"played","stop_scene":"失物公会"` 代替必填的 ending。按顺序区分 played 已完成、blocked 已知条件不满足、missing 变量未提供、event 等待外部信号。可另加 ending 确认此前出现的台词。仍须完整核对已消费的选择、事件和结算。回执中的 completed 代表验收通过，stopped 表示玩家停下的原因。

## v1 适用范围

输入限 4 MiB、单个 UTF-8 ARC 文件。普通剧本继续生成 v1，支持对白、旁白、选择、分支返回、显式跳转、文本参数动作和 once_key 完成记录。未指定跳转的场景完成即结束。省略网页独有的演出、导语和创作笔记。重名场景、缺失目标和暂不支持的规则会阻止编译。需要更复杂的条件、全局注册表或正式动作清单时，参阅 [Unity SQLite SDK](../UnitySDK/README.md)。

## 技术选型依据

[Godot 官方 C# 说明](https://docs.godotengine.org/en/stable/tutorials/scripting/c_sharp/index.html)说明标准版没有内置 C# 支持，Godot 4 的 C# 还有网页导出限制。因此先用标准版和[原生 JSON 接口](https://docs.godotengine.org/en/stable/classes/class_json.html)做轻量适配。[Yarn Spinner 的 Godot 集成](https://github.com/YarnSpinnerTool/YarnSpinner-Godot)和 [Godot Ink](https://github.com/paulloz/godot-ink)保留为已有工程的互操作参照。Unity 使用 TextAsset 便于拖放和打包，避开[不同平台直接访问 StreamingAssets 的差异](https://docs.unity3d.com/6000.0/Documentation/Manual/StreamingAssets.html)。

### 给样例绑定本地配音

由开发助手执行 [生成引擎配音目录](../../docs/project/cli.zh-CN.md#生成引擎配音目录)，将生成的 voices 文件夹分别放在 Unity/Assets/Resources/ 和 Godot/ 下，目录结构为 voices/游戏包版本/游标.wav。使用原有 Unity 场景时确保只有一个启用的 AudioListener，新建样例场景会自动添加。Godot 编辑器需先导入 WAV，导出时将对应资源加入导出预设，默认资源名单不含后加的动态音频。

两端只在成功切换游戏位置后尝试播放，等待、无资源、结尾时停止。缺少配音不影响推进。样例使用单语言，更新游戏包后必须重新核对版本和游标。未验证独立导出包的声音。

### 给样例加入译文字幕

由开发助手[核对字幕](../../docs/project/cli.zh-CN.md#检查游戏字幕)，将作者授权的 captions.json 放到 Unity/Assets/Resources/ 或 Godot/ 根目录。每次只挂载一个语种。按剧情版本和当前游标显示译文，错版或缺译时使用原文。可随时切换原文，选择、书签和配音仍跟随原来的剧情。此文件不翻译选项、场景名、说话人或菜单。Godot 导出预设已列入字幕文件，公开分发前请确认授权。
