# 续写和审稿

作者要检查改名对改编的影响时，先确认允许查看对应改编。仅获节选或有限视角授权时不要扩大阅读范围。用 search_manuscripts 的小说命中调用 inspect_novel_impact，沿用 unit_id、body_digest、offset，length 取 matched 的 Unicode 码点数。统一 MCP 在两者前加 control_。按选项、对白行与锁定状态列出需核对的内容，说明无法核实的来源。仅字面重叠不能证明游戏工程需要改名。

如果收到截止参数，使用 work.search --scope novel --before 或对应的 search_manuscripts 检索，每页沿用 before。没有工具时说明无法检索。作者提供 excerpts 时只核对其中的节选，标出缺页、缺句和不确定之处。不得转而直接读项目文件猜后文。

从作者指定的阅读边界向前查人物最近出场、未兑现承诺、尚未解释的物件。对每个会影响本章的事实，记下章节、原句和当时在场的人。区别人物听说、亲眼目睹、作者设定与读者推断。倒叙中同时核对事件时间与揭密顺序。

同名人物先核关系与地点。缺乏明确依据时保留疑问，避免把后文揭示的真相写进当前视角。检查一章结束后人物的选择、损失或可用信息改变了什么。保留作者刻意使用的方言、断句和不可靠叙述。

交付改稿时分别给出本章建议、可能受影响的后文与未查范围。作者没有要求改编时不增加选项或游戏标记。

多处命中可用 work impacts --project 示例 --input 选段引用.json --json 或 control_inspect_novel_impacts(project_name, passages) 一次核对 1 至 50 个选段引用。结果按数组位置对应。遇到 unavailable、invalid 或 changed 不猜测关联。按稿件统计 unchecked，避免同章重复计数；按 excerpt 统计改编数。检索还有下一页或存在跳过稿件时，不能声称覆盖全书。

作者从核对页复制委托时，passages 与 baseline 按位置一一对应。仅将 passages 交给批量工具，原生导演使用 inspect_novel_impacts(input=passages)。核对各位置关联的 excerpt 与 version 是否仍一致。缺失、新增和版本变化都应提醒核对，不按旧版给出改写结论。scope 是范围说明，未选位置不在委托内。
