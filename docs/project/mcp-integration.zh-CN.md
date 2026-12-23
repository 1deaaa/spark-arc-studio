# MCP 接入指南

SparkArc 提供一个统一的 Streamable HTTP MCP 服务。灵感与控制能力在同一个服务中按工具命名空间组织，并共用当前用户的 MCP API Key。

| 服务 | 地址 | 用途 |
| :--- | :--- | :--- |
| SparkArc 统一 MCP 服务 | `/api/mcp/` | 捕获灵感、查询项目、提交 Director 工单、读取进度与结果 |
| 控制兼容入口 | `/api/mcp/control/` | 为已有客户端保留的控制工具入口，新配置不必使用 |

## 获取配置

登录 SparkArc 后，在桌面端仪表盘或移动端 AI 管理页面打开「MCP 连接服务」。连接卡片会生成统一服务的可复制 JSON 配置，并在文本配置中保留旧控制入口地址。重置 API Key 后，旧 Key 会立即失效。

远程 MCP 客户端应使用实际可访问的 SparkArc 后端地址，而不是前端开发服务器地址。例如：

- 本机裸机部署：`http://localhost:6688`
- Docker 部署：`http://localhost:7788`
- 远程部署：`https://你的域名`

## 客户端配置

将示例中的域名和 Key 替换为实际值：

```json
{
  "mcpServers": {
    "spark-arc": {
      "type": "http",
      "url": "https://你的域名/api/mcp/",
      "headers": {
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
        "Authorization": "YOUR_MCP_API_KEY"
      }
    }
  }
}
```

`Authorization` 直接填写 MCP API Key，不添加 `Bearer` 前缀。建议保留地址末尾的 `/`，避免依赖客户端的重定向兼容性。

## 工具范围

统一服务提供 34 个工具。灵感工具保留原名：

- `capture_spark`：捕获并扩展灵感。
- `list_sparks`：查询灵感列表。

控制工具统一使用 `control_` 前缀，避免不同业务域的工具重名：

- 工单与控制：`control_submit_director_task`、`control_get_task_status`、`control_list_tasks`、`control_read_task_events`、`control_read_task_result`、`control_cancel_task`、`control_get_all_work_status`。
- 官方创作指南可用 `control_read_creation_guide`，topic 支持 start、novel、interactive、unity 和 access。只返回公开文本，无法读取用户安装的私人 Skills。
- 已授权共享命令用 `control_workspace_capabilities` 查询。改稿使用 `control_inspect_change_base`、`control_propose_change` 和 `control_get_change_status`。
- 项目概览：`control_list_projects`、`control_list_manuscripts`、`control_inspect_manuscript`、`control_search_manuscripts`、`control_list_scene_references`、`control_check_publication`、`control_replay_manuscript`、`control_get_project_overview`。
- 只读查询：`control_list_chapters`、`control_read_chapter_scene`、`control_read_chapter_outline_raw`、`control_read_worldview`、`control_read_character`、`control_read_synopsis`、`control_read_beat_sheet`、`control_search_project`、`control_semantic_search`、`control_list_inspirations`、`control_read_inspiration`、`control_check_scriptwriter_status`。

已有客户端如果仍连接 `/api/mcp/control/`，可以继续使用未加前缀的原控制工具名；新客户端应连接统一入口并使用 `control_` 前缀工具名。

