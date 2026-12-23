# 引火命令行

从仓库根目录执行 `python -I scripts/build_cli.py dist/sparkarc-cli.zip`，得到[独立客户端](cli-portable.zh-CN.md)。构建器拒绝覆盖已有包。解压后仅安装包内 requirements.txt，使用 `python -I 解压目录` 替换以下命令前缀 `python -m commands`。公开技能和雾港虚构样书随包提供，无需服务端框架。

在 server 目录使用项目 Python 环境执行以下命令。帮助和结构查询不需要运行服务、模型或登录。这里以 python 代表已确认的项目解释器。

```text
python -m commands --help
python -m commands reference
python -m commands capabilities
python -m commands schema scene.read
python -m commands scene read --help
```

reference 离线生成 Markdown 速查表。每条示例是启动命令之后的参数，schema 和 capabilities 的 example_argv 提供相同的字符串数组。请将项目名与文件名换成真实值。速查表中的 client 路径相对独立客户端目录，在 server 下运行时需前置 ../。

## 读取自己的项目

连接运行同版后端的实例。通过本地安全凭证管理工具向进程环境提供 SPARKARC_MCP_KEY，使用[统一 MCP 服务](mcp-integration.zh-CN.md)的本人凭证，不能填模型密钥。SPARKARC_URL 默认为 http://127.0.0.1:6688，远程要求 HTTPS。核对实例归属后再传入凭证，客户端不跟随 HTTP 重定向。不要把密钥填进脚本、命令行或问题报告。

```text
python -m commands project list --json
python -m commands workspace check --project 示例 --revision fog-1 --json
python -m commands sample preview --project 示例 --json
python -m commands work list --project 示例 --offset 0 --limit 50 --json
python -m commands work inspect --project 示例 --path 开端.arc --limit 10 --json
python -m commands work search --project 示例 --query 灯塔 --scope novel --limit 20 --json
python -m commands chapter list --project 示例
python -m commands scene read --project 示例 --chapter-index 0 --scene-index 0 --json
python -m commands outline read --project 示例 --chapter-index 0
```

workspace.check 使用本客户端示例清单中的 revision，检查服务端两类稿件资源版本、当前作品目录与可选文本模型配置。storage 为 new 表示保存首稿时才会创建目录，readonly 或 invalid 需要先检查权限或目录类型。sample 为 missing、invalid 或 mismatch 时检查安装包与客户端版本。model 为 missing 时仍可手动创作，unknown 表示配置服务不可用，configured 只说明有已配置凭证的文本模型。自检不会请求模型、验证额度或尝试创建文件。命令成功表示自检已执行，具体诊断见 data。

sample.preview 检查当前项目工作区、内置样例版本、同名稿件和目录写权限。writable 为系统权限预检，实际创建结果由保存回执确认。在桌面作品管理器选择「复制示例」并确认后才会创建小说或剧本自由稿。外部命令凭证仅能预览。

work.list 仅列出作品 stories 目录中的正文元数据，不返回内容。workspace_mode 是原工作区模式，novel_count 和 arc_count 是两类稿件数量。用 next_offset 继续翻页，值为空时停止。文件清单按文件元数据排序，变动时重新查询。将 items 中的 path 原样传给 change inspect。不可按文件标题和章号自动关联两种稿件。

### 改名或移卷后找回原稿

首次运行 work list 时，保存返回的 project_instance 和目标稿件的 unit_id。盘点只读，旧稿无需统一改名。后续可把下方占位符替换为 64 位标识。

```text
python -m commands work list --project 示例 --unit-id <稿件标识> --json
python -m commands work inspect --project 示例 --unit-id <稿件标识> --json
```

- work list 使用 --unit-id 时，计数和分页只包含匹配稿件。结果为空时请重新盘点，勿按同名文件继续写入。work inspect 可单独传路径或标识，两者同时传时会检查是否一致。MCP 的 list_manuscripts 与 inspect_manuscript 使用相同参数 unit_id。
- 从项目管理改名后，使用新项目名查询，project_instance、稿件标识、批注与选段仍可沿用。写入确认、提案和运行恢复依旧按项目路径与实例隔离，改名后重新预览。首次改名会生成本地 .sparkarc-work.json 及账号私有 .sparkarc/lineage 记录，备份请连同 .sparkarc/units、.sparkarc/notes 保留。关联依赖实际目录实体，直接搬目录到新机器无法保证沿用。跨账号或机器请使用 .spark 建立副本。
- 文件实体在同一项目和卷内改名、重排、移动时保持身份。通过统一正文保存入口替换文件也延续身份。复制件独立，硬链接或无法取得文件号时 unit_id 为空。标识不授予访问权限，也不能代替提交时要核对的 revision。
- 编辑器的小说续写位置使用同一标识。旧记录先按完整路径恢复，成功读取后升级。已有标识找不到时不会回退到旧路径。外部程序直接重写、跨卷搬迁、从备份还原到新目录都可能改变身份，需重新核对。备份用户数据时连同个人目录下的 .sparkarc/units 一并保存，单独带走该索引不能跨项目恢复绑定。

work.inspect 传入的 path 必须与清单中的相对路径完全一致。单文件上限为 2 MiB。小说返回版本和可见正文计数，剧本另返回分页的场景摘要。options 包含嵌套分支的选项总数，targets 是显式跳转名，actions 是事件名，backgrounds 是演出引用，catalog_backgrounds 仅说明本页引用出现在可绑定背景清单中。实际文件和游戏回调需要单独验证。跨页版本有变化时应从第一页重新读取。

章节索引从零开始。省略场景索引读取整组。旧 MCP 的 -1 哨兵由兼容入口处理。输出正文沿用当前创作工具的文本格式，可能同时包括大纲说明和文件内容。读取完成不代表对应场景已有保存的正文。

## 发布前检查剧本

```text
python -m commands work preflight --project 示例 --json
```

使用与 SQLite 发布相同的读取和解析流程。逐份核对已保存的 ARC，再检查整部作品内显式跳转目标是否唯一。遇到空稿、损坏指令、未知标签或跳转错误时，命令返回退出码 5。按 problem.path、scene、line 和 reason 修正首处问题后重查。目录级错误的路径为空。文件和场景计数只包括已完成解析的部分。

