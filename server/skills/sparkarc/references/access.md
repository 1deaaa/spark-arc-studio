# 按当前环境选择调用方式

在源码仓库的 server 目录使用项目解释器运行 `python -m commands capabilities`，再用 `python -m commands schema scene.read` 查看参数。使用独立客户端时把示例前缀 `python -m commands` 换成独立环境的解释器、`-I` 和解压目录绝对路径。示例相对路径按工作目录调整。客户端目录只说明本地支持的能力。服务端权限、项目和版本需要单独核对。不要把作品、令牌或完整环境变量粘贴到问题报告。

| 意图 | CLI 子命令 | 统一 MCP 工具 |
|---|---|---|
| 确认项目 | project list | control_list_projects |
| 盘点小说与剧本 | work list | control_list_manuscripts |
| 查看场景、跳转、动作与背景 | work inspect | control_inspect_manuscript |
| 核对章节 | chapter list | control_list_chapters |
| 读大纲 | outline read | control_read_chapter_outline_raw |
| 读正文 | scene read | control_read_chapter_scene |
| 读取本指南 | skill read --topic novel | control_read_creation_guide |

旧控制服务使用不带 control_ 的名称。按 next_offset 翻页，使用 items 中的 path 精确定位。小说与剧本可能同名，不能凭名称推断改编关系。章节索引从 0 开始。先核对大纲与实际章节是否一致，勿把规划稿当成已保存正文。

查前文用 `python -m commands work search --project 示例 --query 灯塔 --scope novel --json` 或 control_search_manuscripts。核对 skipped，沿 next_cursor 翻页。台词命中需要回到对应场景核对路线和听众。可见正文坐标不能直接用作原文件改稿偏移。

本机可用 `python -m commands check route --bundle ../client/src/examples/fog-harbor --route B2 --revision fog-1 --variant broken --json` 复现教学错误。改为 fixed 重新检查。退出码 5 时检查 findings 和 errors。此命令只回放本机样例。

仅 MCP 的客户端可直接读取资料并起草修订。用户明确要求原生代办时才调用 control_submit_director_task，保留 task_id，查询 control_get_task_status 和 control_read_task_result 后读回作品。超时先查原任务。没有写入授权时向作者提交文字建议。

有 CLI 和作者临时授权时，使用 change inspect 获取正文与 revision，按 change.propose 的 schema 组织 edits，先用 change propose --dry-run 预览。确认符合用户意图后再提交待审提案。保留 request_id，用 change status 查询采纳结果。只有 committed 才报告已写入，核对 selected 中从零开始的条目。冲突后重新比较，禁止强制覆盖。
