# 引火独立命令行

解压后保留 sparkarc-cli 整个目录。使用 Python 3.13，以下命令从该目录执行。首次安装依赖需要已配置的软件包源或本地轮子。请用单独的虚拟环境，避免影响已有服务。

## Windows PowerShell

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -I . reference
.\.venv\Scripts\python.exe -I . bench run --json
```

## Linux 与 macOS

```sh
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -I . reference
.venv/bin/python -I . bench run --json
```

将 reference 换成 capabilities 可查看 JSON 结构及 example_argv 参数数组。用 workspace capabilities --project 示例 --json 核对指定项目的服务端授权。

## 试一次改编核对

将上面的 `bench run --json` 替换成 `adapt compare --input client/src/examples/fog-harbor/adaptation.json --json`。样例会返回退出码 5。核对报告中的三个单元，南星对白可以预览，手动近景保留，锁定配音需在改词后复听。此步骤不改稿、不合成语音。

## 交给外部助手

将启动前缀换成虚拟环境解释器绝对路径、`-I` 和解压目录绝对路径，例如 `/opt/sparkarc-cli/.venv/bin/python -I /opt/sparkarc-cli`。这样可从作品目录直接运行，输入文件相对于当前工作目录。技能提到的 `python -m commands` 可以用该前缀替换。使用 `-X utf8` 可在采用旧编码的终端显式指定 UTF-8，放在 `-I` 前面。

| 目的 | 追加参数 |
|---|---|
| 阅读指南 | `skill read --topic start` |
| 查看协议 | `schema work.search` |
| 查本机样书目录 | `novel preview --file client/src/examples/fog-harbor/novel.md --json` |
| 复现知情冲突 | `check route --bundle client/src/examples/fog-harbor --route B2 --revision fog-1 --variant broken --json` |
| 确认修复 | 上一条改为 `--variant fixed` |
| 编译教学页导出的对白 | `game build --file fog.arc --output story.json --json` |
| 核对样例动作和跨引擎路线 | `game check --package story.json --manifest presenter/Portable/actions.json --routes client/src/examples/fog-harbor/routes.json --json` |
| 查看本人项目 | `project list --json` |
| 读取游戏交付方法 | `skill read --topic unity` |

样书命令假设从解压目录执行。游戏练习先将网页导出的 fog.arc 放到这里，已存在的输出文件不会被覆盖。内附的动作清单只描述示例。自己的项目需要换成实际绑定清单。broken 的预期退出码为 5，fixed 为 0。以上离线操作无需登录或模型。技能在 server/skills/sparkarc 中，复制到宿主项目的技能目录前先核对同名文件。单个助手也可以按指南逐步执行。

项目读写需另行连接同版服务。通过本机凭证管理工具为客户端进程提供 SPARKARC_MCP_KEY 和 SPARKARC_URL，默认地址为 http://127.0.0.1:6688。远程连接使用 HTTPS。不要在命令参数、技能或聊天中放入密钥。改稿提案需要作者在工作台授权和审阅。客户端不会自行配置模型或请求订阅上游。

SHA256.json 列出随包文件摘要，供核对解压完整性。发行来源应另行确认。升级时解压至新目录并先运行离线检查。
