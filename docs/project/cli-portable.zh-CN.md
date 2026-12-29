# 引火独立命令行

解压后保留 sparkarc-cli 整个目录。使用 Python 3.13，以下命令从该目录执行。首次安装依赖需要已配置的软件包源或本地轮子。请用单独的虚拟环境，避免影响已有服务。

## 读取作者的审稿笺

给开发助手一份由写作台下载的 SparkArc.reading-card.json 和单独授权的稿件。助手用 `python -I . review card --input SparkArc.reading-card.json --language zh-CN --json` 查看问题和证据要求。可选择 zh-CN、en-US、ja-JP、ko-KR。命令只读问题编号，不打开作品或请求模型。收到笺不意味着可以改稿。

## 交给游戏开发 Agent

想一次体验两部作品时，让开发 Agent 在解压目录执行 `python -I . game bundle --input presenter/Portable/examples/bundle.json --output release-01 --json`。在引火「试演灵感 → 打开作品」多选 release-01/play 里的交接单即可切换。独立引擎工程在 release-01/games。详见[批量交付](cli.zh-CN.md#批量交付独立剧情)。

作者想在 Web 继续改写开场时，开发 Agent 可按 presenter/Portable/examples/ferry/SparkArc.idea.json 起稿。使用 `python -I . idea build --input SparkArc.idea.json --output SparkArc.handoff.json --json` 生成交接单。这一步需要 Node.js 24，无需安装前端依赖。将完整作品交还作者在首页「试演灵感 → 打开作品」继续创作，保留交接单用于 game init --handoff 和验证。

连演作品沿用同一个入口。用 `python -I . idea build --input client/src/examples/linked-scenes/zh-CN.sequence.json --output duet.handoff.json --json` 可复现两幕五条路线。参见[连演编排和文件范围](cli.zh-CN.md#把前一幕的选择带进下一幕)。

给译者核对同一个名字的读法时，运行 `python -I . recording guide --input part.recording.json --language zh-CN --term 重楼 --json`。只读作者指定的录制单。不会连接项目、写回、调用模型或生成配音。

### 从可玩的故事开场

解压后在包内运行以下命令。需要 Node.js 24 和已安装的 CLI 依赖，输出请选空目录。

```sh
python -I . idea build --input client/src/examples/story-starts/zh-CN/encore.idea.json --output encore.handoff.json --json
python -I . game init --handoff encore.handoff.json --output encore --json
```

三个开场与 Web「试演灵感 → 从一个故事开场」共用原稿。umbrella 用收据核对证词，signal 分配电量，encore 选择如何完成委托。可换成 en-US、ja-JP、ko-KR。目录 catalog.json 列出来源、授权和按 UTF-8、LF 计算的 SHA-256。另存副本再改写。

安装依赖后用 `python -I . game init --output demo --json` 生成可编辑原稿、Godot 工程和 Unity 资源目录。让开发 Agent 在解压目录运行 `python -I . skill install --host codex --directory demo --json`，确认预览后加 --apply。Claude Code 使用 --host claude，WorkBuddy、CodeBuddy、Antigravity、OpenCode 分别使用 workbuddy、codebuddy、antigravity、opencode。绘图前可离线查阅 `python -I . skill read --topic art`。该命令同时安装创作与游戏技能，不覆盖已有修改。详见[安装与冲突处理](cli.zh-CN.md#使用同一份官方创作指南)。启用 Skill 不授予远端权限。改动 demo/source 后用 `python -I . game sync --directory demo --json` [预览增量交付](cli.zh-CN.md#更新已有交付)。

作者想试玩已有工程时，让开发 Agent 运行 `python -I . game handoff --source demo/source --intent "请试试改走另一条路" --output demo.handoff.json --json`。把文件交给作者在首页「试演灵感 → 打开作品」打开。参见[多场试演与回执](cli.zh-CN.md#多场剧本交给作者试玩)，独立包把命令前缀换成 `python -I .`。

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
| 用作者提供的剧本和私用书签定位试玩卡点 | `game bookmark --file story.arc --input SparkArc.bookmark.json --json` |
| 核对样例动作和跨引擎路线 | `game check --package story.json --manifest presenter/Portable/actions.json --routes client/src/examples/fog-harbor/routes.json --json` |
| 查看本人项目 | `project list --json` |
| 读取游戏交付方法 | `skill read --topic unity` |

样书命令假设从解压目录执行。游戏练习先将网页导出的 fog.arc 放到这里，已存在的输出文件不会被覆盖。内附的动作清单只描述示例。自己的项目需要换成实际绑定清单。broken 的预期退出码为 5，fixed 为 0。以上离线操作无需登录或模型。技能在 server/skills/sparkarc 中，复制到宿主项目的技能目录前先核对同名文件。单个助手也可以按指南逐步执行。

项目读写需另行连接同版服务。通过本机凭证管理工具为客户端进程提供 SPARKARC_MCP_KEY 和 SPARKARC_URL，默认地址为 http://127.0.0.1:6688。远程连接使用 HTTPS。不要在命令参数、技能或聊天中放入密钥。改稿提案需要作者在工作台授权和审阅。客户端不会自行配置模型或请求订阅上游。

SHA256.json 列出随包文件摘要，供核对解压完整性。发行来源应另行确认。升级时解压至新目录并先运行离线检查。

## 作品交付检查

解压后在 sparkarc-cli 中执行。示例把《停钟之夜》与虚构的 Town 宿主对照。团队接入时替换为自己的固定作品目录和独立导出的宿主清单，输出须为新目录。

~~~sh
python -I scripts/verify_game.py --source presenter/Portable/examples/clocktown --host presenter/Portable/examples/clocktown/example-host.json --output review-01
~~~

脚本调用 game init 和 game check，在 delivery 创建双端工程并对照两端剧情包和路线文件，复核原稿、预期停留、动作参数及接入差异。方法变化会列出复测建议，缺失动作或不兼容参数使检查失败。进程成功返回 0，确定性检查未通过返回 5，输入或环境错误返回非零。仅在成功后使用交付物。summary.md 面向作者，report.json 供自动化读取。两者都可能含未公开的动作名和场次。公开仓库的示范工作流只归档公开样例的报告，私稿请使用受控环境。引擎运行结果另用 game report 核对。

## 让开发 Agent 检查重开游戏后会不会重复发奖

在独立包根目录执行 `python -I . game init --source presenter/Portable/examples/clocktown --output town --json`。仅内置钟城源会附带两个公会演练脚本。请开发 Agent 按生成目录的 skills/sparkarc-game/SKILL.md 分进程交信、结算和核账，再单独验证临时文件冲突与损坏档案。无需提供真实玩家档案。默认路线验证和游戏中实际写盘是两项独立检查。

## 带回已有的 Yarn 对白

在首页「试演灵感 → 打开作品」单独选择一份 .yarn。试演从首个节点开始，先检查转换说明。可改对白或选项，选择「带回 Yarn」生成新的文件。原来的注释、行标和格式只在本地保留。含原文的诊断报告请按私稿保管。

Agent 在独立包内可执行以下命令。需要 Node.js 24。

    python -I . yarn build --source presenter/Portable/examples/ferry/last-light.yarn --output lamp.handoff.json --json
    python -I . game init --handoff lamp.handoff.json --output lamp --json

支持单文件、唯一的 ASCII 标识符标题、人物对白、旁白、单层末尾选项、选项内对白和末尾本地跳转。只含跳转的选项会多出一拍旁白停顿（pause），带回 Yarn 不增加该行。条件、插值、其他命令、跨文件跳转和未映射的结构会阻止交付。最多 256 KiB，原稿和 ARC 各不超过 65536 个 UTF-16 单元，原稿最多 8192 行。最多收集 32 条终点路线，搜索限 64 次转移、2048 次展开，limit 表示结果不完整。退出码 5 或 delivery.output 为空时没有生成交接单。报告只有行号和原因码，原稿不覆盖。并非完整 Yarn 编译器，返回游戏前仍须在原工程核对。

语法范围参照 [Yarn 节点](https://docs.yarnspinner.dev/write-yarn-scripts/scripting-fundamentals/lines-nodes-and-options)、[选项](https://docs.yarnspinner.dev/write-yarn-scripts/scripting-fundamentals/options)与[跳转](https://docs.yarnspinner.dev/3.1/write-yarn-scripts/scripting-fundamentals/jumps)。

## 一批剧情的增量检查

让开发助手把已授权的剧情目录写成 JSON 数组，例如 ["demo/source","encore/source"]。在相同工作目录执行。

    python -I . game batch --input units.json --plan --json
    python -I . game batch --input units.json --stop-on-error --json > first.json
    python -I . game batch --input units.json --previous first.json --json
    python -I . game batch --input units.json --only 1,3-5 --plan --json

最后一条仅适用于至少五项的清单。增量结果中的 unchanged 是按上次通过结果和本次文件内容复用，stopped 表示尚未开始。retry 给出本次仍需处理的序号。范围从 1 开始。不要使用他人发来的报告作为可信基线。发布前不带 --previous、--only、--plan 再执行一遍，检查退出码为 0、full 为真且 failed 为零。game bundle 会独立全检。

## 本机排练

在可信本机工作台的两人对戏中，使用「连接本机助手」。在本机交互终端执行 `python . agent connect --origin http://127.0.0.1:12346`，按浏览器地址栏调整来源。将临时码只输入自己的工作台。每次试写会由本机 CodeBuddy 执行并可能使用额度。未安装或远程访问时仍可用文件交接。

作者交付三份同系列设定快照时，可用 Node.js 24 运行 `python -I . series compare --previous old.json --book book.json --incoming new.json --json`。只在本机核对，返回来稿中从 1 开始的条目和建议字段行号，不读取书架。