退出码 0 表示本轮没有发现阻止发布的源文件问题。请同时核对 ignored_visuals，它按相对路径列出运行库忽略的旧视觉指令行号。命令不写入运行库，也不验证游戏动作绑定。正式发布会重新检查当前稿件。

## 逐句同步小说改编

选中新版小说正文，点击「对照草稿」，选择要修改的草稿。「逐句同步」中先选原句，再点一条或多条台词。舞台即时预演，划线表示原台词，再点同一对可取消。每次最多更新 64 条，未选择的台词和出处、说话人及两个结局保持原样。确认前不改草稿，整个过程不写原稿。

- 在草稿中展开「锁定台词」，勾选后保存。整段换绑、自由改写或恢复前，先取消全部锁定并单独保存。每份草稿最多锁定 128 行，最多保留 128 行独立出处。
- 「逐句出处」可回到对应原文或复制单句引用给 Agent。整段基线仍指向原选段。含逐句出处时，ARC 下载不附加整场出处。自由改写或整段换绑需确认解除逐句关联。「上次关联」可恢复上一版台词与出处。
- 现有作者草稿接口增加 lines 操作。pairs 的 source、target 是选段和已存台词中的从零开始的物理行号，计入空行，但不能选择空行。行号只在提交的选段和草稿版本内有效。旧客户端省略 locked_lines 时保留原锁定，不能绕过保护修改台词。

## 给选段添加画面

打开「选段试玩」中的「画面轨道」，点台词序号跳到对应台词。分别指定背景、立绘、插图。三条色带表示本句显式设置的轨道。选择「收起」可结束插图或隐藏立绘。插图显示时覆盖背景和立绘，切换背景会清除上一张插图。使用上传按钮时图片立即加入项目素材库，绑定关系在保存草稿后持久化。下载 ARC 会附加已绑定的 @show 引用，图像文件需随项目交付。

逐句同步会保留手调画面。新词与镜头确认时的台词有差异时，选择该句核对画面，点击「保留画面」并保存。自由输入或整段替换可能改动句序，镜头转到待重连列表。选择没有镜头的台词后点击「接到当前句」。移除引用不会删除素材。每份草稿最多 128 个主线镜头，分支结局沿用主线场景。

## 从游戏场景找回小说选段

在小说编辑器选中原文，改编并保存草稿。用「回到原文」核对位置，或「复制选段引用」交给 Agent。下载 ARC 前可勾选附带出处，默认关闭。引用覆盖整个场景，包含稿件身份、整章可见正文的 SHA-256 和码点范围，不含小说原文、构思、批注或路径。下载的改编台词和分支本身仍然可见。跨项目传递时，摘要和标识可能关联同一来源，请按需分享。

```text
python -m commands work passage --project 示例 --unit-id 稿件标识 --body-digest 可见正文摘要 --offset 0 --length 5 --json
```

参数可以从复制的引用、work inspect 返回的 scenes[].passage 或游戏包的 source_map.passages[场景名] 取得。也可用 work search 返回的小说命中，length 取 matched 的 Unicode 码点数，换行计一个码点。offset 从零开始。MCP 对应 locate_novel_passage。

- verified 表示当前可见正文和保存时相同，返回最新路径、稿件版本和从 1 开始的 line、column、end_line。改名、移卷或单独修改构思不影响定位。
- changed 表示可见正文有变化，保留稿件位置但不返回选段坐标。让作者重新选段核对，勿按相同句子自动换绑。
- 原件删除或身份无法确认时查询失败。旧批注、改编草稿没有身份和摘要时仍按保存路径和当时版本核对。手工替换文件或从其他实例还原可能改变身份。

## 旧稿迁移前先查跳转

```text
python -m commands work links --project 示例 --path 开端.arc --json
```

从 work list 复制 ARC 路径。CLI 和 MCP 的 preview_scene_links 都只读已保存的原稿。按单稿游戏包的作用域，先统计全稿同名标题组数 duplicate_names、歧义跳转数 ambiguous_jumps 和缺失跳转数 missing_jumps，再按原稿行号分页。沿 next_offset 传入 --offset，若 revision 变化则从头读取。

每条声明按本稿标题精确匹配。unique 表示名称唯一，ambiguous 表示需人工选择，missing 表示本稿找不到目标。candidate_lines 最多列出前 10 个候选行，完整数量见 local_titles。可用下方跨稿查询查找其他候选。预览不会自动绑定、分配永久编号或重写正文，声明匹配也不保证该行在游戏中可达。

## 把一处剧本内容交给 Agent

在桌面或移动端的场景信息里打开「稿内引用」。先核对已保存剧本的行号、同名跳转和缺失目标。确认补齐后，编辑器会在全稿尚无标识的场景、选项、动作和演出声明下插入 `@ref 类型 标识`。例如选项的标识位于选项开始标签之后。待补数为零时无需再次写入。使用旧编辑器的协作者应先升级，旧版可能拒绝打开或丢弃标识。

点击「复制引用」得到 unit_id 和 ref_id，连同项目名交给 Agent。例如要求它「定位这个选项，核对上下文后给出两版更有悬念的文案，保留原跳转」。

```text
python -m commands work objects --project 示例 --path 开端.arc --json
python -m commands work objects --project 示例 --unit-id 稿件标识 --ref-id 对象标识 --json
```

CLI 和 MCP 的 list_arc_objects 只读。items 给出当前名称、类型和行号。total 与 pending 始终统计整稿。blocked_line 非空时先检查该行。空结果不允许按同名猜测。跨页沿用 next_offset 并核对 revision。复制整份稿件后即使内部标识相同，稿件身份也不同。手动移动声明时一起移动标识，在同一稿件内复制片段时去掉副本的标识行，再从编辑器补齐。引用不改变 @next 的名称匹配规则。

「稿内引用」可跳至第一处素材问题。work objects 和 list_arc_objects 同样核对显式的网页背景、立绘和插画。asset_issues 是当前筛选范围内的问题总数，first_asset_issue 为从零开始的首个问题偏移，可传给 --offset。items[].asset 给出原标识 reference、匹配到的标题 title 和状态 status。

