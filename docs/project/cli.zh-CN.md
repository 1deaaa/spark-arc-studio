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

## 沿用作者的审稿问题

在写作台的审稿区或「试演灵感」的审分支委托中勾选问题，选择「下载审稿笺」。可以把它交给另一位作者，或让外部 Agent 使用以下命令。审稿笺只记录勾选的问题，不保存额外文字、原稿、角色、授权和历史结果。

```text
sparkarc review card --input SparkArc.reading-card.json --language zh-CN --json
```

支持 zh-CN、en-US、ja-JP、ko-KR。返回 questions 和 evidence。问题由本地发行包提供，文件最多 2 KiB。未知编号、重复条目或额外字段均会被拒绝。独立运行无需模型或服务端，读取作品仍需单独授权。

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
python -m commands outline plan --project 示例 --format novel --offset 0 --limit 20 --json
```

用 `python -m commands work receipts --project 示例 --attention-only --json` 或 MCP 的 `control_check_writing_receipts` 核对本轮自动写作。省略筛选可列出全部保存位置。total 是有回执的位置数，attention 是待核对数，均不以计划数推断。按 next_offset 翻页，base 变化时重新读取。章、场索引从零起。verified 表示与保存版本一致；changed、missing、ambiguous、unchecked、unmapped 分别表示版本变化、位置缺稿、同位置多稿、未核实、不在当前大纲。沿用工作台最近 128 个位置和 8 MiB 核验预算。仅对确认身份的当前稿提供 unit_id 和 current_revision，不返回正文、生成过程或错误原文。空回执不能证明从未写作。

outline.plan 与 control_plan_outline_files 共享大纲页的底稿预览规则。format 必选，novel 按分组生成 Markdown 计划，arc 为剧本计划。命令只读，不返回正文或写入选项。chapter_index 从零开始，units 为逻辑单元数量。exists 表示正文根目录有同名稿件，revision 为该文件当前版本，不能据此认定作者已经写完。按 next_offset 翻页，跨页 base 变化需重新预览。目标是同一份存档大纲时才可合并结果。

Web 的 export-to-files 仍允许旧调用新建不存在的 ARC。替换已有文件需要先用 check_only 获取 base 和 files，再提交同格式、同 base、targets 文件名到预览版本的映射及明确的 overwrite。空版本仅允许新建。旧版只传 overwrite 的请求会被拒绝，需重新预览。批次中断时 files 仅列出已成功写入项，重新预览再补缺。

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
python -m commands work images --project 示例 --asset night --json
python -m commands work objects --project 示例 --unit-id 稿件标识 --ref-id 对象标识 --json
```

CLI 和 MCP 的 list_arc_objects 只读。items 给出当前名称、类型和行号。total 与 pending 始终统计整稿。blocked_line 非空时先检查该行。空结果不允许按同名猜测。跨页沿用 next_offset 并核对 revision。复制整份稿件后即使内部标识相同，稿件身份也不同。手动移动声明时一起移动标识，在同一稿件内复制片段时去掉副本的标识行，再从编辑器补齐。引用不改变 @next 的名称匹配规则。

在网页的绘图委托中展开「核对画面」。批量立绘可以按人物编号切换，为单人补充要求，再点「查看这张的要求」。核对按已保存的档案和项目画风计算，不会上传图片或发起生图。个人补充只保留在当前面板内。仅文字开关会影响整份委托。场景编辑器中的「附上场景片段」可逐项勾选场景名、引言、导演构思与台词，编辑选段不写回作品。小说选段的分镜板也支持为背景委托附上当前句和前两句，先按需勾选，改写不影响原稿。错位或待复核的镜头不提供参考。「从这一幕选参考图」按点选顺序加入当前背景、前镜插画或参与人物的立绘。分支汇合时只列确定的画面。项目画风优先使用同一张图时，核对结果中的 `roleChanges` 列出原定与实际用途。「回到选图」可跳回对应图片重新挑选。参考编号不含文件，请在「核对画面」确认实际采用的参考图，再按需下载绘图包。切换节点后重新选择。原生导演用 `preview_art_brief` 的 `input` 接收同一份画面请求，也可用 `preview_sprite_brief` 核对单人立绘。画面要求的 characters 给出编号、姓名与档案是否有内容，styleText 是进入提示词的文字画风，图片另行提供。完整提示词含作者资料，复制委托时不会自动附上这些项目原文。

外部 Agent 可先读 `skill read --topic art`，再用 `work art --project 示例 --input 画面.json --json` 或 MCP `control_prepare_art_brief` 准备画面。最小输入为 `{"assetType":"background","prompt":"清晨空荡的渡口，留出人物站位"}`。返回与原生生图共用的画面提示、尺寸、格式与参考顺序。素材 ID 不含图片。详见[绘图指南](../../server/skills/sparkarc/references/art.md)。宿主能力不足时引导配置引火生图 API，命令本身不计费、不生成、不写入作品。小说选段分镜可在「本机选图对照」选取候选，展开「在这句试放 · 不上传」检查角色、台词和分支。切图保留试读位置，候选由作者确认后通过已有上传入口采用。

剧本画面引用中的 `origins` 是同一稿件同一版本内可能影响此句的指定画面指令行，`shown_origins` 仅含至少在一条路线中露出的来源。两条路线分别指定相同图时，汇合处能同时列出两个行号。只换其中一处时，汇合处可能仅在部分路线改变。空数组表示没有相应指令，null 表示来源过多，不能当作零影响。默认立绘不是显式指令，不自动列为替换来源。

建议替换项目已有画面时，取 `change.inspect` 同版本原文，向 `change.propose` 提交完整的单行 `@show bg:原编号` → `@show bg:新编号`，每处 offset 指向该行开头（含缩进，Unicode 码点从零算）。一份稿件每份提案只换一对素材，原样保留所有空白。支持 bg、illustration、同角色 sprite，要求项目网页清单中可用的规范编号和实际显示的显式来源。先预演，检查 impact.image_swap.affected_count 和前 64 个 affected_lines。此处按至少一条路线可见计数，逐路线差异请另查来源。审批前会按两张图的内容和清单复核。原稿或素材变化后重新提议。

换图前可用 `work images` 或 MCP `list_image_references` 按素材清单键或唯一旧 ID 查已保存的 ARC。逐页传回 next_cursor，核对 skipped。结果含稿件版本、场景、原稿行号和至多 120 字的台词开头。kind 为 explicit 时定位指定画面的指令行，automatic 时定位网页默认立绘对应的对白行，inherited 为沿用背景或插图的对白行。立绘逐句解析，主动隐藏不会回退到默认图。choices 是当前分支路径，speaker 是说话人。visibility 按网页清单逐场推演。shown 为预计显示，covered 为插图遮挡，conditional 为随路线变化，off_path 表示当前场景前文已跳转，unavailable 为网页未绑定。跳场分支不参与本场汇合。未检查场景入口可达性、文件能否下载或已发布版本。工作台在「查看这张图用在哪里」内按需展开独立剧本。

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

写到某一幕想查读者已经读过的内容，可以给 work search 加 --scope novel --before 单元编号:保存版本:位置。三个值依次来自同一小说的 unit_id、revision 与原稿正文中从零起的 Unicode 码点偏移。只查分卷阅读顺序中较早的小说与这一章位置之前的片段。传 0 排除本章，分页持续带上同一 before。章已删除、位置越界或版本过期会报错。改动分卷顺序后应从头重查。该范围只作用于本次检索，不会收回调用方已有的其他权限。

小说编辑器的「查前文」、命令 work.search 与统一 MCP 的 control_search_manuscripts 共用可见正文检索。使用单行字面短语，不区分大小写。scope 可取 novel、arc 或 all。小说查正文，剧本查引言、对白与选项，包含互斥分支。搜索命中不等于角色在某条路线中已经获知该信息。

每个窗口检查最多 50 份清单文件，另由 limit 限制命中数。命令和 MCP 默认查一个窗口。稀疏线索可用 `--windows 3`（MCP 参数 windows 取 1 至 3）连续跨空窗，在首个有命中的窗口结束时返回。写作台默认用三个窗口，并累计展示到当前页为止未能读取的稿件。若 next_cursor 有值，将其原样传给 `--cursor`，保持查询与范围不变。空页也可能有后续。skipped 列出本页未能检查的稿件，例如编码损坏或超过 2 MiB。搜索不加载模型，不创建向量索引。修改作品后从头查询。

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

