# Unity 与 Godot 剧情交付

改稿时为 game handoff 附上实际起稿用的 --parent 原交接单.json。工程接收新版先用 game sync 预览。来源不明或两边都改过时，按 sparkarc-game「已有游戏收到改稿」核对并向作者说明取舍。

接入已有游戏的背包和任务存档时，优先阅读随附 sparkarc-game 的「接到已有游戏的存档」。两端样例通过 SparkSession 收集当步动作，宿主同意提交后再更新游标。Unity 默认播放器用内存槽，Godot 可手动留本机书签。以独立包自带的 presenter/Portable/examples/clocktown 为源执行 game init，还会生成可单独运行的公会存档演练。它仅用于可写的隔离工程，正式游戏需接入自己的存档服务。

多场剧本用 `game handoff --source demo/source --intent "本次希望试走的分支" --output demo.handoff.json --json` 交回作者在首页「试演灵感 → 打开作品」试玩。保留原动作清单供开发侧复测，详见 sparkarc-game 的「多场作品交回作者」。

新项目先用 `game init --output demo --json`，已有作品用 `game init --source demo/source --output trial-02 --json`。可编辑文件在 source。对照随附的 skills/sparkarc-game/SKILL.md 设计分支和验收路线。输出目录只可新建。

- Godot 4 打开 Godot/project.godot 运行主场景。进入 Godot 目录运行 `godot --headless --path . --script verify.gd` 验证路线。给玩家的 Windows 样例有专用导出预设与包外核验脚本，见随附游戏接入 Skill 的「导出 Godot 试玩包」。只发送已验证的同名 exe 和 pck，不发送开发工程。
- Unity 将 Unity/Assets 的内容导入空工程，先保存或关闭未命名场景，再选 SparkArc → Create Playable Scene，打开 Assets/SparkArcPreview.unity，按 Play。已有同名场景时不会覆盖。需要手工集成时，在空物体挂 FogHarborSample 并拖入 story.json。菜单 SparkArc → Verify Fog Harbor 核对路线。需要 JSON 序列化和 IMGUI 模块。已有项目先检查同名文件。
- 作者只想在 Windows 试玩时，按 sparkarc-game 的「Unity 独立试玩」构建到空目录，保留运行库与数据目录。先试一条路线，说明验证范围。
- 两端样例演示 light:main 和单参数 notice。参考 presenter/Portable/examples/clocktown 的交信、解谜、守桥、经营、调兵和遭遇路线，验证缺失数据、门槛不足、等待信号及重复领奖。自定义动作需在宿主实现并实测。routes.json 是测试答案，发行时移除。
- 修改原稿后用 `game sync --directory demo --json` 预览，收到新版交接单可加 --handoff。仅在核对预览后追加 --apply --plan 和计划摘要。保留宿主代码和 .sparkarc-delivery.json，冲突时另建对照目录。旧存档须核对版本。再跑两端验证，用 game report --previous 对比上一版交接单。

把场景入口、选择、进入条件、出口、动作、结算和再次进入的预期写成一条可重演路径。核对角色和资源绑定、动作名、参数个数与类型。区分节点动作和场景结束效果。保留游戏端手工绑定和未识别的扩展。

检查四种情形。条件不满足时不进入。嵌套分支返回时父场景尚未完成。显式跳转时核对源场景结算次数与目标条件。读档后核对一次性奖励是否被重复发放。

分别报告数据库导出、SDK 读取、编辑器运行和真实回调。只有导出文件时，把后三项留为待检。网页预演不触发真实游戏奖励。

跨引擎交付共用 game.build 与 game.check。用 actions.json 或 Unity 导出的动作清单核对剧情包，可附存档检查版本。通过 --routes 指定与 Unity、Godot 验证脚本相同的路线 JSON，逐条核对选择、结局片段、动作顺序及参数、完成标记。退出码 5 时按 issues 里的 route_id、step 和 line_index 定位首个差异。离线回放、宿主绑定及实际引擎测试分别报告。