- id 表示清单键和 ID 一致，legacy 表示按唯一的旧键或内嵌 ID 定位。改标题不影响引用。
- missing 表示无记录，ambiguous 表示多个记录争用同一标识，wrong_type 表示类型错误，unavailable 表示文件缺失、为空或路径不可用，invalid 表示清单无法读取。按行核对原素材，再在节点编辑器重新选择。不会根据同名标题自动替换。
- 检查依据当前项目清单和本地文件状态，未解码图片。常见颜色和隐藏指令不作素材处理。自动立绘、动作参数和引擎侧资源不在此范围。剧本 revision 不涵盖素材变化，调整清单后请刷新。

## 核对场景引用

```text
python -m commands work references --project 示例 --scene 塔门 --json
```

按名称精确匹配已保存剧本中的标题（title）和显式跳转声明（jump）。line 是原文件行号，从 1 开始。source_scene 是声明附近的场景标题，标题过长时省略。local_titles 表示当前文件内有多少个同名标题。若为 0，检查是否缺少跳转目标，若大于 1，由作者核对歧义。跨文件同名不保证引擎可跳转，运行结果以对应版本的回放和引擎验证为准。

每页最多扫描 50 个清单条目，limit 为 1 到 100。即使本页为空也要沿 next_cursor 继续，直到为空值。检查 skipped 中的文件，尤其是超过 2 MiB 的正文。改名时先核对 revision，扫描中途若移动或修改了文件则重新查询。编辑器里的「查作品中已保存的同名引用」使用同一入口，当前未保存的改名预览仍以编辑器内容为准。

## 查前文

小说编辑器的「查前文」、命令 work.search 与统一 MCP 的 control_search_manuscripts 共用可见正文检索。使用单行字面短语，不区分大小写。scope 可取 novel、arc 或 all。小说查正文，剧本查引言、对白与选项，包含互斥分支。搜索命中不等于角色在某条路线中已经获知该信息。

每页检查最多 50 份清单文件，另由 limit 限制命中数。若 next_cursor 有值，将其原样传给 `--cursor`，保持查询与范围不变。空页也可能有后续。skipped 列出本页未能检查的稿件，例如编码损坏或超过 2 MiB。搜索不加载模型，不创建向量索引。修改作品后从头查询。

line、column 标识解析后可见文本中的行和列，从 1 开始。before、matched 和 after 是原句片段，可能含未发布内容。编辑器跳转会核对版本并选中原句。改稿时重新用 change.inspect 核对原始文件，禁止直接把可见文本坐标当作补丁偏移。

## 复现工作台路线

在已保存的剧本中打开「路线试玩」。浏览器在本机保留最近的阅读位置、经过的场景与选项结构。保存新版本后，可点击「用上次选择复测新稿」。工作台会从头执行原选择，比较沿途的场景位置、对白数量、说话人、跳转和选项。路径一致时回到原阅读位置，结构不同则提示重新选择。台词含义和角色知情需要重新核对。旧版记录缺少结构信息时，需要重新试玩一次。

复制复现信息到本地 route.json。用 work.list 查到原稿精确路径后执行以下命令。

```text
python -m commands work replay --project 示例 --path 开端.arc --input route.json --json
```

也可以使用 `--input -` 从标准输入读取，或调用统一 MCP 的 `control_replay_manuscript`，将复制的 JSON 对象传给 recording。记录包含 format、revision 和 steps。每次推进写入 null，每次选择写入从零开始的选项序号。上限 4096 步。按 next_offset 翻页，visit 从 1 开始且跨页累计。address 从零开始，依次为场景、对白、选项、子对白，嵌套时继续追加选项和子对白。例 `[0,3,1,1]` 指第一场第四句的第二个选项下的第二句。

state 为 line 表示停在当前句，end 表示已到稿件末尾。invalid 或 stale 时 CLI 返回 5，检查 error 并从对应版本重新导出，不要手改版本号。waiting 标记需要外部输入的场景。此命令沿 Web 结构回放，顺序经过下一场，不验证宿主条件、奖励结算或引擎回调，不返回正文和构思。

#### 变量与事件沙盒

在路线试玩中展开「变量与事件沙盒」，填写初始变量，例如 `{"score":1}`，外部事件按发生顺序每行一个。试算从头重放至当前访问，包含已经录下的本步出口。更改初值后重新试算，原路线、游戏存档和正文均保持不变。试算后可以命名并「在本机另存路线」。同一稿件版本最多保存 12 条，包含完整选择、当前访问、初值、事件、已完成的单次标记和断点。恢复时不会自动请求服务端。旧记录缺少的标记和断点默认为空。默认剪贴板记录只保留结构回放所需信息。

1. 先通过试玩录下一段选择。进入嵌套选项后，点当前选择路径上的任一层可返回当时的分支。选择其他出口会从该处重录。
2. 在某句台词处设断点。断点按当前稿件版本内的台词位置匹配，循环中的多次访问都会列出来。用下拉列表回到任一访问，只定位，不试算。
3. 回到前面，点「单步」或「继续到断点」。这两项沿已录选择试算，停在目标台词的出口之前，遇到条件不满足、单次标记或事件等待时优先停在那里。没有后续断点时跑到录制末尾。要预览目标台词的已录出口效果，点「试算这条路线」。
4. 填入缺失变量或下一个事件后重新试算。需要下次继续时另存命名路线，恢复后可以沿已录选择继续。调试不写正文、不执行游戏回调。

CLI 和 MCP 在复现对象中增加可选字段 `"sandbox":{"variables":{"score":1,"key":null},"events":["bell"],"played":["intro"]}`。省略字段时沿用结构回放。启用后，进入场景先检查 once_key 是否已完成，再检查 conditions，再按顺序消费 trigger_event，离开场景时结算 effects。可重复进入的场景每次需要再提供一次事件。单次场景结算成功后本步 marked 返回完成键，下次进入先暂停，不再消费事件。played 为初始完成键列表，最多 128 个。进入终点也会结算最后一场，尚未录下出口时保留原值。每步 sandbox.before 和 after 对应前后变量，consumed 是累计消费的事件数。