「路线试玩」的沙盒会根据剧本里能识别的物品和事件提供按钮。输入数量或补一件物品，按出现顺序添加事件，同一事件可以重复。空白表示游戏尚未提供数量，0 表示明确没有。复杂条件、文本标志、布尔值和单次标记仍可在「变量、事件与已完成标记」中编辑。

例如，想确认玩家能否空手打开塔门，在沙盒中把「黄铜钥匙」的初值设为 0，添加「读到这句话前，必须持有…」，填入「门开了」和「黄铜钥匙」。每次遇到包含该短语的对白时，都会检查说话前的库存。只有正整数算持有，缺项或布尔标记不作为持有证明。离场才发放的道具不能提前使用。

选择「自动探索 → 有界状态搜索」后，报告 survey.evidence 按检查项返回最早的违规处。witnesses 记录从零开始的检查项、试跑编号和步号、所在场景、相关短句和当时的整数数量。点击可从头走到该句。complete 只在本次固定初值下所有分支均展开且自然结束时为真。抽样、到达上限或中途等待时，只能说明已读部分；没有看到反例不能证明全部开局都安全。

在「路线试玩」展开沙盒的「路线检查」，添加检查后运行。按文件保存在本机的检查项会在改稿后保留，复测时使用当前录制和输入。点击首处偏差回到现场。检查整条录制，含停留中的台词。未实际走到结尾时，结局检查不会通过。

CLI 与 MCP 的 work.replay 接受同一组 checks，最多 32 项。示例为录制对象中新增的字段。

