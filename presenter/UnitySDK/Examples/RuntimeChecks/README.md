# 在 Unity 中验证 SQLite 剧情结算

这份检查使用[站台剧本](settlement.arc)，从 SparkArc 的 Unity 导出服务生成独立的 `settlement.db`。编辑器在空场景进入播放模式，加载数据库、触发真实动作并点击选项按钮。验证工程不需要角色头像、字体或额外的场景资源。

## 准备

1. 新建独立的 Unity 验证工程，按 [SDK 接入指南](../../README.md)配置依赖并复制当前 `Scripts`。关闭验证工程的编辑器。
2. 将本目录的 `SparkArcSettlementCheck.cs` 放到工程 `Assets` 下，避开 `Editor` 目录。文件通过 `UNITY_EDITOR` 限定在编辑器内编译，运行入口仅接受批处理。
3. 在仓库根目录使用已安装服务端依赖的 Python 和本机 Unity 编辑器执行下列命令。把占位符替换为绝对路径。生成器使用临时目录，不读取已有作品，拒绝覆盖同名文件。重复运行可复用同一数据库。若更改剧本或导出逻辑，使用新验证工程或先移走旧的测试库。

```text
python -I scripts/build_unity_check.py "<验证工程>/Assets/StreamingAssets/settlement.db"
"<Unity编辑器>" -batchmode -nographics -projectPath "<验证工程>" -logFile "<日志文件>" -executeMethod SparkArc.Unity.Checks.SparkArcSettlementCheck.Run
```

不要传入 `-quit`，检查需要等待播放模式和多帧输入。自动化执行时给编辑器进程设置超时。成功要求进程退出码为 0，日志同时包含 `SparkArc SDK 验收通过`。出现失败时，从日志中的异常定位对应阶段。

## 核对结果

| 输入 | 应观察到的结果 |
|---|---|
| 进站 → 出示 | 按 gate、green、platform 返回两级父分支。站台结束时车票只加一张，重复进入受 once 条件拦截 |
| 走侧门 | 按 side、train 播放。车厢入口可读到站台已完成且车票为一，跳过站台剩余对白 |
| 取消后再次结束 | 不增加车票、不写完成标记、没有残留的继续输入 |
| 侧门指向缺失站点 | 只在内存中替换目标。来源场景结算一次，产生一次错误和一次结束，游戏不会回到父分支 |
| 同名未绑定方法 | 关闭 `fallbackToActName` 时拒绝，开启时调用一次。已绑定的 cue 始终映射到 RecordCue |

游戏可将触屏或手柄的继续按钮绑定到 `DialogueUI.ContinueDialogue()`。仅当当前文本显示完毕且正在等待输入时返回 true，不代替选择按钮。动作回退默认仍开启，要求全部显式绑定的游戏请关闭回退。