支持 32 个变量、128 个事件，变量值支持布尔、32 位有符号整数、短字符串和显式 null。未设置与 null 不同。可视化表格输入 null 表示空值，输入 "null" 保留字面字符串。条件支持单个 `{"var":"score","op":">=","value":1}` 和数组组合 all、any、not（均不命中）。每个组合只用一种运算，最多 64 项、8 层，空组不限制进入。缺变量且不能决定结果时暂停，规则格式错误优先报告。同类型可判等和不等，null 可与其他值判等和不等，整数支持大小比较。复杂组合请用 JSON 源码编辑。

每场最多 64 个效果。set 必须带 value，unset 移除键。add 加负数实现扣减，未设置时从 0 开始，显式 null 和布尔值不参与计算。mark_played 和 unlock 将变量设为 true，独立于 once_key 的完成记录。算术超界或不支持的效果会中止整组结算。界面显示本步前后差异。此沙盒按 Web 路线行走，不调用宿主动作、不读取游戏存档，也不复现 Unity 的宽松类型转换或选场策略。

暂停时 CLI 返回 5。先看 paused_at（从零开始），再看 pause.status。pause.field 指向条件或效果，例如 conditions.all[1].value。played 表示单次场景已完成，missing 需要变量，event 需要下一个事件，blocked 表示条件不满足，unsupported 表示超出模拟范围。分页超出暂停点仍可取得暂停原因。

### 角色知情检查

在「路线试玩」展开「角色知情检查」，选择角色和事实，给台词添加前提、变更或当前访问的例外。在本机同一稿件版本中可切换路线验证同一标注，点击结果中的来源序号回看原句。浏览器复制复现信息时省略标注，避免把私人构思带给外部工具。需要通过 CLI 或 MCP 检查时，可以在路线对象中显式传入 notes 数组。以下是《雾港来信》的片段示例，address 取自同版 work.replay 的 stops。

```json
[
  {"address":[0,3,1,0],"character":"南星","fact":"口令","kind":"denied","basis":"南星在栈桥，未通过其他渠道获知"},
  {"address":[0,3,1,1,0,0],"character":"南星","fact":"口令","kind":"learns"},
  {"address":[1,0],"character":"南星","fact":"口令","kind":"requires"}
]
```

在工作台点「固定为路线 A」，再回到岔路选择另一条路线，或修订当前标注，然后「对比 A 与 B」。A 在本机保留当时的步骤和标注，B 使用当前录制和标注。卡片按同一主体、事实和视角配对，左右显示首次得知、最后依据、关联前提数及一处受影响台词，点 B 的编号返回原文。重名角色请使用不同的稳定名称。切换版本不会自动继承 A。

CLI 和 MCP 的 work.replay 可在录制对象中增加 baseline，内容为另一份同版本的录制对象，包含 format、revision、steps、notes 和可选的 sandbox，不能再嵌套 baseline。两条路线各自重放。版本不符、路径非法或沙盒暂停时不生成对照。impacts 按确定冲突 conflict、建议复核 review、资料不足 unknown 和无变化 unchanged 分组。共同正史 shared 只指两次输入在分流前得到、有相同依据、无冲突和未决前提的作者正史，不代表检查过全部可能路线。

标注的 perspective 缺省为 belief（角色认为），还可选 canon（作者正史）、player（玩家得知）、narrator（不可靠叙述）、hypothesis（AI 推测）。后两类只提供待核对线索。相同主体的不同视角不会相互证明。任意标注可通过 prefix 限定到某次访问，与通用标注重合时优先使用精确匹配。比较只在本次请求中进行，不写入项目记忆。

先点标注旁的「预览删除影响」可临时对照移除前后的同一条录制。此时 A 代表当前规则，B 代表少一条标注的情形，不改变已固定的对照或实际标注。取消可返回，确认删除后再生成事实包。affected_count 是 B 路线依据或结论改变的访问数，affected_steps 列出前 24 个步号，removed_uses 是只在 A 中出现的前提数。未走过的分支不参与统计。

改稿后，已保存的上一版路线若尚未通过结构复测，旧版标注只展示原始地址和依据，不跳转或自动绑定新稿。请在新稿核实后再录入。结构复测通过也不代表台词含义未变。

#### 路线检查

在「路线试玩」展开沙盒的「路线检查」，添加检查后运行。按文件保存在本机的检查项会在改稿后保留，复测时使用当前录制和输入。点击首处偏差回到现场。检查整条录制，含停留中的台词。未实际走到结尾时，结局检查不会通过。

CLI 与 MCP 的 work.replay 接受同一组 checks，最多 32 项。示例为录制对象中新增的字段。

```json
{
  "checks": [
    {"kind":"contains","key":"潮声"},
    {"kind":"excludes","key":"凶手是"},
    {"kind":"speaker","key":"阿蓝"},
    {"kind":"ending","key":"归来"},
    {"kind":"variable","key":"open","value":true},
    {"kind":"events","key":"bell","value":1},
    {"kind":"delta","key":"keys","value":-1}
  ]
}
```

有检查项时自动启用沙盒，默认空初态。对白按子串查找，发言人按名字精确匹配，无法据此判断沉默角色是否在场。结局取自然结束前最后一句所属场景。变量按类型比较，缺失与 null 不同。事件只统计实际消耗，整数变化量按末值减初值计算，缺少初值按零处理。verdicts 与检查项一一对应，step 从 0 起算。禁句定位首次命中，缺失和最终状态定位最后可判断的一步。录制失效或沙盒暂停时无结论。分页不改变判断。

#### 自动探索

路线检查下方的「自动探索」会从开头独立试跑，沿用当前初态、事件、单次标记与检查项。点击报告中的「试玩」进入偏差位置，走到其他分支也不会覆盖原录制。点「返回原录制」或关闭后重新打开即可恢复。检查「角色曾在场」时只填角色名，在初态或离场效果中将对应的 `present.角色名` 设为布尔值 true。至少一句台词开始时标记为真才满足检查，沉默角色也能验证。

CLI 和 MCP 继续使用 work.replay。以下为完整输入的结构示例。替换 revision 为当前稿件版本后再运行。

```json
{
  "format": "sparkarc.route.v1", "revision": "替换为实际版本", "steps": [],
  "sandbox": {"variables": {"present.南星": true}},
  "checks": [{"kind":"present","key":"南星"}],
  "explore": {"rules":"arc.v1","mode":"unseen","seed":42,"routes":12,"depth":256}
}
```