```json
{
  "checks": [
    {"kind":"contains","key":"潮声"},
    {"kind":"excludes","key":"凶手是"},
    {"kind":"requires_item","key":"门开了","value":"黄铜钥匙"},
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

- 纸面演练先传 `"explore":{"mode":"players"}`，从 `survey.junctions` 读取选择点地址与选项，再按作者确认的可见信息传 `"explore":{"mode":"players","signals":[{"address":[0,0],"option":1,"traits":["side","cost"]}]}`。示例指首场首句的第二项。标注最多 256 项，risk 表示风险，cost 表示代价，side 表示支线。未标中性。四次独立出发，谨慎先避险再避成本，探索先找支线再找风险，直奔主线先避支线再避险，节省资源先避成本再避险。同分取靠前的选项。保留默认预算可走全四种策略。每条 decisions 记录步号、junctions 下标、选择下标和是否同分，均从零起算。属于规则演练，不预测真实玩家。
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

改编稿「核对出处与镜头 → 请助手复核台词」可直接下载 SparkArc.adaptation.json 作为输入。只包含作者选中的逐句绑定、原句和新版候选、当前台词及锁定状态。对照单没有镜头或录音基线，因此不能据此推断它们已经通过复核。命令输出是核对结果，网页接收的是[助手给作者的回信](../../server/skills/sparkarc/references/interactive.md)。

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

作者也可展开「试玩书签 → 交给开发助手复测」，主动下载含稿复测包。它包含完整 ARC（含未读剧情）与书签，最多 256 KiB，仅交给可信接收者。在同一稿的「读入书签」可以打开，不能替换当前稿件。开发助手离线执行 `python -m commands game bookmark --input SparkArc.trial.json --json`，文件名换成作者提供的实际路径，不再传 --file。旧版 CLI 需升级，或请作者使用普通书签和同版 ARC。

若书签已经停在结算或条件门槛，开发助手可以执行 `python -m commands game reproduce --input SparkArc.trial.json --output replay.handoff.json --json`。先核对稿件与记录，再将实测选择、开局、收到的信号、动作声明、标记和计数投影为一条验收路线。重名选择无法按名称还原时拒绝转换。半途书签不能预演未读剧情。复测单含全部 ARC，只用于新目录的 game init，不进入 game sync。它记录当前行为，不能证明设计本身正确。使用内置动作清单，项目自定义动作不兼容时须单独核对。

在工作台手动触发事件后，不更换开局、不做新的分支选择，读到下一个停留处或结算。展开「试玩书签 → 交给开发助手复测 → 下载事件对照包」。文件含完整剧本及两个落点。工作台读入后从等待处开始，不自动触发事件。

开发助手可用 `python -m commands game reproduce --input SparkArc.pair.json --output paired.handoff.json --json`。如果作者分别交付两份含稿复测包，使用 `python -m commands game reproduce --input waiting.trial.json --after arrived.trial.json --output paired.handoff.json --json`。每个输入上限 256 KiB。两份记录必须同稿、同开局、同选择，且只多收到当前等待的一个信号。两条均需独立核对通过，确认第二条经过原等待点才输出。用 game init 在新目录试跑，game report 的 event_coverage 会列出双向覆盖数。不能用这些记录证明正式游戏已经接入信号。

交回分支改稿前可用 `python -m commands game proposal --handoff SparkArc.handoff.json --proposal SparkArc.proposal.json --json`。需要 Node.js 24，与灵感编译使用同一套终端运行环境。只读检查交接单自身版本、改稿版本、路线首选项范围、重复提交和字段格式。改稿限 32 KiB。结果只含版本、条数和检查范围，full_consequences 包括删除和完整填写后续，不能据此推断玩法真的改变。交接单不含完整编辑状态，是否有可替换的后续、文字是否变化、合并后能否试走仍由工作台核对。不会写入项目或代替作者确认。

要核对试演台上某句对白的已有走法，使用 `python -m commands game arrivals --handoff story.handoff.json --line 8 --json`。若作者点了「复制给开发助手的定位单」，务必原样附带其中的 `--baseline`。它核对剧本、路线和意图，定位单本身不含原稿和私信，作者需另行提供对应的交接单。行号从 1 开始，取自同版「凭对白找走法」中的对白行。结果只含剧本版本、检查的路线数、首次抵达位置 points 和无法重放的 invalid_routes。每条位置包含路线编号、场景、原稿行、从零开始的访问序号 step、此前已消耗的选择和事件数。只查询交接单里已有路线，不搜索其他组合，不运行宿主动作，不核验结局预期。没有命中也可能有其他走法。退出码 5 表示有路线无法重放，保留有效结果。剧本或路线有变动须重新定位。

作者在「试玩书签」下载的普通书签文件含初始物品、选项序号和事件名。经作者指定后才用 `python -m commands game bookmark --file story.arc --input SparkArc.bookmark.json --json` 离线核对，书签最多 256 KiB，也可从标准输入传入。原稿须与保存时完全相同，包括换行。此命令没有网络和模型调用，不开放服务端本地文件读取。

核对成功返回 verified。line 为最后看到的原稿行，occurrence 为第几次经过，pending_line 为停在门槛时尚未进入的原稿行。行号从 1 开始，没发生的项为 null。last_action_line 仅表示经过了动作声明。退出码 5 表示原稿不一致（source_changed）或路线无法复现（path_changed）。校验值用于检查一致性，不能证明文件来源。实际引擎动作仍要在宿主中复测。

从首页空白「试演灵感」进入游戏，可以试试未来来信的守门任务。展开一条分支的后续，点「让这次选择改变任务」，选择接取、完成、失败、重试或再接。其他任务条件默认收起。试算一起显示正常结局和被拦住的原因。试读仍沿成功结局阅读，交接单则同时给出必要的反例。Web 和 `idea build` 用同一编译器，任务状态和宿主存档约定见[游戏接入技能](../../server/skills/sparkarc-game/SKILL.md#把任务接到真实存档)。

在「游戏 → 选择之后」展开一条分支，填写要交出的道具后可选「玩家要先拿到」。作品文件用 `consequence.owned: true` 表示。旧稿省略时保持开场自带。相同道具共用库存，任一分支要求先取得就不会在开场发放。文字试演按成功情形呈现。「如果玩家空手来呢」调用剧情包试算，可从止步句返回修改。交接单附带 `blocked` 路线，设置了事件时还附带 `event` 路线。它们与成功路线共用选项，不能按选项名合并。没有携带该选项的旧版客户端请先升级再打开新版作品。

作者在「试演灵感 → 游戏」、选段改编或雾港试玩中写下想让玩家体验的变化，下载创作交接单交给开发 Agent。仅在作者明确勾选时附上灵感或小说。开发 Agent 运行 `python -m commands game init --handoff SparkArc.handoff.json --output trial-01 --json`，只提取剧本与路线，使用样例动作清单。设计说明需由开发者或 Agent 在游戏中落实，编译不会把自然语言变成实际奖励。交接单与 --source 互斥。

首页试演与选段改编开启分支后，在本机或 HTTPS 下载的交接单会附带版本摘要 baseline。开发 Agent 可按[改稿格式](../../server/skills/sparkarc-game/SKILL.md#把分支改稿交还作者)返回分支建议。作者点「查看回执或改稿」，核对变化并勾选，采纳只改当前草稿。版本摘要核对剧本、路线和设计意图，不证明发送者身份。新稿须重新交接验证。

首页试演与选段改编的设计说明随作者主动保存的项目草稿保留，未保存时仅在当前页。开发 Agent 用[游戏接入技能](../../server/skills/sparkarc-game/SKILL.md)完成引擎回放，再通过 game report 将单次成功运行的日志核对为回执。至少提供一个引擎，两个引擎须来自同版 story.json 和 routes.json。版本按生成文件内容核对，手动格式化也需重新生成并回放。没有签名认证，回执只用于协作核对，不能证明日志真实或实际游戏奖励生效。

作者通过 HTTPS 或本机页面在同一剧本中点「查看回执」，浏览器本地核对剧本、路线与设计说明，不上传文件。回执仅在本次查看时显示，不写入作品。可选附带的小说与灵感不参与回放。更改说明、对白或选项后重新交接。

多任务工程使用 `python -m commands game batch --input batch.json --json`。输入为 1 到 128 项目录数组，例如 `["demo/source","quest/source"]`，相对路径以进程工作目录为准，传 - 可从标准输入读取。逐项只读编译，按输入顺序返回版本、路线数和首个问题。目录无效为 invalid，检查未通过为 failed，均不阻断其他项且总退出码为 5。整份输入不合法返回 2。

批检前可用 --plan 只列范围，--only 1,3-5 按清单序号选择。--stop-on-error 遇到首个失败或无效目录就停。--previous 上次报告.json 仅读取本机可信基线，当前清单中上轮通过且正文、路线、动作文件摘要均未变化的项标为 unchanged。更换检查器版本后重新全检。旧版无摘要的报告不会跳过检查。

返回 items 保留输入顺序，index 从 1 开始。planned、excluded、stopped、unchanged 分别代表仅预览、未选择、中止后未运行和复用，均不算本轮通过。checked 统计实际尝试项，retry 列待修及中止后未执行的序号，清单调序后应重新选择。发布前省略范围和基线，要求 full 为真、failed 为零，并核对退出码。报告可能含本机目录名，请勿公开私稿报告。


### 批量交付独立剧情

作者在首页「试演灵感 → 打开作品」可多选交接单或 ARC。每份最多 2 MiB，单次最多 128 份、合计 16 MiB。用作品集菜单切换，当前页面保留各自的修改、进度和审阅意见。只在点击「开始试演」后发送该稿的试演输入。替换整批、刷新或离开前，逐份下载改稿与反馈。导入失败保留原作品集。

开发 Agent 在解压后的 sparkarc-cli 根目录运行下列命令。从源码的 server 目录调用时，用 python -m commands 替换前缀，并给清单文件及其内部各条相对路径加上 ../。

```shell
python -I . game bundle --input presenter/Portable/examples/bundle.json --output release-01 --json
```

[示例清单](../../presenter/Portable/examples/bundle.json) 使用可分享的自带引文。只接受可信工作副本里的清单，所有输入路径相对当前工作目录。数组每项须有 source、title、id。id 使用 1 至 48 个小写字母、数字、短横线或下划线，首字符为字母或数字，全批唯一。intent、review、context、novel、include_quotes 对应单项交接单参数，review 指向手记计划文件，未授权不得附原文。

每项用同一份编译快照生成 play/unit-ID.handoff.json 与 games/unit-ID 下的 Unity 和 Godot 样例。bundle.json 只记录单元标识、标题、相对路径、版本、路线数和交接单摘要。源码、动作清单、验收答案和技能留在开发侧。输出目录必须是新路径。单元检查或暂存失败时总退出码 5，output 为空，其他项仍有诊断。输入清单格式错误、目标已存在或目录无法发布时退出码 2。成功仅表示编译和离线路线检查通过。每个单元分别生成自己的引擎日志与回执。各单元独立运行，跨场跳转与连续剧情应保留在同一单元。

从 server 运行 `python -m commands game init --output ../.tmp/story-demo --json` 可离线生成两个样例和[开发 Agent 技能](../../server/skills/sparkarc-game/SKILL.md)。用 `--source 目录` 提供自己的 story.arc、actions.json、routes.json。命令先编译再核对动作和预期路线。退出码 5 时读取 data.check.issues，不产生交付目录。输出只允许新目录。原稿、路线答案和技能仅供开发使用。检查通过仍需在游戏中绑定实际动作。

用 `--source ../presenter/Portable/examples/clocktown` 试跑多玩法样例。v2 路线可设置 initial 指定开局库存，用 stop 与 stop_scene 验证应该停住的分支。详见[停钟之夜](../../presenter/Portable/README.md#停钟之夜)。独立包从解压目录下的 presenter/Portable/examples 选取示例。

在 server 目录运行 `python -m commands game build --file ../client/src/examples/fog-harbor/story.arc --output ../.tmp/game-demo/story.json --json`。命令只在本地新建文件，拒绝覆盖。输出摘要列出格式版本、运行修订、原稿摘要、句数、动作和未导出的网页演出数。给 `game check` 加 `--source 原稿.arc` 可离线重编译核对来源。source_check 为 verified 时，按问题的 source_line 回到对应原稿。若出现 source_mismatch，请先找回打包原稿或重新构建。使用范围与两个引擎的复测步骤见[跨引擎示例](../../presenter/Portable/README.md)。

## 自动化

### 交付前对照译文模板

```shell
python -m commands recording translations --template SparkArc.translations.json --input returned.json --json
```

只在本地读两个文件，各限 4 MiB。返回件可从标准输入读取。错版或改编不符时 wrong_version 为真，不比较行。invalid_rows 标出返回件中重复、越界、改变原句等无效行。以上情况退出码 5。文件或字段结构不符退出码 2。允许换序、分批和沿用旧译。missing_rows 指模板中未交的行，unchanged_rows 指返回件里沿用原译的行，均从 1 开始按数组计数。退出码 0 仅表示与手头模板相符，不证明译文质量或在线版本仍有效。

### 查录制单里的演员和读音

在 server 目录运行以下命令。输入是作者主动提供的单份 `sparkarc.recording.v1` 文件或多份录制单组成的 JSON 数组，合计不超过 4 MiB。可用 `-` 从标准输入读取。无需服务、Node.js 或模型。

```shell
python -m commands recording guide --input part.recording.json --language zh-CN --speaker 青 --term 重楼 --json
```

语言必填，匹配忽略大小写。可选的 speaker 精确匹配说话人，term 匹配原句里的字面内容。结果 references 按角色和字段分组，包含示例原句、台词编号、参考值及次数。每次最多 24 项，还有内容时按 next_offset 传入 --offset。review 为真的行跳过，重复台词编号报错。外部结果仅是文件内的参考，离线命令无法知道原稿是否在导出后又改过。示例原句和演员信息也属于作者资料，仅在获准的工作区查看。

### 把前一幕的选择带进下一幕

在首页打开「试演灵感」，进入「游戏」后选「多幕连演」。可打开《第七根伞骨》续篇，或直接导入[双幕样稿](../../client/src/examples/linked-scenes/zh-CN.sequence.json)。展开路线，点「回到这一刻」查看拦在门外的原因，往前翻可重新选择。如果只改之前的一次选择就能通过同一条件，可以直接对照另一条路线。也可以从第一幕开始玩，自己决定要不要拿出收据。在门口听见门铃之前，旧地址不会被扣掉，钥匙也不会发放。

- 加入当前一幕后，可写下一幕，或用「打开作品」导入另一份单幕稿再加入。取出副本改稿有独立编辑位。切回连演，核对幕次后点「用当前稿替换」。移动、移除和替换会重新连接相邻幕次。选项改名导致旧入口消失时，默认所有选择都继续，请重新核对。
- 选择「通往下一幕」时可只指定一个选项，另一条在本幕结束。每幕只能接到相邻的下一幕。相同物品第一次按单幕设定供应，后面从现有背包扣，任务也沿用前一幕的状态。「整组开局」可以调整可由游戏提供的初始数量、任务进度。每条路线都从同一开局重放。
- 下载可编辑连演稿后才能跨会话恢复。文件含各幕灵感和小说。给开发者时使用下面的游戏交接单，包含编译后的台词、选择、后果、验证路线和整组设计说明。台词若沿用小说原文，这些文字仍会进入交接单。回执必须对应同版剧本、路线和交接说明。
- `sparkarc.sequence.v1` 支持 2–5 幕，源文件不超过 256 KiB。每项 acts 包含完整的单幕 idea 与 after，后者为去除首尾空格的选项名或 null，末幕必须为 null。initial 是不重复的 key、value 列表，需覆盖外部背包和任务状态，数量为非负整数。intent 是整组说明。合并后最多 32 个不同物品和任务，总 ARC 上限 65536 字符。试演允许查看走不通的编排，交付前须可达每一幕且至少有一条结局。循环、跨幕跳转和任意分支图继续用 ARC。

开发 Agent 可从 server 运行以下命令，交接单沿用后文的 game init 与 game report 流程。

```shell
python -m commands idea build --input ../client/src/examples/linked-scenes/zh-CN.sequence.json --output duet.handoff.json --json
```

### 从外部创作回到试演

作者在首页「试演灵感 → 打开作品」选择 [SparkArc.idea.json](../../presenter/Portable/examples/ferry/SparkArc.idea.json)，切换手头稿和导入稿，直接试玩、改写和保存。两份稿件分别跟踪版本。新来稿默认创建独立草稿，不自动写入项目。单幕的手头稿与导入稿各有一个临时位置，再次导入前先保存或下载上次的作品。下载作品含灵感、原文、手改台词、两条分支和设计说明，包含暂时关闭的分支。只交付运行内容时请使用「游戏」中的创作交接单。

开发 Agent 使用随包示例或 `schema idea.build` 准备单场作品。为确保选项、道具、事件与回执版本一致，这条命令直接运行工作台的 TypeScript 编译器，需要 Node.js 24，无需 npm 安装。其他游戏命令仍可独立使用。以下命令从 server 运行，输出文件与目录须为新路径。

```shell
python -m commands idea build --input ../presenter/Portable/examples/ferry/SparkArc.idea.json --output SparkArc.handoff.json --json
python -m commands game init --handoff SparkArc.handoff.json --output ferry-demo --json
```

输入限 256 KiB。scene 随稿保存，不依赖浏览器语言。dialogue 为 null 时跟随小说原文，非空字符串表示独立台词。fork 控制是否启用两条分支。命令检查 ARC 往返、编译结果、动作和验收路线。交接单不附加小说或灵感文件，台词取自原文时仍包含对应内容。作者可在「游戏」中直接核对为这份交接单生成的回执。多场任意分支剧本请继续使用 game init --source，不要转成单场试演文件。

### 多场剧本交给作者试玩

作者从首页「试演灵感 → 打开作品」选择 .arc 自由探索，或选择 .handoff.json 同时获得预设路线和回执核对。点击「开始试演」才向当前引火服务发送剧本和试演输入。可以从走过的分岔改选，补入起始数量或模拟事件，逐句改写台词。试演不会执行游戏动作或写入项目。关闭前下载改稿，交接单保留原验收预期。改到结局时请让开发 Agent 与作者核对预期，再复测。

点选项旁的笔修改文案。提交时一并发送预设路线的选择、事件与起始数值，按原稿重放定位。只有实际经过这处分岔的对应选择会随之改名，其他场景的同名选项保持原样。这里不改跳转、奖励和结局预期。下载交接单才能带走同步后的路线，单独下载 ARC 只保留剧本。

开发 Agent 从 server 运行以下命令。第一步检查整个剧情单元，第二步从同一交接单构建两端工程。最后一步使用这次构建的真实验收日志。

```shell
python -m commands game handoff --source ../presenter/Portable/examples/clocktown --intent "钟声响起之前，谁能交出信？" --output town.handoff.json --json
python -m commands game init --handoff town.handoff.json --manifest ../presenter/Portable/examples/clocktown/actions.json --output town-demo --json
python -m commands game report --handoff town.handoff.json --manifest ../presenter/Portable/examples/clocktown/actions.json --unity-log unity.log --godot-log godot.log --output town.replay.json --json
```

单次 ARC 最多 65536 字符，交接单须小于 2 MiB。交付前检查原稿注释、路线与设计说明是否适合分享。动作清单留在开发侧，自定义动作必须明确提供可信的本地清单。已有交付用 game sync 复用工程中的清单。不要直接沿用原目录的旧日志，打包时路线 JSON 的字节表示可能改变。双端回执只证明该版剧情在验收脚本中通过，实际游戏的战斗、存档和表现仍须另验。

### 让作者看清重开后能否接续

开发 Agent 按 [sparkarc-game 的集成与复测](../../server/skills/sparkarc-game/SKILL.md#集成与复测) 分别在两个引擎进程写入、恢复同一份试演进度。Unity 用 SaveRoutes、RestoreRoutes，Godot 用 `verify.gd -- save`、`verify.gd -- restore`。每个引擎的试演文件都留在自己的全新隔离工程。回执可示例使用以下命令。

```shell
python -m commands game report --handoff town.handoff.json --manifest ../presenter/Portable/examples/clocktown/actions.json --unity-save-log unity-save.log --unity-log unity-read.log --godot-save-log godot-save.log --godot-log godot-read.log --output town-restart.replay.json --json
```

可选的宿主实测与路线回放分开。给同引擎的回放命令加 `--unity-host-log unity-host.log` 或 `--godot-host-log godot-host.log`。钟城的 GuildHost.Run 与无阶段参数的 guild_host.gd 跑完后各输出一行，示例格式如下。

```text
SparkArc.Host.v1 Godot <story.json的SHA256> action:9:1 rejected:7:0 state:7:2
```

一次运行只取一行，按顺序记录 1 至 32 项。中间数字是剧情包从零起的台词位置。action 记录进入台词后已提交的动作数，state 记录离开台词时实际改变的不同状态键数。rejected 只在证实拒写且没有推进后记录，末位固定为零。钟城故意拒写一次，随后重试。CLI 核对引擎、剧情摘要、位置与计数范围，host 按引擎返回原稿行号（从 1 起）、类别和计数。每条记录的可选 samples 来自同版交接单模拟，最多列三条通过检查且能显示该句的路线。route 和 step 从 0 起，choices 与 events 是首次到达前已选次数、已接收信号数。空数组说明没有样例走到，缺字段说明旧回执没有此信息。作者可在「游戏里发生了什么」展开「哪些走法能到这里？」定位试走，工作台会再次核对位置。不能从样例推断玩家选择。开发端负责保证真实性，记录不代表其他路线或正式玩家档案已验证。未提供时省略 host，旧回执仍可用。

`recovery` 按引擎标记验证方式。缺项只表示路线通过，memory 指进程内恢复，restart 要求两次运行的剧情包、路线、试演档摘要及写入进程一致，读取进程不同。每条路线保存结束前一步的剧情状态，仅有一步时保存该步。读取时同步到保存位置，再从磁盘恢复的会话继续核对后续动作和最终结果。结果只反映所给日志，不能鉴别伪造日志。CLI 不导出档案、路径和进程号。开发者说明由提供者负责脱敏。

源码目录中的路线文件保留原排版，生成给引擎的两份 routes.json 统一使用交接单的缩进。旧工程若仅因排版出现差异，先查看 game sync 预览，在新工程回放，不手改日志。

### 让作者看到选择的后果

沿路线逐句推进，离场后显示刚才发生的数量变化、移除的变量和完成标记。回退时只显示当时已发生的变化。数量不足时试演会区分开局和当前库存，尝试按途中消耗反推出一个开局值，在原路线重演验证后才预填。调整只对本次试演生效。若前一场强制覆盖了数量，改变开局值可能无效。遇到多个条件时仍可能需要继续补足下一项。

开发 Agent 可在 [actions.json](../../presenter/Portable/examples/clocktown/actions.json) 填写可选 review_labels，分 counters、events、actions、marks 四组，每组最多 1024 项，键和值各 1 至 128 字符。game handoff 只带出本章规则和动作引用的名称，Web 下载交接单时保留它们。旧版交接单和单独的 ARC 直接显示标识。名称只作展示，不进入引擎包、试演请求或路线回执的版本摘要。复交仍使用本地动作清单，外部交接单不能改写绑定。

### 从原作到可试玩的改编手记

作者在首页「试演灵感 → 打开作品」打开带手记的交接单，开始试演后可在手记中跳到指定路线和台词。选择「保留」「请修改」或写一段评论。翻页会保留本次意见。退出前下载意见，想带走试改的剧本还要单独下载新交接单。意见始终对应收到的原稿。浏览器需在本机或 HTTPS 环境下核对版本。

开发 Agent 先从授权项目取 story context 的 JSON 快照，或使用作者提供的快照。以下从 server 运行，使用仓库内可分享的[渡轮示例](../../presenter/Portable/examples/ferry/review.json)。独立包从解压目录运行时将前缀换为 `python -I .`，路径从 presenter 开始。

```shell
python -m commands game handoff --source ../presenter/Portable/examples/ferry --context ../presenter/Portable/examples/ferry/context.json --novel ../presenter/Portable/examples/ferry/novel.md --input ../presenter/Portable/examples/ferry/review.json --intent "最后一张船票，该留给谁？" --include-quotes --output ferry.handoff.json --json
python -m commands game feedback --source ../presenter/Portable/examples/ferry --context ../presenter/Portable/examples/ferry/context.json --novel ../presenter/Portable/examples/ferry/novel.md --input ../presenter/Portable/examples/ferry/review.json --intent "最后一张船票，该留给谁？" --include-quotes --feedback SparkArc.feedback.json --json
```

每份手记最多 64 项，每项最多 8 条引用，每条最多 320 个码点。小说按解析后的可见正文定位，角色按 ID 取 content，关系按 relations 用换行拼接。文档按名称取 documents 中的对应文本。统一 LF，offset 从零起，行列从一起。未提供 offset 时重复引文会被拒绝。场景默认取路线中首次进入的位置，可用 line 指定 ARC 台词行。未进入的等待场景不能作为已发生的戏。

默认只带出处种类、位置、角色 ID 和所引用资料的摘要。--include-quotes 仅附选中的短句。作者说明、问题和 ARC 内容始终随交接单分享，请事先核对。手记不传给试演接口，不随游戏资源或二次下载的交接单分发。反馈只含原稿与手记版本、答复位置及答复内容。game feedback 只读核对本次提供的资料，不主动连接服务端。所引用正文改变、路线或说明版本不符时拒绝，未回答项单列。摘要用于识别版本，不证明作者身份或引文解释正确。

### 绑定游戏存档

游戏已有任务和背包时，让项目 Agent 按 [SparkSession 接入指南](../../server/skills/sparkarc-game/SKILL.md#接到已有游戏的存档)处理。独立包随附钟城的两个公会示例。引擎样例使用内存槽，真实场景还要核对游戏自己的持久化、冲突与奖励处理。已有工程需要单独合入适配器更新，game sync 不会替换游戏脚本。

### 更新已有交付

网页打开交接单后，可在「本次改稿」逐条对照、恢复对白、选项和设计说明。重新下载的交接单中，baseline 标识导出的当前内容，origin 分别记录打开时的剧本、路线和说明摘要。浏览器缺少摘要能力时会提示。开发 Agent 从既有稿件改编时，用 `game handoff --parent 起稿时的交接单.json` 或在 game bundle 各项提供 parent。只引用实际起稿所用文件，避免拿工程最新版补填。摘要用于识别变化，不提供来源认证。

### 哪些场景需要重新试玩

```sh
python -m commands game check --package demo/Godot/story.json --manifest demo/source/actions.json --routes demo/source/routes.json --bindings --json
python -m commands game check --package demo/Godot/story.json --manifest 新清单.json --previous-manifest demo/source/actions.json --routes demo/source/routes.json --json
```

第一条列出本稿调用、原稿行号、场景规则和覆盖路线。第二条保持剧情不变，比较两份动作清单的参数、可选性、默认值及方法。重名返回 duplicate_action 并令检查失败。未提供路线时不推测覆盖范围。涉及条件的路线可能停在入口，不能当作奖励已发放的证据。

有等待入口时，`game report` 的 `event_coverage` 给出入口总数 total 和同时测过等候与放行的数量 paired。examples 最多列五处能定位的缺口，line 从 1 开始，missing 为 waiting、received 或 both。工作台核对版本后才从本地剧本取台词。旧回执无该项时不推断覆盖率。

`data.bindings.event_inputs` 列出当前包所有等待游戏信号的场景入口。每项包含 event、scene、从零开始的 entry、通过后第一句的原稿行号 source_line（没有可核对的映射时为空）。waiting_routes 列出停在该入口等信号的路线，received_routes 列出实际消耗这个信号的路线。两列只收录整条验收通过的模拟路线。空列表说明还没有对应证据。同名事件按入口分开。即使只比较动作清单，这里仍是当前包的完整事件清单。使用前检查整份报告的 issues 和原稿版本。真实游戏回调还需另验。

复交用 game sync。变更预览里的 check.bindings.basis 为 delivery 时，对照上次交付和新稿。未能核对旧文件时只展示 inventory。retest 供挑选接入复测路线，retired_routes 只列受影响的旧路线。仍应查看完整的 routes_changed、routes_added 和 issues。详情包含本地方法名及规则，不要直接公开。

在网页的风格页展开 Unity 运行时映射，选择 Unity 导出的清单，展开动作可查看前后方法和剧本位置。新动作默认勾选，旧动作需要主动选择。每次查看至多核对项目顺序中的前 512 份稿件和其中 8 MiB 剧本，未核对数量单列。旧稿若未保留参数声明，首次补充也会列出。重名项须先在游戏或项目侧消除歧义。清单缺少的项不会自动删除。

game sync 的 comparison.different 列出来稿与工程不同的部分。local_edits 和 incoming_edits 分别列出两边相对原稿的变化。same 表示内容相同，matched 表示可以接续。无来源且内容不同会报 handoff.unbased，覆盖会丢掉工程已有改动时报 handoff.diverged。两种情况都不产生计划。保留工程可直接停止。合并时以当前工程对应的交接单为起点重新改稿。只有作者明确选择整份来稿时，才在下方两条命令中都加 `--resolve incoming`，重新预览再应用。工程内未登记的手改、无效摘要、过期计划和验收失败仍会阻止写入。旧交接单仍可用于新建工程和试玩。

开发 Agent 在同一工程复交时，先保存上一版交接单，确认作者给出的新版属于该作品，关闭正在写入资源的进程。game init 创建的 .sparkarc-delivery.json 记录上次交付的文件摘要、动作、路线与设计意图摘要，和开发目录一起保管，不随游戏发行。

```shell
python -m commands game sync --directory demo --handoff 新版.json --json
python -m commands game sync --directory demo --handoff 新版.json --apply --plan <预览的完整摘要> --json
```

默认读取 demo/source。另给 --source 可从其他目录导入三份新版输入。--handoff 则沿用交付目录内的动作清单，两者互斥。预览检查全部路线，列出 changed 文件、动作与验收路线的增删、预期变化、设计意图变化和前后版本。验收预期没变也可能需要重测台词、动效和旧存档。计划摘要绑定本次目录、文件版本和新交付内容，不能替代作者授权。

只更新 source 下的 story.arc、actions.json、routes.json，Godot 与 Unity/Assets 下的 story.json、routes.json，最后提交基线。脚本、场景、.meta 和其他文件不参与更新。旧项目未登记基线时，先不带 --source 或 --handoff 执行预览，只有当前源稿重编后逐字匹配两端资源，才可按预览登记。无法匹配时另建对照目录，保留手工修改。

| 状态 | 处理 |
|---|---|
| preview、current、applied | 分别为待应用、已一致和已写入。均不代表已执行引擎验证 |
| invalid、conflict、stale | 路线失败、现有文件与两版都不同或缺失、计划过期。未写入，核对 check.issues 和 conflicts 后重新预览 |
| rolled_back、incomplete | 提交中断，已撤销本次成功写入或存在无法安全撤销的文件。保留现场并检查并行改动 |

后两行返回 5。文件逐个原子替换，进程崩溃没有跨目录事务保证。中断后先对照备份，再以相同输入重新预览。不可通过删除基线来消除冲突。

若两个开发助手各自带回一份单端报告，先在工作台打开一份，再选择「再打开一份」加入另一引擎的文件。要求同一份剧本、路线及意图，核对基线和路线数。上方并读存档与宿主记录，下方切换来源查看各自备注、事件覆盖和相对上版的变化。只在本地对照，不合并文件，也不把两次试验解释成同一次运行。

工作台对照两端宿主记录时，如果短表每一条都能按行号、类型和数量在长表中唯一按序对应，优先显示未配对项。展开原始对照仍能按上报位置逐条核查。重复访问导致多种匹配时不指定是哪一次。委托中的 alignment.engine 是记录较多的一端，unmatched 中 position 从 1 开始，仅标示报告差异，不能推断漏执行。

重跑两端后，在 game report 原命令附加 `--previous 上版.json`。回执的 changes 按路线 ID 比较预期，updated 和 added 使用新版从零开始的位置，removed 只给数量。script 和 intent 标明正文文件或意图是否改变。工作台从当前稿件展示玩家的选择和预期结果，旧版原文不进入回执。对照仅反映交接单差异，不能证明上一版也曾运行。

如果玩家途中见到的内容有变，changes.first 会为同 ID 的路线记录首个差异。route、step 都是新版从零开始的位置，line 是从一起算的新版 ARC 台词行，0 表示最后一步之后的等待或结算。kind 区分对白与场景、选择、动作、数量与标记、到达事件和停留状态。改行号、调整无关分支、只修改验收断言都不会标成玩家经历有变。无变化时省略 first，旧版回执仍可打开。作者在「多场试演」打开新版、开始试演并载入回执后，点「试演首处变化」即可过去核对。定位来自本地推演，只覆盖交接单中给定的路线和起始条件。

### 批量核对项目资料

先用 workspace capabilities 核对目标实例的能力。终端可单读 worldview read、synopsis read、beats read、character read --character-name 阿澄。关联多项资料时，用 `python -m commands story context --project 示例 --input 资料.json --json`，或通过统一 MCP 的 control_read_story_context 传入 project_name 和 input。

同名时只返回候选编号。用 `character read --character-name 阿澄 --character-id 2` 或 `control_read_character` 的 `character_name` 和 `character_id` 核对档案。编号只在当前项目内有效，换项目须重查。不要按顺序猜角色。旧版没有编号参数时，用 `story context` 的 `characters` 按编号查询。

```json
{"documents":["worldview","synopsis","beats","outline"],"cast":true,"assets":true,"limit":50}
```

在工作台也可以问导演「哪些人物还缺立绘？」。原生导演的 `list_missing_sprites` 每次最多取 20 人，复用 story context。换助手接手时重新核对当前名单，同名时按角色编号区分。查询不会出图、计费调用绘图模型或变更绑定。

只查待补立绘可传 `{"missing_sprites":true,"limit":50}`，按 next_missing_sprites 单独翻页。与网页演出设置使用同一缺图判断，识别角色编号和旧姓名绑定。仅返回编号和姓名，不读取图片或确认质量。未请求时 missing_sprites 为 null。补图后名单会缩短，从第一页重查。与 route 互斥。

只按需选取资料。outline 为逻辑章节概览。角色表与 Web 素材表分别按 next_cast、next_assets 继续，以对应值作为 offset，limit 最大 200。素材条目只提供绑定标识、类型、标题、关联角色和表情，不带文件路径与生图参数。随后用 `{"characters":["1","2"],"question":"阿澄见过船票吗？"}` 查询最多 20 份角色卡、确认关系和项目记忆。未找到的角色在 missing_characters 单列。记忆为衍生信息，须复核原稿。

限定路线写作时，只传 route 对象，包含稿件相对路径 path 和作者的录制对象 recording。沿用 work.replay 的版本与知情检查，默认 common。过期、暂停或与项目资料混传都会失败。查询不会调用模型或提交改稿。详见[单 Agent 协作示例](../../server/skills/sparkarc/references/workflow.md)。

### 使用同一份官方创作指南

在 server 目录运行 `python -m commands skill read`，按任务传入 `--topic workflow`、`novel`、`interactive`、`art`、`unity` 或 `access`。该命令离线可用，支持 --json。统一 MCP 使用 control_read_creation_guide。Studio 的技能管理页可将指南导入个人空间，经过现有质量适配器处理。同名包不会被替换，已导入的副本不会自动跟随发行包更新。

六个专家主题 director、muse、lorebook、showrunner、scriptwriter、critic 与原生 Agent 共用默认质量偏好。原 agents/prompts/quality_profiles 下的 preference 已迁至 server/skills/sparkarc/references 同名 Markdown。维护时直接修改对应正文，保持原生三模态和工具协议在原 YAML 中。个人覆盖继续使用原设置，不对外提供。部署服务端须包含 server/skills/sparkarc。

开发 Agent 可在服务端源码的 server 目录执行以下离线命令。目标为已有的本地作品或游戏工程。按使用的宿主选择 [Codex](https://developers.openai.com/codex/skills/) 的 codex 或 [Claude Code](https://code.claude.com/docs/en/skills) 的 claude。

```shell
python -m commands skill install --host codex --directory ../game --json
python -m commands skill install --host codex --directory ../game --apply --json
```

默认只列出预期变更。确认目标后加 --apply，在 .agents/skills、.codebuddy/skills 或 .claude/skills 添加 sparkarc、sparkarc-game 及公开参考文件。same 表示与现有文件一致，new 表示缺失，created 表示本次已添加。发现 conflict 时整批不写入，先比较同名内容并保留作者定制。中途写入错误标记 failed，核对已创建的文件，修复后重试。两类异常均返回 5。ready 只表示项目目录内的文件齐全且一致。宿主发现技能、访问远端作品和提交改稿各有独立条件。不会安装全局技能、写凭证或改变宿主审批设置。

命令通过服务端的 /api/commands/v1/ 加命令标识发起 POST 请求。认证复用 MCP 身份，只允许显式列出的命令。请求体由 project 和 args 组成，主体身份不从参数读取。携带 --json 的服务调用输出 schema_version、command、status 和 data 或 error。帮助和能力描述来自客户端内置契约，不能代表远端一定可用。

退出码 0 表示命令完成，2 表示参数错误，3 表示认证或授权失败，4 表示资源缺失或不可见，5 表示检查未通过或版本冲突，6 表示传输或协议异常，其他失败使用 1。脚本先检查退出码，命令结构不合法时参数解析器将帮助写入标准错误。

## 扩展

命令声明在 server/commands/catalog.py，CLI 和 MCP 经 server/commands/service.py 调用共享命令，读取用例在 server/commands/reading.py。可复用业务逻辑归具体领域，协议适配层不复制读取或写入。现有工具分配、外部允许范围和兼容名称仍由原入口控制。增加新操作要测试 CLI、公开工具、未授权与跨项目路径。

用 `python -m commands capabilities` 检查本机客户端，用 `python -m commands workspace capabilities --project 示例 --json` 查看此项目此刻允许通过 CLI 调用的服务命令。离线命令无需授权，不进入服务端发现结果。mcp_name 表示对应工具的原名，MCP 权限需从该入口单独查询。

## 改稿审阅

作者打开作品管理器的「改稿审阅」，分别为 CLI 或 MCP 开启本项目的提案权限，工作台可选 10、30 或 60 分钟，默认一小时。面板显示各入口的到期时间，也可一次关闭本项目的两个提案入口，保留待审内容。旧版授权只适用于 CLI。授权覆盖本账号有效 MCP 凭证，可随时关闭，不会改变原有读取与导演权限。这是接口开关，同一密钥持有人可使用任一已开启的接口。两端重试相同请求号与提案时返回首次回执，保留原始来源。不同内容使用新编号。参见 [MCP 操作示例](mcp-integration.zh-CN.md#外部改稿)。正文版本提交与改稿审批通过数据卷内的独立锁文件协调。所有写进程需共享同一数据根目录，底层文件系统需支持跨进程文件锁。直接使用外部编辑器写文件和目录改名不会取得这些锁。

```text
python -m commands change inspect --project 示例 --path 开端.arc --json
python -m commands change propose --project 示例 --request-id draft-01 --input edits.json --dry-run --json
python -m commands change propose --project 示例 --request-id draft-01 --input edits.json --json
python -m commands change status --project 示例 --request-id draft-01 --review-scope 读取时返回的标识 --json
```

作者也可以从人物图谱打开已有角色，修改设定后点「送审并查正文」。同一次最多修改 32 个原有行，改名、整行增删或大段重写请直接保存。送审不改原稿，不需要为外部 Agent 开通任何权限。

大纲使用 `change inspect --project 示例 --path setting:outline --json` 读取基线，用同一个 path 和返回的 revision 作为 base 提案。每份提案只改一个场景下已有的普通描述行。章概述、标题、结构标记、元数据、引用与关键对白不可在此改动。相同原句按全文 Unicode 码点偏移定位，预览返回的 `impact.outline_scene` 含当前版本中的分组和场景序号。审批和反向提案都要核对版本，不重写关联稿件。原大纲已过期时，局部提案不会清除过期提醒。

世界观在当前项目的改稿授权下使用固定标识 `setting:worldview`。先用 `change inspect --project 示例 --path setting:worldview --json` 取得内容和版本，再用同一标识、返回的版本和行内替换提交提案。重复文字须给出精确偏移。一次最多 32 处，只支持现有世界观，不能创建文件。作者在网页审批中选择采纳，恢复原文也须审批反向提案。原稿已变时重新核对。

人物设定使用 `character:数字编号` 作为 path，例如 `change inspect --project 示例 --path character:7 --json`。先用 story context 的 cast 核对编号。只支持已存入角色库的普通人物，不改姓名、头像、关系或其他字段。采纳前核对整库版本，所以同一批只提交一份角色提案。角色库有任何变动时重新 inspect 和送审。标识仅用于改稿，不能当作文件路径。

改稿审阅中可点「核对语义索引」，展开「哪些资料还没跟上？」查看新增、变动和移出索引范围的资料，还可单独核对故事图谱。每类最多显示五个稿件名称，角色和附件等内部条目只计数量。移出可能来自改名或范围变化。若摘要显示「取材达到上限」，可展开查看只读开头（partial_files）和未读取（skipped_files）的项目资料。计数发生在项目取材阶段，早于图谱格式筛选，不含独立读取的附件。刷新相同范围无法补齐后文。要逐章查原句，请使用 work search，顺着 next_cursor 查到末页，并核实每页 skipped。这里只检查，不启动重建。语义索引过期时，原生检索仅按所选范围查原文，不能把字面未命中当成没有相关设定。

作者可在审阅箱展开「核对相关章节」，选择原设定、新设定、姓名或自行输入短语。相同检索可用 `python -m commands work search --project 示例 --scope all --query 十七岁 --json`。结果来自已保存的小说和剧本可见正文，按文件分组，需继续翻页并检查跳过的稿件。写作台可打开当前编辑格式下身份和版本均通过核验的稿件。

人物、世界观或大纲场景描述提案完整采纳后，在审阅箱展开「核对相关章节」。若同一句里能单独提取长度合适的变动短语，默认先查旧词句，也可查「原设定」，可选「试改本章」或「按分支试改台词」。仅勾选的命中会进入新的待审提案，原稿不会随设定变化自动更新。确认前会重新检查来源版本。场景引言、选项和游戏指令不参与试改。对白按说话人、场景、分支和句内位置复核。若角色库又有变化，先重新核对设定。

剧本检索新增可选 arc 定位信息。kind 为 intro、option 或 dialogue，scene_index 与 ordinal 从零开始，后者只用于对白，按场景内分支的原稿顺序计数。choices 记录所在的选项路径，命中选项本身时包含该选项。speaker 为对白的说话人标记。start 和 length 以可见正文的 Unicode 码点计量，不能用作原文件偏移。剧本摘录限制在命中段内，避免把互斥分支拼成连续对白。

edits.json 形如以下内容。base 使用 inspect 返回的 revision，review_scope 使用同次返回的项目审阅标识。后续 inspect、status 可传 `--review-scope`，MCP 调用直接传 `review_scope`，提交时放在 `request.input`。它不能代替授权。切换作品、重建同名项目或改名后，先确认目标并重新读取，不能删除该字段重试。为兼容旧客户端，省略时仍执行授权和原稿版本检查，但同文大纲不能单靠内容版本区分项目。也可用 `--input -` 从标准输入读取。提案包含原文片段，勿提交到代码仓库。

```json
{"path":"开端.arc","base":"填入版本","review_scope":"填入同次返回的项目审阅标识","edits":[{"search":"雾很大","replacement":"港灯只剩一个光点"}]}
```

每份提案针对一个文件，每项替换限于一行，范围不得重叠，ARC 控制行受保护。默认 search 必须唯一。重复台词可在对应 edit 中提供 offset，按 inspect 返回的 content 从 0 起计 Unicode 码点。指定位置必须精确匹配原文。比如正文为 `🌧好好`，最后一个“好”的 offset 是 2。预览与新提案的 locations 按 edits 原顺序给出基线行列，均从 1 开始。旧记录可能缺少此字段。

新回执的 impact 区分小说与剧本。剧本逐行列出受影响的场景与嵌套选项路径，并统计整份稿件中保留的选项、跳转、动作与演出。只采纳部分修改时，提交回执按实际选择重新计算。受影响的对白不代表所有可达路线。采纳后仍需复测路线与人物知情范围。

剧本只能修改解析后可定位的对白。构思、引言、场景元数据、分支结构及动作参数受保护。原稿含无法无损解析的扩展时，先在原稿中核对。小说正文改稿也保留构思块。

preview 不创建记录。pending 待作者选择确认，committed 表示写入成功。重复原请求返回原回执。超时后按编号查状态。冲突时重新读取、比较并换新编号。反向操作会另建待审提案，按已采纳项在新稿中的实际位置恢复。旧回执没有写入位置，遇到重复片段时需人工核对。正式提交后，账号的 .sparkarc/changes 下会保留提案与完整原稿基线（含构思），每项目最多 1000 条。仅作者会话可以打开三方比较。审批冲突时可重新比较并下载提案副本，无法自动覆盖新稿。已采纳提案按实际选择重建对照稿。旧提案缺少恢复点且版本已变化时，需按最新原文重新提交。

## 多份稿件一起审阅

每份正文提交一个提案。在已有的 path、base 和 edits 之外，可以给同批提案填相同的 `group`（1 至 80 字符），便于作者选中当前页的同组稿件。执行顺序由 `requires` 指定。例如先提交小说提案 `draft-01`，再为剧本提案加上 `"group": "雾港终场", "requires": ["draft-01"]`。最多填写 9 个不同的已有提案编号。预览不创建编号。

作者在审阅页勾选 2 至 10 份稿件。每份稿件可单独选择修改项。先行提案须全部采纳，且对应正文仍与回执版本一致。跨页时先采纳先行提案，再处理后续稿件。若先行提案已部分采纳，需重新检查基线并另提后续修改。

系统先检查整批内容、版本和依赖，再为待写稿件保存原文。随后逐稿写入。中途失败时已完成的稿件会保留，按每项回执核对后再试。作者可在审阅页查看单份或批量审批前的原文，或对已提交的稿件发起逆向提案。批量写入后另行复测路线和角色知识。外部命令不能代作者批准或调取备份。

## 本机外部助手连接检查

由本机开发助手在作者明确允许启动可信宿主后执行 `agent probe --host codebuddy --json` 或 `agent probe --host opencode --json`。Windows 上的 OpenCode Desktop 可选 `--host opencode-desktop`，从安装目录选取最新稳定版 CLI。命令会启动程序，宿主自身可能联网。确认 PATH 和已安装软件可信。此操作不开放给远程 HTTP 或 MCP。

在临时目录中仅做 ACP 初始化，不发送作品、提示词或 API 凭据。临时配置不保证反映日常登录状态，也不是权限沙箱。data.status 为 ready 表示握手成功。image_input 表示接受图片输入，load_session 表示声明能加载会话。两者均不能证明能生图、能使用指定模型或获准改稿。非零退出时检查 missing（找不到程序）、failed（启动或通信失败）、timeout（超时）、incompatible（协议不匹配）。不要自动换到计费接口。

## 单句试写

在两人对戏里选择一轮对白和口吻，展开「文件交接或贴入候选」下载 line.json，交给开发助手。只包含当前句、此前公开的对话与口吻，先核对台词本身是否适合转交。

本机执行 `agent line --input line.json --json` 预览，不启动助手。作者同意后追加 `--run`，使用本机 CodeBuddy 账号，指定 deepseek-v4.1-flash 和 high。返回的完整 JSON 粘贴回原面板。只有完成的单句候选可以试用。退出码 5 时看 data.status，禁止把 preview 或中断当成成功。Ctrl+C 请求取消。data.cancellation 为 acknowledged 表示已收到宿主取消终态，unconfirmed 表示曾尝试取消但没有确认，none 表示未记录取消。超时与拒绝工具请求仍保留各自的失败原因。回执不保证上游立即停止计费。

## 连接本机排练

本机网页中打开「两人对戏 → 让外部助手试一句 → 连接本机助手」，可复制启动请求给开发助手。本地源码在 server 目录用 `python -m commands agent connect --origin http://127.0.0.1:12346`。交互终端显示的短期配对码仅填入指定工作台。只支持带端口的本机 HTTP 来源，域名与端口要完全一致。不能通过站点 API、MCP 或重定向终端取得配对码。

