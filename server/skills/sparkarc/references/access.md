# 按当前环境选择调用方式

在源码仓库的 server 目录使用项目解释器运行 `python -m commands capabilities`，再用 `python -m commands schema scene.read` 查看参数。使用独立客户端时把示例前缀 `python -m commands` 换成独立环境的解释器、`-I` 和解压目录绝对路径。示例相对路径按工作目录调整。客户端目录只说明本地支持的能力。服务端权限、项目和版本需要单独核对。不要把作品、令牌或完整环境变量粘贴到问题报告。

| 意图 | CLI 子命令 | 统一 MCP 工具 |
|---|---|---|
| 核对授权 | workspace capabilities --project 示例 | control_workspace_capabilities |
| 读取改稿基线 | change inspect | control_inspect_change_base |
| 预览或提交待审提案 | change propose | control_propose_change |
| 查询作者决定 | change status | control_get_change_status |
| 确认项目 | project list | control_list_projects |
| 批量核对项目资料 | story context --input 资料.json | control_read_story_context |
| 世界观 | worldview read | control_read_worldview |
| 角色及确认关系 | character read --character-name 阿澄 | control_read_character |
| 梗概 | synopsis read | control_read_synopsis |
| 节拍表 | beats read | control_read_beat_sheet |
| 盘点小说与剧本 | work list | control_list_manuscripts |
| 发布前核对整部剧本 | work preflight | control_check_publication |
| 核对同名标题与跳转声明 | work references --scene 塔门 | control_list_scene_references |
| 查看场景、跳转、动作与背景 | work inspect | control_inspect_manuscript |
| 核对章节 | chapter list | control_list_chapters |
| 读大纲 | outline read | control_read_chapter_outline_raw |
| 核对自动写作保存回执 | work receipts | control_check_writing_receipts |
| 核对拟建底稿与同名文件 | outline plan | control_plan_outline_files |
| 读正文 | scene read | control_read_chapter_scene |
| 读取本指南 | skill read --topic novel | control_read_creation_guide |

旧控制服务使用不带 control_ 的名称。按 next_offset 翻页，使用 items 中的 path 精确定位。小说与剧本可能同名，不能凭名称推断改编关系。章节索引从 0 开始。先核对大纲与实际章节是否一致，勿把规划稿当成已保存正文。

同名时只返回候选编号。用 `character read --character-name 阿澄 --character-id 2` 或 `control_read_character` 的 `character_name` 和 `character_id` 核对档案。编号只在当前项目内有效，换项目须重查。不要按顺序猜角色。旧版没有编号参数时，用 `story context` 的 `characters` 按编号查询。

场景改名前检查原名和新名的引用。按 next_cursor 翻页，检查 skipped 和每份文件的 revision。local_titles 表示同稿重名数量，0 或多个都需要作者核对。跨稿同名不等于存在跳转绑定。

查前文用 `python -m commands work search --project 示例 --query 灯塔 --scope novel --json` 或 control_search_manuscripts。稀疏线索可加 `--windows 3`（MCP 用 windows=3）跨空页。每页累计 skipped，沿 next_cursor 翻页，空页仍要继续。保留原来的阅读截止参数。剧本命中看 arc.kind。intro 是场景引言，option 是选择文字，dialogue 才是对白。按 arc.scene、choices、speaker 回到对应场景核对路线和听众。同一场景中的不同分支不代表角色同时听见。可见正文坐标不能直接用作原文件改稿偏移。

本机可用 `python -m commands check route --bundle ../client/src/examples/fog-harbor --route B2 --revision fog-1 --variant broken --json` 复现教学错误。改为 fixed 重新检查。退出码 5 时检查 findings 和 errors。此命令只回放本机样例。

仅 MCP 的客户端可直接读取资料并起草修订。用户明确要求原生代办时才调用 control_submit_director_task，保留 task_id，查询 control_get_task_status 和 control_read_task_result 后读回作品。超时先查原任务。没有写入授权时向作者提交文字建议。