- sample 使用固定种子抽样，允许重复。unseen 优先走未访问选项。search 按源码顺序排队探索分支，遇到同一路径上相同的台词位置、进场阶段、变量、标记、事件游标和断言命中状态时停止循环。探索始终从稿件开头开始。若 steps 非空，另对原录制进行常规检查。
- 每次最多 32 条路线，每条最多 1024 步，总计最多试算 4096 步（含重放前缀）。默认 12 条，每条 256 步。超限、无外部输入、数值越界和循环都有明确提示。遇到游戏动作（含外部随机）停止，不尝试执行。
- survey.coverage 依次记录已覆盖数与总数。场景和选项分母包含不可达部分，结局按结构上可能自然结束的末句地址去重。检查覆盖代表至少在一条完整路线执行过，与通过率分开。未走完的路线不下最终结论。unvisited 最多列 12 个选项。抽样完成不保证穷尽。
- survey.trials 中 steps 可以复制到同一版录制重放。focus 是首处偏差或最后停留步，failed 是失败检查的下标，均从零起算。CLI 对录制检查失败、探索有失败或中断、搜索空间超出预算返回 5，并保留完整报告。仅覆盖率不足不会使完成的抽样失败。

#### 自动记忆来源

在「故事记忆」查看失效的来源、受影响人物、事件数量和事实摘录。新吸收的项目稿件按稿件身份与文件版本核对，移卷保留关联，改写或删除后旧场次从查询和写前参考中隔离。核对当前正文后可重新吸收。原始记忆保留，面板最多列出 60 个失效场次，每场最多列 5 条事实。旧记录缺少绑定时单独计数，仍作为待核对的参考。

版本核对使用项目内文件身份、长度和修改时间等元数据，不逐次重读整本书。外部工具原地改写又完整保留这些属性时可能无法识别。自动摘要不授予角色知情权，涉及秘密时请显式指定路线和标注。

#### 给写作 Agent 的事实包

在路线试玩中停到想要续写的台词，打开角色知情检查，选择「复制当前路线事实包」。工作台只提交当前访问之前的选择，包含本句揭示的事实，排除之后的录制步骤。固定另一条路线后还可选「只复制两线共有正史」。复制前请核对标注和依据是否适合分享。

在 work.replay 的录制对象中传入 `"writing_scope":"current"` 或 `"writing_scope":"common"`。需要限定到第 k 步时，steps 只取前 k 个出口（步号从 0 开始）。仅将输出的 writing 交给写作方，完整诊断还含其他路线的依据。

- shared 为两条已录路线在分流前共同确认的作者正史。current 按主体与视角列出本线有依据的已知或明确不知情。uncertain 保留缺依据、有冲突或不可靠的信息。through_step 是检查到的访问步号。
- common 只给 shared，未提供同版 baseline 时为空。needs_route 为真时，应先问作者要写哪条线。过期、无效或暂停的回放不生成事实包。
- 原生只读工具 story_memory_tool 的 scene_task_pack 可传 route，形如 `{"path":"开端.arc","recording":录制对象}`。限定路线时走同一次稿件版本核对，未指定 writing_scope 默认 common，不混入全项目自动摘要。完全省略 route 时仍是原来的通用场景核对，不具备分支隔离语义。工具调用只返回参考数据，不更新正史或用户文件。

每句先检查 requires，再应用 learns、denied、unknown。明确不知情且有依据才报冲突，缺失依据时待确认。exception 须包含意图 basis 和从开头到本句之前的完整 steps 前缀 prefix。重复访问、改走其他分支或稿件换版后需重新判断。单版至多 128 条标注，每句至多 8 个前提。

复测成功后，在「角色知情检查」展开「核对上一稿标注」。点编号查看当前台词，再选「填入本句表单」，修改知情状态和依据并点「添加或更新本句标注」。旧版只提供参考，填写表单不会立即发送或保存。当前稿已有同一标注时优先保留。当前路线没有经过的句子和旧稿特定访问的例外不会列入。改走其他路线后结束本次对照。

在编辑器中可以点击「跟踪到下一稿」。每份稿件最多保留 16 条本机记录。保存新稿后复现原路线，定位原句并核实新版本的前提、获知位置和依据，重新执行检查，翻到对应页再确认关闭。改变选项、改变沿途结构、缺少证据、设置剧情例外或在同一版本改标注均不提供关闭操作。旧记录存有当时路线结构、角色、事实和依据，不附加到复制的路线中。

conflicts 和 unknowns 按整条已回放轨迹计数，任一非零时退出码为 5。每页 stops 中的 observations 列出实际命中的前提和最近证据 evidence_step，从零开始。未到达标注位置时不会产生结论。

## 离线路线检查

在 server 目录使用项目解释器运行。命令只读取指定目录的 manifest.json、story.arc 和 routes.json。每个文件上限 4 MiB。无需服务、密钥或模型。能力清单中的 local 为 true 时，服务端拒绝调用。

```text
python -m commands check route --bundle ../client/src/examples/fog-harbor --route B2 --revision fog-1 --variant broken --json
python -m commands check route --bundle ../client/src/examples/fog-harbor --route B2 --revision fog-1 --variant fixed --json
```

默认 source 检查原文。broken 与 fixed 在回放中替换已标注的汇合句，均不改动文件。B2 两次经过塔门，错误版应报告 fog.password/B2/1 和 fog.password/B2/2。移除清单中对应的否定依据后结果变为 unknown。样本内用唯一选项文字关联事实，重复使用同一选项文字的作品需要先消除歧义。版本为样例声明值，不能用于写入授权。

存在冲突、待确认项或回放错误时退出码为 5。此时 completed 表示检查已经执行，具体结论在 data.findings 和 data.errors 中。

## 离线小说目录预览

```text
python -m commands novel preview --file ../client/src/examples/fog-harbor/novel.md --json
python -m commands novel preview --file ../client/src/examples/fog-harbor/novel.md --starts 1,7,11 --order 1,11,7 --json
```