发布前调用 `control_check_publication` [检查整部剧本](cli.zh-CN.md#发布前检查剧本)，按 problem 修订后复查，并告知作者有哪些旧演出会被忽略。

用 `control_search_manuscripts` 查已保存的可见正文，返回包含原句的片段。核对 skipped 并沿 next_cursor 翻页，详见[查前文](cli.zh-CN.md#查前文)。用 `control_list_manuscripts` 获取正文相对路径，按 next_offset 翻页。把 path 原样传给 `control_inspect_manuscript` 可检查场景、动作和背景引用。作者临时授权后，客户端可直接通过 MCP 提交待审提案。只有用户明确要求原生模型代办时，才用 `control_submit_director_task` 交给导演执行。兼容入口使用 `submit_director_task`。

改场景名前用 control_list_scene_references 按 project_name 与 scene 查看已保存的原文行号，分页与重名判断见[核对场景引用](cli.zh-CN.md#核对场景引用)。

## 外部改稿

在「改稿审阅」开启 MCP 后，用项目名 project_name 调用 control_workspace_capabilities。返回的 mcp_name 是控制入口原名，统一入口加 control_ 前缀。这里列出已接入共享命令层的操作。工具列表仍包含需要授权的工具，执行时会重新检查。

1. 将清单中的 path 连同 project_name 传给 control_inspect_change_base。原稿可能含构思，避免记录或转发完整返回值。
2. 调用 control_propose_change。以下是工具参数示意，替换路径、原句及版本。重复句还要在对应项提供 offset（原文件 Unicode 码点位置，从零开始）。

```json
{
  "project_name": "示例",
  "request": {
    "request_id": "harbor-01",
    "dry_run": true,
    "input": {
      "path": "开端.md",
      "base": "<读取的 revision>",
      "edits": [{"search": "雾升起来了。", "replacement": "雾漫过了栈桥。"}]
    }
  }
}
```

3. 核对 preview 后，保持内容和编号，将 dry_run 改为 false。pending 表示已入审阅台。作者在工作台采纳后，用 project_name 和 request_id 调用 control_get_change_status，核对 committed 和 selected，读回原文。撤权后停止查询。详见[授权范围](cli.zh-CN.md#改稿审阅)。

## Director 工单流程

1. 调用 `control_list_projects` 确认项目名。
2. 调用 `control_get_project_overview` 获取当前项目状态。
3. 在客户端保存本次请求编号与参数，调用 `control_submit_director_task` 并保存返回的 `task_id`。
4. 用 `control_get_task_status` 或 `control_read_task_events` 轮询。
5. 完成后调用 `control_read_task_result`，再用只读查询工具验证项目内容。

以上是统一入口的工具名；通过 `/api/mcp/control/` 兼容入口时，去掉工具名中的 `control_` 前缀即可。

建议首次提交就传入 `request_id`，例如 `intro-rewrite-01`。编号在同一账号下唯一，限 1 到 64 位英文字母、数字、下划线和连字符。兼容旧客户端，省略编号时每次调用都会新建工单。

- 断线后原样重发请求。即使任务已结束，也只返回原任务的当前状态。用 task_id 查询事件与已写入内容。
- 同号更改项目、指令、意图或返回样式会收到 `request_conflict`。需要再次执行时先核对原任务的写入记录，再用新编号。
- 提交时项目必须存在。`project_unavailable` 表示找不到可核对的项目目录。工单与转交的自动写作绑定到提交时的项目实例，目录被替换后应重新核对项目和大纲。同名重建或从备份更换目录后，原编号会返回 `request_conflict`。
- 升级前的历史快照缺少项目实例信息。仍可按 `task_id` 读取原结果，不再用旧 `request_id` 恢复执行。请先核对原成果，确实需要重新执行时使用新编号。
- `snapshot_unavailable` 表示无法核对原记录，需先恢复工单快照。不要换号重试。
- 去重依赖同一服务进程和该账号的持久化快照。部署时让同一账号的工单由一个进程处理，多实例间没有分布式互斥。

工单按用户持久化。服务重启后，已完成任务仍可读取；重启时尚未完成的任务会恢复为 `error/interrupted`，不会被错误标记为仍在运行。

## 安全边界

- 统一服务和控制兼容入口都必须通过用户 MCP API Key 鉴权。
- 工单状态、事件、结果与取消操作只能由创建工单的用户访问。
- `project_name` 只能是项目目录名，不能包含 `/`、`\`、`.`、`..` 或绝对路径。
- `semantic_search` 依赖用户已启用语义检索并配置 Embedding 模型；未启用时会返回明确状态。
- MCP API Key 等同于远程操作凭证。公网部署必须使用 HTTPS，并限制后端端口和反向代理访问策略。

### 跨稿协作

`control_propose_change` 的 input 支持可选组名 `group` 和先行提案编号列表 `requires`。同一项目中可以关联已提交到收件箱的 CLI 提案。组名仅用于选择，依赖关系需显式声明。作者仍须在网页逐项审阅，MCP 可通过 `control_get_change_status` 查询每份稿件的处理结果。详见[跨稿示例与失败恢复](cli.zh-CN.md#多份稿件一起审阅)。