配对本身不试写。每次主动发送用本机 CodeBuddy 账号和额度。最多五次，五分钟未配对或空闲后退出。关闭连接会停止等待并尝试取消任务。候选在本机浏览器参与对读，不自动写稿。手机、远程站点和不支持 WebCrypto 的环境可继续用文件或粘贴。

### 连接本机助手核对伏笔

本机工作台从「人物与伏笔 → 全书 → 沿伏笔看全书」进入试改，打开邀请助手，选择希望核对的原句。请开发助手在本机交互终端执行 `python -m commands agent connect --purpose thread --origin http://127.0.0.1:12346`，来源以页面提供的为准。配对码仅填在该面板。单句排练默认使用 line，用途与地址不可混用。确认发送后才会使用本机 CodeBuddy 额度，回稿按句勾选，仍需另行送审。收起本机连接会断开。站点部署、移动端和其他助手可使用复制委托。

只想离线预览时，将委托里含 request 和 passages 的对象单独存为 thread.json，在 server 下运行 `python -m commands agent thread --input thread.json --json`。加 `--run` 才会试写。每次最多 32 处，输入限 64 KiB。完成时 data.candidate 为候选 JSON 文本，受保护的伏笔不能作为回填目标。命令回执含选中的原句，请勿公开日志。

## 小说试改前检查关联

