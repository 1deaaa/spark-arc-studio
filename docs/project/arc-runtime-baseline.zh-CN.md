# ARC 从编辑到交付

同一份[雾港原稿](../../client/src/examples/fog-harbor/story.arc)和[四条输入路线](../../client/src/examples/fog-harbor/routes.json)分别用于编辑往返、网页试玩和[两个引擎的交付验证](../../presenter/Portable/README.md)。发布实际项目时，先检查原稿，再检查所选目标产物，最后在目标引擎走一次玩家路线。

## 能力和差异

| 行为 | 编辑器与网页 | SQLite 和原有 Unity SDK | 跨引擎剧情包 v1 |
|---|---|---|---|
| 选项结束 | 回到父级后续对白 | SDK 通过分支栈返回 | 编译时确定返回节点 |
| 显式跳转 | 优先于默认推进，缺失和重名停在原处 | 发布核对整部剧本，SDK 结算来源场景后检查目标 | 编译时检查文件内引用，跨文件目标未支持 |
| 自然结束 | 播放器可按项目目录进入下一幕 | SDK 关闭当前对话，下一幕由宿主触发 | 终点编号为 -1，需要串场时写明跳转 |
| 游戏动作 | 编辑器保留参数，预演只展示声明 | Unity 导出保留通用动作，绑定由宿主提供 | 清单检查绑定，路线检查顺序与参数，恢复存档不重发 |
| 网页演出 | 保留 `@show` 与通用动作的区分 | Web 导出保留，Unity 导出移除网页演出 | 忽略并报告省略节点数 |
| 条件与效果 | 角色知情诊断和变量试算各自独立，普通预演不执行游戏脚本 | SQLite 保留条件和效果，SDK 根据宿主状态处理 | 未支持，编译拒绝，不能忽略后继续交付 |
| 完成与排序 | `@act progress:main` 是带参数的动作 | `stories.progress` 表示导入顺序，与同名动作无关 | `once_key` 记录离开场景后的完成标记，标记不阻止重复进入 |

自然结束和网页演出的行为属于目标约定不同。按选项文本回放时同名选项曾出现两端取值不同的实现偏差，现统一拒绝歧义。实际玩家仍可用选项下标选中任一项。

## 编辑动作与演出

桌面工具箱和移动端对话编辑器按列表顺序写出动作。上下移动会改变游戏回调顺序。可视化模式中，已关联动作改名和调序保留原标识。复制参数后需要选一个不同的动作名，已关联动作的副本会分配新标识。改名后请同步核对宿主绑定和路线预期，稿内标识不能代替游戏函数名。

同一句不能出现两个同名动作。动作名使用英文字母、数字和下划线，避免纯数字键、保留键 `__proto__` 和旧演出键 `bg`、`sprite`。参数用逗号分隔。编辑不完整或有冲突时，当前修改不会写入剧本，可点击还原回到上次有效内容。JSON 模式接受字符串或字符串数组，按键保留引用。需要改名或删除已关联动作时切回可视化模式。

演出提示改值时沿用原引用。删除动作或演出再新建同名项时不会继承旧引用，按需从「稿内引用」补齐。普通旧稿不会因为打开编辑器而自动分配标识。

## 旧稿怎么保存

- `@meta hidden` 与 `@meta hiden` 读入同一字段。明确写出的零优先级、空条件和布尔假值需要保留。条件或效果里的重复键、非有限数、超出网页安全整数范围的值，以及超出 Unity 有符号 32 位范围的优先级会阻止结构化改写。
- 编辑器携带版本保存时，若改动可逐句定位，服务端按原文坐标更新单行对白。只有重新解析的结果与编辑稿一致才沿用原稿排版。重复台词按正文出现次序核对，跳过构思。结构修改、多行改写或无法可靠定位时沿用完整序列化。冲突比较使用实际保存的原文。
- 结构化编辑会跳过可单独定位的未知扩展、旧演出或异常指令。在保存状态旁悬停或点击提示可查看行号。按版本保存时把跳过的原行放回正文旁。结构损坏导致无法定位或安全还原时，保存仍会报错并保留原稿。已有稿件的版本不匹配时先核对版本。发布检查会列出兼容导入时忽略的旧演出行，网页专用演出使用 `@show`。不要将旧的 `@progress` 当成合法 `@act` 动作。

## 复查入口

| 检查 | 样本和证据 |
|---|---|
| 编辑往返与扩展保留 | [Python 解析与保存](../../server/test/story_context/test_arc_compatibility.py)、[前端解析](../../client/src/services/__tests__/arcParser.spec.ts)、[并发保存](../../client/src/components/stores/__tests__/sceneStore.concurrency.spec.ts) |
| 发布与位置诊断 | [坏稿保留上次数据库、双目标读回](../../server/test/story_context/test_runtime_validation.py)、[旧演出过滤与动作绑定](../../server/test/story_context/test_unity_runtime_export.py) |
| 网页真实播放组件 | [显式跳转和分支恢复](../../client/src/views/Player/__tests__/PlayerDesktop.presentation.spec.ts)、[示例路线](../../client/src/views/Player/__tests__/FogHarbor.spec.ts) |
| 效果结算 | [变量试算与退出次数](../../server/test/story_context/test_route_sandbox.py)、[Unity SDK 播放模式验收](../../presenter/UnitySDK/Examples/RuntimeChecks/README.md) |
| 可移植交付 | [离线检查与错误样本](../../server/test/story_context/test_game_package.py)、[Unity 验证器](../../presenter/Portable/Unity/Editor/FogHarborVerification.cs)、[Godot 验证器](../../presenter/Portable/Godot/verify.gd) |

引擎批处理实测覆盖可移植样例的四条路线和同名选项失败样例。原有 Unity SDK 另用站台剧本核对实际 SQLite 加载、按钮、结算与绑定。关闭同名回退后仍调用未绑定方法的偏差已修复。发行构建、游戏插件以及实际灯光和镜头仍需在目标游戏中核验。