纯文本、Markdown 单文件最大 16 MiB。自动识别编码有误时可用 --encoding 指定 utf-8、utf-8-sig、utf-16、utf-16-le、utf-16-be、gb18030 或 big5。指定目录时，起始行从 1 开始，按原文升序列出。重排必须列全且不重复。最多 2000 章。输出包含各章开头的原文，分享诊断前请移除。该命令无写入权限。实际导入走登录作者的工作台确认，保留原始字节、章节与导入记录。

## 从多份剧本选场，组合独立的试玩稿

打开场景信息里的「重编剧本」。选一场即可单独提取，切换剧本可继续添加，使用箭头调整顺序。操作只读取已保存的源稿。检查跳转后下载 ZIP，解开得到 `story.arc` 和 `sources.json`。它们不会写回当前作品，避免发布时出现同名场景。重编稿移除构思块，保留场景内的引言、指引、演出、动作和引用。对外分享前请检查其中的创作信息。

「导出方案」生成 `cut.json`，可交给外部 Agent 调序或选取子集。也可以用 work list 查找剧本，再用 work inspect 取得 unit_id、revision 和场景列表。scene_index 是原稿中的场景下标，从 0 开始，翻页时加上该页 offset。将示例中的标识和版本替换为实际的 64 位十六进制值。

```json
{
  "scenes": [
    {"unit_id": "第一份剧本标识", "revision": "第一份剧本版本", "scene_index": 2},
    {"unit_id": "第二份剧本标识", "revision": "第二份剧本版本", "scene_index": 0}
  ]
}
```

```text
python -m commands script recut --project 示例 --input cut.json --json
```

CLI 与 MCP 的 preview_arc_recut 仅返回标题、跳转、来源范围和检查结果，不返回台词或写入项目。作者用「导入方案」打开 JSON，编辑器只采纳三项定位字段，重新从当前项目读稿并检查。版本不符时请重新选场。最多选择 256 场，单稿和输出上限均为 2 MiB，所选原稿总量上限为 16 MiB。

- joined 提醒核对新建立的跨稿跳转，尤其注意第一场和宿主如何进入后续场景。调序不会添加自动跳转。
- missing 表示漏选目标。duplicate 表示场景重名。replaced 表示本稿原目标有歧义，或另一稿的同名场景占了它的位置。shared_ref 表示来自不同原稿的对象标识冲突。出现这些问题或结构无法保留时不提供下载。
- 每条来源记录包含原稿身份、版本、场次和从 1 开始的 start、end、output_line。离线核对可使用下方命令。来源清单是重编时的记录，不能代替原稿备份。调整稿件后请重新生成配套清单。

```text
python -m commands game build --file story.arc --output story.json --json
python -m commands game check --package story.json --manifest actions.json --source story.arc --origins sources.json --json
```

## 重编已保存的小说章节

在小说工作区打开「导入与分章」，将稿件来源切换为「重编已保存章节」。按想要的顺序勾选章节，选择「合为一章并预览」，展开章节，点击预览里的一行即可从该行另起一章。开头 240 个字符以外的位置可展开「按行号调整分章和顺序」直接填写。确认后另存为新卷，原章及其构思、批注保持原样。请先保存编辑区里尚未提交的文字。

外部 Agent 可用 `work list` 取得小说稿件的 unit_id，将下方两个占位符替换为不同的标识，保存成 `重编.json`。例如，第一章有三行可见正文，第二章有两行。先拼成五行，再从第三行切开，最后把后半部分排在前面。

```json
{"units":["第一章标识","第二章标识"],"starts":[1,3],"order":[3,1]}
```

```text
python -m commands novel recut --project 示例 --input 重编.json --json
```

- CLI 与 MCP 的 preview_chapter_recut 只预览，返回每章的起止行、来源段和是否已有相同编排。作者在界面确认写入。来源版本或编排在预览后变化，需重新确认。
- units 最多 100 项。拼接使用编辑器可见正文，去掉构思、清理首尾空白，章间用一个换行符连接。starts 默认保留原章边界，传 [1] 合为一章。order 填完整的起始行排列。总量最多 16 MiB，新章各不超过 2 MiB 且不能为空。
- `work inspect` 的 origin.start 和 end 对应本次导入文件或拼接稿的行号。origin.sources 按阅读顺序列出各原章的 unit_id、当时的 revision 和该章可见正文中的起止行。行号从 1 起，两端都包含。edited 为真表示新章已修改，此时映射只描述发布时的内容。可再按来源 unit_id 查询上一层，核对版本后使用。
- 追溯依赖发布时同卷写入的隐藏记录 .import.json，移动单章不会移除记录。删除原卷、缺少标识的历史导入或只保留正文时，来源可能不可用。作者 ZIP 从 v2 起保存可核对的章节身份及拆合来源。

## 小说作者存档与离线校验

在小说编辑器选择「导出小说」中的「作者私存 ZIP」。盘点、查前文和作者存档都按编辑器顺序先进入各个子目录，再列本级正文。章节序号只在同一目录内比较。调整分卷顺序后请从第一页重新查询。存档含原稿、当前章节和构思，适合自己留存。对外投稿请选对应平台。未解决的保存冲突会阻止下载。导出过程中章节有变动时，先核对正文再重试。

- `chapters/00001.md` 起按作品文件排序记录现存 Markdown 字节，保留空行、构思和行尾空格。
- `originals/00001.txt` 或 `.md` 保留导入文件原编码和字节。旧导入记录没有扩展名时使用 `.bin`。
- `manifest.json` 中 chapters 和 sources 按各自数组顺序对应编号，path 为相对路径或导入文件夹，order 为原稿各章起始行的导入次序。存档上限为 128 MiB 正文及原稿、8 MiB 清单，最多检查 10000 个章节与导入记录文件。存档不含游戏资源、用户配置或数据库。

```text
python -m commands novel verify --file novel-archive.zip --json
```

校验直接读取 ZIP 中的清单、内容长度、摘要、编码与拆章信息，不解压、不联网。报告列出格式、章节数、原稿数、已检查字节数、有身份的章节数（identified）和关联原稿的章节数（linked）。成功返回 0，文件不完整或无法核对时返回 2。此操作用于确认下载内容与清单相符，不校验作者身份。使用支持 v2 的 CLI 校验新存档，该版本也接受 v1。

### 导入整项目后的稿件定位

