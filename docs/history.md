# 西丽小灵通的开发沿革

[项目首页](../README.md) · [系统架构](architecture.md) · [提交记录](https://github.com/zhaoqda/agentic-rag-demo/commits/main/)

早期文档助手从用户上传的文件中寻找答案。搬到西丽后，我们发现，最需要帮助的同学往往还不知道该找哪份文件。另一类错误更隐蔽。引用的确来自学校，内容却只适用于龙岗。于是，项目的重点转向维护一份公共指南，并判断每条证据究竟能说明什么。

## 从真实问题到工程改动

| 观察 | 改动与代码记录 |
| --- | --- |
| 第一次检索可能只找到办理流程的一半 | 保留固定检索作对照，引入[证据判断、补检与停止条件](https://github.com/zhaoqda/agentic-rag-demo/commit/34c1448)。 |
| 新住户手里没有完整的通知 | [校园入口](https://github.com/zhaoqda/agentic-rag-demo/commit/db1e213)直接读取整理过的资料。后续用[双语 FAQ](https://github.com/zhaoqda/agentic-rag-demo/commit/dc5e9da)关联同一批原文。 |
| 校区和时效限制容易在回答中丢失 | 将判断规则抽取到 [Skill](https://github.com/zhaoqda/agentic-rag-demo/commit/14bcfa0)。[只读 MCP 服务](https://github.com/zhaoqda/agentic-rag-demo/commit/eb17569)让外部助手也能按编号读取指南。 |
| 校外场所经常超出指南覆盖范围 | 加入[按需联网补检](https://github.com/zhaoqda/agentic-rag-demo/commit/9f57d88)，保留网页来源，区分校内规定和校外选择。 |
| 相同地点可能有多个时刻表版本 | [按字段核对资料](https://github.com/zhaoqda/agentic-rag-demo/commit/53dfa5c)，把有差异的值、来源与核对日期并列展示。 |
| 查一顿饭或一班车也要反复打字 | [六个速查入口和行程规划](https://github.com/zhaoqda/agentic-rag-demo/commit/3ba9abb)直接使用指南，减少对模型服务的依赖。 |
| 一项无法证实的附加价格可能导致整条推荐被拦截 | [尝试保留有依据的部分](https://github.com/zhaoqda/agentic-rag-demo/commit/1f1a072)，删去无依据的附加信息后重新检查。 |
| 同一种问法反复漏检 | [用自愿分享的分类统计触发回归测试](https://github.com/zhaoqda/agentic-rag-demo/commit/f309c93)，在有限范围内启用或回退经过审核的问法。 |
| 生成和复核可能重复同一个错误 | [分开配置主答与复核模型](https://github.com/zhaoqda/agentic-rag-demo/commit/498815f)，再用[相同证据和固定草稿](xili48.md)分别评估两项任务。 |

## 一次排查是怎么做的

一位同学问「哪里能健身？」。当时的线上回答给出了很远的校外场馆，反而没有说清宿舍楼下的选择。队员提供了原始问题、现场观察和页面截图。排查时，Coding Agent 对照实际部署分支、指南文件和检索结果，发现线上仍在使用三条示例资料。

团队核对楼栋和信息来源后，[这次改动](https://github.com/zhaoqda/agentic-rag-demo/commit/46e1489)导入了整理好的条目，调整了标题和常见问法的检索权重，并减少证据充分时的模型请求。复测时，先检查是否命中 `XC-SPORT-001`，再比对回答、引文和是否需要联网。

同一问题在两次现场测试中分别耗时 72.6 秒和 6.2 秒。期间资料、检索、模型和请求次数同时发生变化，单次记录无法说明某一项改动的独立收益。后来的[模型对比](xili48.md)把证据固定下来，单独测量生成和复核。

## 历史版本

早期的[通用文档问答原型](../app.py)仍可独立运行。[课程阶段记录](course-project.md)和[旧版完整说明](https://github.com/zhaoqda/agentic-rag-demo/blob/f73b49bc3745142c652ee4b5c68054f73bca9fa5/README.md)保留了当时的使用场景和迭代过程。当前部署请参考[配置文档](architecture.md)。
