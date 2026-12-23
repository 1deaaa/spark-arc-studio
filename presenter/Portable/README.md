# 一份《雾港来信》，两个游戏引擎

这是可运行的跨引擎样例，目标是让游戏只需处理输入、显示、保存和动作。编剧继续编辑[同一份 ARC](../../client/src/examples/fog-harbor/story.arc)。编译器统一决定嵌套选择如何返回、显式跳转到哪里、哪些动作会发生、何时标记场景完成。引擎适配器不解析 ARC，不需要 Python 服务、网络或模型。

## 先用自己的故事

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
| Unity | 把 Unity 目录下的文件连同 Editor 子目录复制到空工程 Assets/SparkArcPortable，两份 JSON 放在 Assets 根目录 | 在场景空物体上挂载 FogHarborSample，拖入 story.json，可选绑定 Light，按 Play |

Godot 侧使用标准 GDScript，导出游戏时在非资源文件过滤器里包含 story.json。Unity 使用 TextAsset、JsonUtility 和 IMGUI。使用精简工程时启用 com.unity.modules.jsonserialize 和 com.unity.modules.imgui。该示例不依赖原有 SQLite SDK。中文显示需要有相应字形的字体。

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

## 扩展一个引擎

1. 使用 [game_package.py](../../server/story/game_package.py) 的 GamePackage 为唯一编译输出定义。format 必须为 sparkarc.game.v1。revision 绑定该次编译的可运行内容，用于检查存档兼容，不代表授权。entry 是首句在 lines 里的编号，不能假设为零。
2. 进入一句时显示 scene、speaker 和 text，把 actions 的 name、args 发往游戏显式绑定的处理器。不要通过字符串执行任意脚本。重绘、恢复和无效输入都不再次派发动作。
3. 有 choices 时等待玩家选择一个合法下标，否则走 advance。沿边先记录非空 mark，再进入 to。-1 表示结束。标记只是完成记录，不推导重复进入权限。不要自己猜后继场景。循环必须由输入推进。
4. 游戏存档带 revision、at 和 marks。目标版本或编号无效时返回失败并保持现状。游戏需要自行管理玩家身份、存档真实性和跨版本迁移。接收可信构建产物，禁止直接执行网络上传的未审核作品。
5. 接受同一 routes.json，并验证新增特性可在各适配器运行。增加内容类型前优先判断能否在编译期转成已有的对白、出口和动作。只有引擎确实需要新行为时才协商新能力或格式版本。

## v1 适用范围

输入限 4 MiB、单个 UTF-8 ARC 文件。支持对白、旁白、选择、分支返回、显式跳转、文本参数动作和 once_key 完成标记。未指定跳转的场景完成即结束。省略网页独有的演出、导语和创作笔记。输出摘要列出动作名及略过演出的节点数。重名场景、缺失目标、条件、效果和暂不支持的元数据阻止编译。原始 ARC 解析器仍有容错行为，建议使用工作台已确认的稿件。此子集用于跨引擎验证；需要任务条件、变量效果、全局注册表或正式动作清单时，继续使用 [Unity SQLite SDK](../UnitySDK/README.md)。

## 技术选型依据

[Godot 官方 C# 说明](https://docs.godotengine.org/en/stable/tutorials/scripting/c_sharp/index.html)说明标准版没有内置 C# 支持，Godot 4 的 C# 还有网页导出限制。因此先用标准版和[原生 JSON 接口](https://docs.godotengine.org/en/stable/classes/class_json.html)做轻量适配。[Yarn Spinner 的 Godot 集成](https://github.com/YarnSpinnerTool/YarnSpinner-Godot)和 [Godot Ink](https://github.com/paulloz/godot-ink)保留为已有工程的互操作参照。Unity 使用 TextAsset 便于拖放和打包，避开[不同平台直接访问 StreamingAssets 的差异](https://docs.unity3d.com/6000.0/Documentation/Manual/StreamingAssets.html)。
