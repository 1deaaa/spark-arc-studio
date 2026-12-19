# 引火命令行

在 server 目录使用项目 Python 环境执行以下命令。帮助和结构查询不需要运行服务、模型或登录。这里以 python 代表已确认的项目解释器。

```text
python -m commands --help
python -m commands capabilities
python -m commands schema scene.read
python -m commands scene read --help
```

## 读取自己的项目

连接运行同版后端的实例。通过本地安全凭证管理工具向进程环境提供 SPARKARC_MCP_KEY，使用[统一 MCP 服务](mcp-integration.zh-CN.md)的本人凭证，不能填模型密钥。SPARKARC_URL 默认为 http://127.0.0.1:6688，远程要求 HTTPS。核对实例归属后再传入凭证，客户端不跟随 HTTP 重定向。不要把密钥填进脚本、命令行或问题报告。

```text
python -m commands project list --json
python -m commands chapter list --project 示例
python -m commands scene read --project 示例 --chapter-index 0 --scene-index 0 --json
python -m commands outline read --project 示例 --chapter-index 0
```

索引从零开始。省略场景索引读取整组。旧 MCP 的 -1 哨兵由兼容入口处理。输出正文沿用当前创作工具的文本格式，可能同时包括大纲说明和文件内容。读取完成不代表对应场景已有保存的正文。

## 自动化

命令通过服务端的 /api/commands/v1/ 加命令标识发起 POST 请求。认证复用 MCP 身份，只允许显式列出的命令。请求体由 project 和 args 组成，主体身份不从参数读取。携带 --json 的服务调用输出 schema_version、command、status 和 data 或 error。帮助和能力描述来自客户端内置契约，不能代表远端一定可用。

退出码 0 表示命令完成，2 表示参数错误，3 表示认证或授权失败，4 表示资源缺失或不可见，6 表示传输或协议异常，其他失败使用 1。脚本先检查退出码，命令结构不合法时参数解析器将帮助写入标准错误。

## 扩展

命令声明在 server/commands/catalog.py，读取用例在 server/commands/reading.py。可复用业务逻辑归具体领域，协议适配层不复制读取或写入。现有工具分配、外部允许范围和兼容名称仍由原入口控制。增加新操作要测试 CLI、公开工具、未授权与跨项目路径。