项目管理导出的新版 .spark 在存在可识别稿件时附带最多 8 MiB 的稿件索引。导入时先核对索引中的文件字节，再把副本发布到新项目，名称冲突时自动另取名称。旧包没有索引仍可导入，不猜测关联。索引摘要用于核对内容，不能证明作者身份或验证全部项目资产。

对新项目中的小说或剧本运行 `work inspect`，restored_from 提供上一份项目的稿件标识、文件摘要和本批次标识。用新 unit_id 加原 ref_id 即可在 `work objects` 定位剧本对象。小说也可以按下方 `work passage --archive` 示例回查原选段。若原本恢复过作者 ZIP，已保存的 ZIP 批次仍可显式查询。再次导出整项目时只记录直接上一个项目的映射，不打包账号私有的批注、提案或审批状态。

### 另存恢复卷

在目标小说项目的「导入与分章」选择作者归档 ZIP。先核对章节、原稿、来源数量和目标卷，再确认另存。需要至少一章，单章最多 2 MiB。按存档阅读顺序合为一个新卷并重新编号，不沿用归档目录，不覆盖原件。卷内的 .archive-sources 和 .restore.json 分别保存原稿与恢复关系，移动卷时请一起保留。改名后仍能识别相同存档。此操作不恢复批注、选段库、游戏资产或项目设置。

每章获得新身份。用 `work inspect` 查看 restored_from 中的恢复批次 archive、原身份 previous_unit 和归档文件字节摘要 digest。v1 没有原身份，无法自动关联原稿或回查旧选段。v2 的拆合记录保留原件当时的身份与版本，不能据此直接访问原项目。

若已保留旧选段引用，可显式指定恢复批次查找副本。body-digest 使用旧选段的可见正文摘要，不能用文件字节摘要代替。省略 archive 时只查原身份。

```text
python -m commands work passage --project 恢复项目 --archive 恢复批次 --unit-id 原身份 --body-digest 可见正文摘要 --offset 0 --length 5 --json
```

## 离线核对改编

从 server 目录运行以下命令。独立包的示例路径去掉开头的 `../`。

```text
python -m commands adapt compare --input ../client/src/examples/fog-harbor/adaptation.json --json
```

[示例对照表](../../client/src/examples/fog-harbor/adaptation.json)演示一段原稿关联一条对白、一个手调镜头与一份锁定录音。输入由作者或工具明确提供，限制 2 MiB。用 `schema adapt.compare` 查看完整结构。

- 每个来源提供唯一 source_id、上次接受的 source_base 和当前 source。删除后传 null。拆分或合并尚未核对时标记 ambiguous。
- 每个目标提供唯一 target、类型 kind、上次接受的 base 与当前 current。原句改写后，把编剧拟定的目标值填入 proposed。配音等依赖用 depends_on 指向同组的目标编号。locked 保护手调值，detached 脱离同步。
- preview 表示可预览候选，preserve 保留现值，unchanged 或 converged 无需再次修改。conflict、locked、needs_candidate、orphan、missing 和 ambiguous 需要作者核对。review_after 列出需先复核的依赖。报告省略正文，标识符请避免包含私人信息。
- 样例预期退出码 5，表示改词后需复听录音。退出码 0 表示无需解决冲突或依赖问题。两种结果均不写入文件或推进基线。接受改动后，按实际采纳范围更新对照表，不能把未采纳的候选直接当成新基线。

## 离线评测

从源码仓库的 server 目录运行 `python -m commands bench run --json`。无需启动服务，使用仓库虚构样例和临时文件。退出码 5 表示有未通过的检查。按 cases 中的 case 和 stage 定位失败，再用针对性测试复现。例如 `python -m pytest test/commands/test_bench.py -k localizes` 模拟落盘异常，确认报告只有 save.stale 失败且后续用例继续运行。

保存一份基线后，可在修改实现后重新运行。以下命令在 server 目录执行，将基线写入自选的本地临时目录，路径以示例表示。

```sh
python -m commands bench run --json > /tmp/sparkarc-baseline.json
python -m commands bench run --baseline /tmp/sparkarc-baseline.json --json
```

Windows PowerShell 7 可用 `$env:TEMP/sparkarc-baseline.json`。基线只从本机显式指定的文件加载，最大 2 MiB。offline-4 要求同版套件、相同样例和相同用例集合。样例摘要覆盖雾港四份输入（含小说）与固定扩展探针，修改样例或探针需要重建基线。旧版报告、重复或缺失的用例返回 2。当前用例失败返回 5，正常通过返回 0。

`comparison.regressed` 为新增失败，`recovered` 为恢复通过，`still_failing` 为仍失败。`changed_fields` 只列变化维度，包含本地实现摘要、Python 版本、工具集合、作品版本及模型相关字段，不回显基线输入值。耗时为单次观测，不参与通过判定。

32 项检查包含雾港路线、80 章稿件定点改动和逆向还原、作者声明的别名和知情前提、ARC 重复访问与过期记录、游戏包编译和旧存档识别。context.tail 检查两轮现场、用户请求和运行状态的顺序与稳定系统文本。fog.adaptation 使用指定原句生成小说、剧本候选，逐行检查编译结果是否仅改变塔门目标对白，并保留选项和动作。model 阶段使用合成外部会话事件，检查撤权、断连、额度耗尽、取消、错误及工具历史。别名来自样例声明，未执行自动抽取。模型、提示、用量为 null 表示未提供。本套件不评价真实模型。知情冲突统计以路线和稿本的组合为单位，重复访问单独验证，不重复计入准确率分母。分母为空时指标返回 null。请勿把本地一次运行的耗时当作性能承诺。

## 生成 Unity 与 Godot 共用的剧情包

在 server 目录运行 `python -m commands game build --file ../client/src/examples/fog-harbor/story.arc --output ../.tmp/game-demo/story.json --json`。命令只在本地新建文件，拒绝覆盖。输出摘要列出格式版本、运行修订、原稿摘要、句数、动作和未导出的网页演出数。给 `game check` 加 `--source 原稿.arc` 可离线重编译核对来源。source_check 为 verified 时，按问题的 source_line 回到对应原稿。若出现 source_mismatch，请先找回打包原稿或重新构建。使用范围与两个引擎的复测步骤见[跨引擎示例](../../presenter/Portable/README.md)。

## 自动化

