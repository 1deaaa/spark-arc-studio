# 稿件改名与中断恢复

## 作者操作

文件树选中稿件或分卷后打开改名。正在编辑的稿件会先尝试保存，存在冲突时先比较草稿。改名保留扩展名、排序和原有命名元数据，不重写剧本里的场景名称或跨稿引用。改名后旧位置的手工标注需要在“查前文 → 我的标注 → 编辑 → 重新定位”里重新选句。

出现“改名中断”时，先保留当前草稿。点“核对并恢复”后，系统按实际文件身份和顺序清单检查结果。

- 所有目标都已就位，且配套顺序清单已提交，保留新名。
- 操作尚未完成且清单仍为原版，先把已改名文件移回各自暂存位，再还原所有原名。恢复进程再次中断时，可重新核对。
- 出现同名新稿、文件内容变化、项目重建或清单冲突时，停止自动搬移。先暂停相关写入并备份完整用户数据卷，再核对存储、路径及权限。不要删除隐藏的 `.rename*` 暂存项。

恢复后重新打开稿件，检查正文、资源引用和顺序。恢复动作不会提交本地草稿。关闭弹窗后，重新加载文件树可再次打开待恢复提示。

## 升级与接口

前后端应配套更新。`POST /api/file-operations/rename` 要求登录作者、`projectName`、`type`（story 或 folder）、同级展示路径 `oldPath` 与 `newPath`、`expectedRevision`、32 位小写十六进制 `requestId`。旧路径字段可用 sourcePath 或 path，新路径可用 targetPath。缺少版本或请求号时返回 422。目录版本来自文件树，正文版本来自内容读取或最近一次保存。客户端采用回执中的 filename 和 revision，禁止靠新标题猜测真实保存位置。

相同请求号和参数重发返回原结果。已记录改名意图、尚未写完回执时，重发只核验目标身份，条件不符时需刷新后以新请求号重新操作。同一请求号更换参数返回 409。稿件本身的改名不会授权外部客户端直写文件。

受管项目的改名日志置于用户数据卷的 `.recovery/rename`，回执在作者个人状态目录的 `.sparkarc/renames`。备份须保留这两处、正文目录及项目的 `stories_order.json`。文件树返回 409 和 rename_pending 时，仅由登录作者确认后向 `POST /api/story-files/{project}/recover/{receipt}` 传入本次 recovery.id。成功后读回文件树。恢复点依赖文件系统对象身份，跨卷复制后的数据应人工核对。离线任意目录的批量改名仅有进程内异常回滚。

## 验证

在 server 目录使用项目解释器运行 `-m pytest test/story_context/test_rename_endpoint.py test/story_context/test_rename_recovery.py test/story_context/test_story_file_reordering.py`。在 client 目录运行 `npm test -- fileStore.rename RenameRecovery`。测试在临时目录或模拟服务中运行，包含独立解释器强退，不操作生产数据。

## 版本管理中的运行库恢复

「恢复运行版本」只替换 Web 播放用的 `stories.db` 和该快照随附的演出清单、演出资产目录。旧快照没有演出目录时，保留本机现有资源。稿件目录、编辑器缓冲和项目级行为配置不会随之倒退。请重新打开播放器核对。下次从项目导出时会根据原稿重建运行库。恢复原稿请使用正文版本比较或改稿记录的逆向提案。

1. 登录后先读 `GET /api/versions/{version_id}/restore-plan`。返回值中的 presentation 表示是否包含演出资源，before 和 after 是范围内文件或目录的内容摘要。空值表示该项不存在。
2. 确认后以 `{"token":"预览返回的 token"}` 提交到 `POST /api/versions/{version_id}/restore`。旧客户端的空请求会返回 422，需更新后重新预览。执行前重新检查用户、项目实例、版本及文件；冲突返回 409。重发上次成功的同一确认返回原操作编号。撤销后原确认过期。
3. `GET /api/versions/{project_name}/restore-point` 返回最近一次恢复的编号和阶段，没有可用记录时返回 null。状态 installing 或 undoing 表示中断，版本管理器提供「回到恢复前」。确认后调用 `POST /api/versions/{project_name}/restore-point/{operation}/undo`。有后续编辑时先保留现状并手动核对，避免覆盖。
4. 运行库或资产较大时需要额外暂存空间。将用户私有目录下的 `.sparkarc/restore` 一并备份，其中保存项目实例对应的恢复记录与旧文件。界面支持回到最近一次操作前，较早记录保留在私有目录。切勿在中断时清理目录或手动删除 SQLite 事务文件。项目写入锁约束应用内导出、资源写入和恢复，外部直接打开数据库的工具需先停止写入。

演出资源和数据库逐项替换。读者端在切换期间需要重新加载。服务端遇到异常会尝试回退，意外断电后可按记录核对。生产环境仍需独立备份。