从 work search 的小说命中取 unit_id、body_digest、offset 和 matched 的 Unicode 码点数（不按 UTF-16 长度）。例如检查四个码点：

```sh
python -m commands work impact --project 示例 --unit-id 稿件标识 --body-digest 可见正文摘要 --offset 0 --length 4 --json
```

原生导演和控制 MCP 使用 inspect_novel_impact，统一 MCP 使用 control_inspect_novel_impact。原生导演的项目由会话提供。offset 从零开始，返回的行号和选项号从一开始。changed 或找不到原稿时重新检索。unchecked 是无法核实的同稿来源数。uses 中 whole 表示整段取材，lines 和 locked 标示逐行关联，rules 只列出名称与选区相交的已保存分支规则。结果不包含对白正文，不扫描引擎工程，不授权批量替换。

### 整页核对改编

`python -m commands work impacts --project 示例 --input 选段引用.json --json` 读取 1 至 50 个选段引用组成的 JSON 数组，每项仅含 unit_id、body_digest、offset、length。统一 MCP 为 control_inspect_novel_impacts(project_name, passages)，传入同一数组。items 与输入逐项对应，除单段报告外还可能返回字符串 unavailable（身份不可用）或 invalid（范围超界）。按稿件去重 unchecked，按 excerpt 去重改编。覆盖范围仅限传入的选段。