### 使用同一份官方创作指南

在 server 目录运行 `python -m commands skill read`，按任务传入 `--topic novel`、`interactive`、`unity` 或 `access`。该命令离线可用，支持 --json。统一 MCP 使用 control_read_creation_guide。Studio 的技能管理页可将指南导入个人空间，经过现有质量适配器处理。同名包不会被替换，已导入的副本不会自动跟随发行包更新。

第三方客户端可将仓库 [sparkarc 目录](../../server/skills/sparkarc/SKILL.md) 整体复制到目标项目的 .agents/skills/sparkarc，Claude Code 用 .claude/skills/sparkarc。保留 references，不覆盖已有内容。安装只提供文字方法，访问项目仍需单独授权。客户端能调用 MCP 时也可以跳过安装。

命令通过服务端的 /api/commands/v1/ 加命令标识发起 POST 请求。认证复用 MCP 身份，只允许显式列出的命令。请求体由 project 和 args 组成，主体身份不从参数读取。携带 --json 的服务调用输出 schema_version、command、status 和 data 或 error。帮助和能力描述来自客户端内置契约，不能代表远端一定可用。

退出码 0 表示命令完成，2 表示参数错误，3 表示认证或授权失败，4 表示资源缺失或不可见，5 表示检查未通过或版本冲突，6 表示传输或协议异常，其他失败使用 1。脚本先检查退出码，命令结构不合法时参数解析器将帮助写入标准错误。

## 扩展

命令声明在 server/commands/catalog.py，CLI 和 MCP 经 server/commands/service.py 调用共享命令，读取用例在 server/commands/reading.py。可复用业务逻辑归具体领域，协议适配层不复制读取或写入。现有工具分配、外部允许范围和兼容名称仍由原入口控制。增加新操作要测试 CLI、公开工具、未授权与跨项目路径。

用 `python -m commands capabilities` 检查本机客户端，用 `python -m commands workspace capabilities --project 示例 --json` 查看此项目此刻允许通过 CLI 调用的服务命令。离线命令无需授权，不进入服务端发现结果。mcp_name 表示对应工具的原名，MCP 权限需从该入口单独查询。

## 改稿审阅

作者打开作品管理器的「改稿审阅」，分别为 CLI 或 MCP 开启当前项目的一小时提案权限。旧版授权只适用于 CLI。授权覆盖本账号有效 MCP 凭证，可随时关闭，不会改变原有读取与导演权限。这是接口开关，同一密钥持有人可使用任一已开启的接口。两端重试相同请求号与提案时返回首次回执，保留原始来源。不同内容使用新编号。参见 [MCP 操作示例](mcp-integration.zh-CN.md#外部改稿)。正文版本提交与改稿审批通过数据卷内的独立锁文件协调。所有写进程需共享同一数据根目录，底层文件系统需支持跨进程文件锁。直接使用外部编辑器写文件和目录改名不会取得这些锁。

```text
python -m commands change inspect --project 示例 --path 开端.arc --json
python -m commands change propose --project 示例 --request-id draft-01 --input edits.json --dry-run --json
python -m commands change propose --project 示例 --request-id draft-01 --input edits.json --json
python -m commands change status --project 示例 --request-id draft-01 --json
```

edits.json 形如以下内容。base 使用 inspect 返回的 revision。也可用 `--input -` 从标准输入读取。提案包含原文片段，勿提交到代码仓库。

```json
{"path":"开端.arc","base":"填入版本","edits":[{"search":"雾很大","replacement":"港灯只剩一个光点"}]}
```

每份提案针对一个文件，每项替换限于一行，范围不得重叠，ARC 控制行受保护。默认 search 必须唯一。重复台词可在对应 edit 中提供 offset，按 inspect 返回的 content 从 0 起计 Unicode 码点。指定位置必须精确匹配原文。比如正文为 `🌧好好`，最后一个“好”的 offset 是 2。预览与新提案的 locations 按 edits 原顺序给出基线行列，均从 1 开始。旧记录可能缺少此字段。

新回执的 impact 区分小说与剧本。剧本逐行列出受影响的场景与嵌套选项路径，并统计整份稿件中保留的选项、跳转、动作与演出。只采纳部分修改时，提交回执按实际选择重新计算。受影响的对白不代表所有可达路线。采纳后仍需复测路线与人物知情范围。

剧本只能修改解析后可定位的对白。构思、引言、场景元数据、分支结构及动作参数受保护。原稿含无法无损解析的扩展时，先在原稿中核对。小说正文改稿也保留构思块。

preview 不创建记录。pending 待作者选择确认，committed 表示写入成功。重复原请求返回原回执。超时后按编号查状态。冲突时重新读取、比较并换新编号。反向操作会另建待审提案，按已采纳项在新稿中的实际位置恢复。旧回执没有写入位置，遇到重复片段时需人工核对。正式提交后，账号的 .sparkarc/changes 下会保留提案与完整原稿基线（含构思），每项目最多 1000 条。仅作者会话可以打开三方比较。审批冲突时可重新比较并下载提案副本，无法自动覆盖新稿。已采纳提案按实际选择重建对照稿。旧提案缺少恢复点且版本已变化时，需按最新原文重新提交。

## 多份稿件一起审阅

每份正文提交一个提案。在已有的 path、base 和 edits 之外，可以给同批提案填相同的 `group`（1 至 80 字符），便于作者选中当前页的同组稿件。执行顺序由 `requires` 指定。例如先提交小说提案 `draft-01`，再为剧本提案加上 `"group": "雾港终场", "requires": ["draft-01"]`。最多填写 9 个不同的已有提案编号。预览不创建编号。

作者在审阅页勾选 2 至 10 份稿件。每份稿件可单独选择修改项。先行提案须全部采纳，且对应正文仍与回执版本一致。跨页时先采纳先行提案，再处理后续稿件。若先行提案已部分采纳，需重新检查基线并另提后续修改。

系统先检查整批内容、版本和依赖，再为待写稿件保存原文。随后逐稿写入。中途失败时已完成的稿件会保留，按每项回执核对后再试。作者可在审阅页查看单份或批量审批前的原文，或对已提交的稿件发起逆向提案。批量写入后另行复测路线和角色知识。外部命令不能代作者批准或调取备份。