大纲局部修订使用 setting:outline。先读授权基线，按分组和场景序号核对标题，再按全文码点偏移精确指定已有描述行。一幕一份，先预览核对 impact.outline_scene，再请作者审阅。不要把标题、元数据、关键对白、跳转、构思或引用当作描述行。若要改多幕，先等上一份采纳并读回最新版本，再定位下一幕，不要用旧版连续提交。局部改动不会同步关联的稿件。

修改世界观时，按作者要求，使用已有改稿授权。inspect 与 propose 的 path 都填 setting:worldview。按最新版本定位模块和原句，保留标题、字段和上下文，只提交行内替换。先预览，再送审。遇到版本冲突重新核对，不能绕过审批直接覆盖文件。只有采纳后读回内容与目标一致，才可据此继续改写剧情。

人物设定沿用改稿授权。用 story context 的 cast 核对角色编号，遇到同名需确认具体人物。用 character:数字编号（例如 character:7）作 inspect 和 propose 的 path，只提议设定正文的单行替换，不能改名或改关系。每批只处理一份角色提案。角色库变动后重新核对，不猜测旧编号指向谁。

在提出换图建议前，按 path 与 revision 分组，读完所有页再用 origins 和 shown_origins 追溯沿用镜头。说明一定会换、仅部分路线换和被遮挡的区别。要保留某一句，就排除可能影响它的全部来源。来源不全、版本变化或有跳过项时说明缺口。先给作者列清单，不直接改 ARC 文件。作者要求提案时，从 change.inspect 取得同版原稿，向 change.propose 或 propose_change 发送完整单行 @show（保留缩进与空白），offset 指向该行首个码点，从 0 算。只替换项目已有、同类型的规范素材编号，bg、illustration 或同角色 sprite，一份提案只换一对素材。仅选实际显示的显式来源。先预演核对 impact.image_swap，待审不等于已采用。

核对立绘和镜头时，按清单 ID 调用 work images 或 list_image_references。核对 kind、visibility、choices 和 skipped。沿用背景或插图与按句选择的默认立绘含义不同。分支汇合后画面可能随路线变化，复测时保留各自选择。不能把绑定记录当成已下载图片或已发布的画面。

核对人物改动的影响时，在作者允许的阅读范围内分别查原设定的关键短语、新设定与姓名。允许查完整作品时用 work search 的 all 范围。按章节列出原句、说话人或时间线索，区分同名、回忆和不同路线。文字相同不等于矛盾。仅提交人物提案不会修改正文，勿把全文命中当作批量替换授权。

作者按项目和入口临时授权。先核对当前入口可用命令，权限不足时停止改稿，不切换入口绕过限制。使用 CLI 时，使用 change inspect 获取正文、revision 与 review_scope。将 review_scope 原样放进提案 JSON，后续读取与查状态带 --review-scope。项目标识冲突时保留草稿，先核对目标，不可去掉标识后重试。旧版未返回该字段时，说明缺少跨项目保护并核对作品，按 change.propose 的 schema 组织 edits，先用 change propose --dry-run 预览。确认符合用户意图后再提交待审提案。保留 request_id，用 change status 查询采纳结果。使用 MCP 时，传 project_name 和 path 获取基线。提交参数含 project_name 和 request，request 内放 request_id、dry_run 和 input 对象。input 含 path、base（刚读到的 revision）、review_scope（同次读取的项目审阅标识）、edits（每项有 search 和 replacement）。先将 dry_run 设为 true，确认预览后再设为 false。超时用 project_name、review_scope 与 request_id 查询。只有 committed 才报告已写入，核对 selected 中从零开始的条目。冲突后重新比较，禁止强制覆盖。

发布前先查看 problem。按相对路径、场景和行号核对第一处错误，修订后重查。向作者列出 ignored_visuals 中被跳过的旧演出。此检查不触发模型、发布或游戏运行。