### 将录制位置绑定到游戏游标

作者可直接在选段演出下载位置表。离线开发助手也可在 server 运行 `python -m commands recording bind --input route.voice-request.json --json`。输入对象含 source（选段 ARC）、excerpt（UUID）、version（正整数）、language、path（成功路线的 initial 对象、choices 与 events 数组）和 rows（按游玩顺序，每行含 key、source、speaker、track、review、selected）。key 为录制 UUID 或 null。track 依次使用 main、choice:选项名、after:选项名。说话人留空对应旁白。只支持选段编译器的一次命名选择或线性开场，不支持循环。selected 只表示作者已选本地文件。

输出 data 为 sparkarc.voice-map.v1。revision 对应游戏包内容版本。slots 中 at 是从零开始的游戏游标，step 是本条路线的访问顺序。candidate 仅代表候选，missing 未选择，unassigned 无编号，review 待复核。没有文件或版本证据时不可宣称可播放。

### 检查开发者本地配音目录

`python -m commands recording check --input route.voice-map.json --package story.json --clips voices --json`。每种语言单独使用一个授权目录，录音文件名为录制 UUID，扩展名可用 wav、ogg、mp3、m4a、flac。只核对顶层，不跟随文件链接，不打开音频。matched 仅确认该候选有唯一同名非空普通文件。absent 表示找不到，ambiguous 有多份，unusable 表示文件不可用。missing、review、unassigned 沿用位置表的未选、待复核和无编号状态，不自动配对。存在缺口时退出码 5，读取 data.files 查看结果。版本不符或路线断开时重新交付。静态检查不能证明引擎能解码声音或玩家已满足任务条件。

### 生成引擎配音目录

`python -m commands recording stage --input route.voice-map.json --package story.json --clips voices --output voice-kit --json`。仅在作者允许复制录音后使用。输出目录必须不存在。只接受唯一匹配的 16 位 PCM WAV，单声道或双声道，8–96 kHz，每句 0.3–120 秒，音频数据合计上限 512 MiB。命令只复制录音数据并去除附加元数据，不改变原文件。输出 voice-kit/voices/游戏包版本/游标.wav。按[玩法样例](../../presenter/Portable/README.md#给样例绑定本地配音)导入。

recording check 与 recording stage 也支持工作台「全部路线」导出的位置表数组（最多两条）。必须属于同一游戏版本、改编、保存版本和语言。开场按游戏游标去重。共享位置对应的录制编号或状态不一致时先统一作者侧版本，重新核对导出。

### 检查游戏字幕

`python -m commands recording captions --input captions.json --package story.json --json`。输入为工作台单独导出的 sparkarc.captions.v1，支持标准输入，最大 16 MiB。校验游戏版本、游标唯一性与范围、非空译文。输出 translated 和 original 分别为显示译文与沿用原文的游戏位置数，按整个包统计，包含未选路线。不输出正文，不校对语义。参见[双引擎字幕](../../presenter/Portable/README.md#给样例加入译文字幕)。

### 改稿后沿用字幕

`python -m commands recording carry --previous-package old/story.json --package story.json --input old/captions.json --json` 默认只读。kept 列出同版或仅台词变化时可继续显示原译的游标。review 中的 at 来自旧版，candidate 指新版可能位置。rewritten 需要检查改写，structure 只提示两版同场同人同句且唯一的位置，ambiguous 表示存在重句，not_found 表示未找到。变更结构后一律不自动迁移。

追加 --output new-captions.json 仅将 kept 中的译文另存为新版，拒绝覆盖。没有可沿用的字幕时不建文件。检查 written 判断是否写出。有待复核项退出码为 5，即便已写出部分译文。命令不比较语境和情感变化。

### 在本机核对系列设定

`python -m commands series compare --previous old.json --book book.json --incoming new.json --json`。三份文件均为同系列 sparkarc.world.v1，各不超过 1 MiB。需要 Node.js 24，直接使用工作台的条目和字段比较规则，不访问私人书架，不写项目。entries 按来稿顺序，n 从 1 开始。in_book 和 in_previous 表示本书和旧版是否包含同名条目。state 可为 same（一致）、unknown（缺旧值）、localOnly（仅本书有差异）、upstream（仅来稿有差异）、diverged（双方有差异）。whole 表示工作台「勾选仅来稿改动的部分」将勾选整条，否则 lines 列出将勾选的来稿正文行号（从 1 开始）。缺少条目可能只是导出范围不同。成功只表示对照已完成。
