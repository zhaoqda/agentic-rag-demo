<p align="center">
  <a href="https://xili-xiaolingtong.streamlit.app/"><img src="assets/xili-radio.svg" width="84" alt="西丽小灵通"></a>
</p>

<h1 align="center">西丽小灵通 · Xili Help Desk</h1>

<p align="center"><strong>A Self-Evolving Adaptive Agentic RAG System for Xili Campus</strong></p>

<p align="center"><strong>西丽虽远，答案很近。</strong><br>
香港中文大学（深圳）西丽校区学生共建的双语生活指南</p>

<p align="center">
  <a href="https://xili-xiaolingtong.streamlit.app/"><strong>打开校园问答</strong></a> ·
  <a href="https://zhaoqda.github.io/agentic-rag-demo/">添加到手机主屏幕</a> ·
  <a href="#课程项目导航">课程导航</a> ·
  <a href="README.en.md">English</a>
</p>

<p align="center">
  <a href="https://github.com/zhaoqda/agentic-rag-demo/actions/workflows/tests.yml"><img src="https://github.com/zhaoqda/agentic-rag-demo/actions/workflows/tests.yml/badge.svg?branch=main" alt="主分支测试状态"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-64418b" alt="MIT License"></a>
</p>

**住在 7C，外卖和快递在同一个地方取吗？**

按[外卖柜](campus/guide.html#L491)和[快递收件点](campus/guide.html#L704)两条记录，西区取外卖去 **7B**，取快递去 **7C**。楼号只差一个字母，走错一趟，饭就凉了。

我们是第一批入住西丽的学生。刚搬来时，一个问题的答案常散落在几份通知和几百条群消息里。我们把校方资料和住户的实地记录整理成一份能直接提问的指南。无需上传文件，展开来源就能读到原文。

## 课程项目导航

编号与第 14 组提交包的目录一致。解压后打开 `00_START_HERE.html` 可查看全部九项材料。

| 编号 | 材料 | 入口 |
| --- | --- | --- |
| 01 | 最终产品 | [打开中英文问答](https://xili-xiaolingtong-main.streamlit.app/) · [示例问题](#在西丽生活) |
| 04 | 项目源码 | [本地运行](#本地运行) · [程序入口](xili_app.py) · [系统架构](docs/architecture.md) · [检索排序](campus_ranking.py) · [事实核验](claim_checks.py) |
| 07 | 编程智能体扩展 | [校园 Skill](.agents/skills/campus-help-desk/SKILL.md) · [MCP 配置](.mcp.json) · [只读服务](campus_mcp.py) |
| 09 | 支撑材料 | [实验评估](#如何评估回答质量) · [模型对比](docs/xili48.md) · [模型回答记录](evaluation/xili48-results.jsonl) |

其余材料放在提交包中，包括 **02** 演示稿、**03** 最终报告、**05** 开发提示词、**06** 智能体日志和 **08** 反馈与修订。

## 在西丽生活

| 你想知道 | 从这里开始 |
| --- | --- |
| 明早九点去龙岗上课，来得及吃早餐吗？ | 在「规划行程」按到达时间倒推用餐、步行和乘车安排，可导出日历。 |
| 现在还能去哪儿吃饭？ | 「食堂饭点」按深圳时间显示供餐时段，档口推荐会注明住户经验。 |
| 7B 和 3 栋的健身房几点关门？ | 「健身房」按楼栋查时段。遇到不同版本，可对照原始记录。 |
| Where can I study late at night? | 右上角切换 **EN**，用英文提问。中文原文会保留，方便核对地点和条件。 |

[网页版](https://xili-xiaolingtong.streamlit.app/)提供模型问答。[主分支预览](https://xili-xiaolingtong-main.streamlit.app/)跟随 `main` 更新，可直接查阅指南。可用模型与联网状态见各站输入框下方。两站均为学生维护，临时调整和余座请以最新通知及预约系统为准。

[知识库](#校园资料如何进入系统) · [问答链路](#从提问到回答) · [自适应检索](#每个问题值得查几次) · [自迭代](#一次反馈如何改变下一次检索) · [开发沿革](#从两个原型到西丽小灵通) · [评测](#如何评估回答质量) · [本地运行](#本地运行)

## 校园资料如何进入系统

一份校车通知里有去程、回程、工作日和周末四种情况。单独截出一个时间，读者就无法判断它对应哪一班车。我们把每个主题的**正文、出处、核对日期和例外条件**放在同一条记录里，给它一个稳定编号。引用可以一直追溯到这条记录。

```mermaid
flowchart TD
    A["校方通知与附件"] --> C["维护者核对地点、日期和原文"]
    B["住户实地记录"] --> C
    C --> D["HTML 指南与补充文件"]
    D --> E["按条目编号组装资料"]
    E --> F["同一字段的不同版本并列保留"]
    E --> G["双语 FAQ 绑定原文版本"]
    E --> H["只读 MCP 查询"]
    F --> I["校园检索与问答"]
    G --> I
```

- [基础指南](campus/guide.html)保存完整条目。[补充文件](campus/sources/)按条目编号和字段关联不同来源。只有明确标记为同一事项的字段才会自动比较。
- [双语 FAQ](campus/faq.json)引用原文编号。原文发生变化，旧摘要就会失效，维护者需重新核对中英文内容。
- 网页和[只读 MCP 服务](campus_mcp.py)都调用 [assemble](campus_sources.py) 读取已发布的资料。其他助手可以先用 `search_campus` 搜索，再用 `get_campus_entry` 取完整原文。网页本身不需要启动 MCP 服务。

## 从提问到回答

**“周末从 6D 坐车去龙岗，几点上车？”**

这个问题可以说明为什么我们把检索和证据判断分开。用仓库里的指南做一次本地关键词检索，第一条是 `LG-01`，第二条才是[周末时刻表 XC-SHUTTLE-003](campus/guide.html#L153)。即使找对了时刻表，仍有三个容易混淆的时间。

| 指南中的记录 | 它能说明什么 |
| --- | --- |
| 09:30 | 3、4 栋的始发时间。学生问的是中途站 6D。 |
| 09:35 | [旧版时刻表](campus/sources/earlier-shuttle.json)记录的 6D 预计到站时间。 |
| 10:20 | [校方附件](campus/sources/official.json)列出的 6D 预计到站时间。指南也标出了该时刻可能异常。 |

因此，回答应该指出两个版本的差异，提醒学生到预约页确认。把任何一个数字直接写成「保证能在 6D 上车的时间」都会误导读者。这里展示的是资料核对示例，出行请查当日安排。

### 先决定走哪条路径

```mermaid
flowchart TD
    A["中文或英文提问"] --> B{"缺少必要的地点或条件？"}
    B -->|"能识别出歧义"| C["请用户补充条件"]
    C --> A
    B -->|"条件明确"| D{"匹配有效的 FAQ 或预审问法？"}
    D -->|"版本、时效和范围检查通过"| E["直接展示对应指南和出处"]
    D -->|"需要继续查证"| F{"允许且已配置模型？"}
    F -->|"否"| G["仅检索指南原文"]
    F -->|"是"| H["补全追问上下文，准备检索词"]
    H --> I["进入检索和证据判断"]
```

[入口代码](app.py)先检查原有 FAQ，再检查已启用的同义问法。涉及相关来源冲突或资料过期时跳过快捷回答。模型可用时，用电等安全类问题也会进入进一步核查。英文模式优先使用配对的中文检索词，必要时翻译问题，最终保留原文摘句。

### Agent 在什么情况下会继续查

默认按完整条目做 BM25 关键词检索。复合问题会保留整句，另按最多三个识别出的主题补查。[排序模块](campus_ranking.py)结合标题、校区、来源和核对日期，默认向模型提供最多六条候选。可选的混合检索会将关键词和向量结果按排名融合。排序靠前只表示值得先读。

```mermaid
flowchart TD
    A["内置指南首次检索"] --> B["候选去重，合并各轮证据"]
    B --> C{"Agent 判断所需条件是否齐全"}
    C -->|"search"| D["换词查校内资料"]
    C -->|"web_search"| E["检查公开检索词，再查 Tavily"]
    D --> B
    E --> B
    C -->|"stop 或无法继续"| F["说明缺口，保留候选原文"]
    C -->|"answer"| G["生成逐条带引文的草稿"]
    G --> H{"原文校验与复核是否通过？"}
    H -->|"通过"| I["展示结论、来源与检索过程"]
    H -->|"有可修正的问题"| J["在剩余次数内依原文修正"]
    J --> H
    H -->|"仍无法核实"| K["不展示存疑结论"]
```

[校园问答 Skill](.agents/skills/campus-help-desk/SKILL.md)分别向证据判断和回答生成提供规则。[执行逻辑](rag_core.py)检查动作、重复查询和剩余次数。[联网模块](web_search.py)筛查检索词并去除重复网页。校外场馆的官网可以说明自身服务，无法证明校内规定。

例如「西丽校区及附近的健身房有哪些？」在本地已经能找到校内、周边商业场馆和公共体育中心三类记录。单凭「附近」两个字就联网会浪费一次请求。如果追问某家场馆最新的营业安排，已有证据不足时，Agent 才有理由继续查。

## 每个问题值得查几次

**Adaptive** 指程序会按问题类型分配不同的尝试次数。规则按下表从上到下匹配，首次本地检索另算。实际调用可以提前结束，未启用的服务不会被调用。

| [问题类型](campus_policy.py) | 校内补检上限 | 联网上限 | 修正预算 |
| --- | ---: | ---: | ---: |
| 用电、安全等高敏感事项 | 3 | 1 | 2 |
| 周边、比较、时效或价格 | 3 | 3 | 2 |
| 含多个疑问条件 | 3 | 2 | 2 |
| 常规问题 | 2 | 1 | 1 |

### 生成、校验和复核各做什么

1. **主答模型**在证据充分时生成最多四条要点，每条包含结论 `text`、候选编号 `source_id` 和连续原文 `quote`。默认腾讯云配置中，日常版使用 DeepSeek V4.1 Flash，深思版使用 Kimi K3.1 Pro Highspeed。
2. **程序校验**检查[编号与摘句](grounding.py)，再核对[楼栋、时间、金额和功率等明确事实](claim_checks.py)。问「食堂有什么好吃的」时，如果一道菜有依据但附带的价格没有，系统会尝试去掉价格并重查。若用户问的就是价格，删掉金额无法回答问题。
3. **独立复核**在默认腾讯云配置下使用 HY4 Flash，逐条检查证据与条件的对应关系。比如一段话里同时出现始发站和中途站的时间，两个数字都能通过字面校验，仍有可能用反。带有效依据的异议可触发修正，改后的草稿需要重新核验。[模型配置](model_services.py) · [复核实现](answer_checks.py)

## 一次反馈如何改变下一次检索

**Self-Evolving** 的范围限定在经过审核的问法与检索改进。以「饭堂吃啥比较值」为例，指南里已有档口和住户推荐。若系统反复没找到它们，值得测试的是这句口语能否稳定命中已有资料。

```mermaid
flowchart TD
    A["评价一条回答"] --> B{"主动匿名分享？"}
    B -->|"否"| C["仅保留在本次会话"]
    B -->|"是"| D["按主题、版本和可能原因累计计数"]
    D --> E{"符合预审问法的测试条件？"}
    E -->|"否"| F["保留统计，资料缺口交人工核查"]
    E -->|"是"| G["检查来源、双语 FAQ 和检索回归"]
    G -->|"验证失败或覆盖未提高"| H["保留原检索方式"]
    G -->|"通过且覆盖提高"| I["启用该版本的同义问法"]
    I --> J{"资料变化或负反馈达到阈值？"}
    J -->|"是"| K["停用旧映射，恢复常规检索"]
    J -->|"否"| I
```

- **触发**　目前有七组预审问法。同一版本、同一组需要至少三次符合条件的漏检、生成偏差或核验拦截信号，且没有过期信号。统计不包含对话原文，三次反馈也不能认定来自三位不同用户。
- **验证**　系统核对来源冲突和时效，回放 58 个检索样例、80 个中英文 FAQ 匹配，再对候选组的五种问法分别检查两种语言。只有证据覆盖改善且其他检查通过才会启用。
- **回退**　新问法在 30 天内至少有三次负反馈，且占该阶段反馈的一半或以上时，系统停用这个版本。来源变更也会让旧映射失效。
- **事实更新**　[定时巡检](.github/workflows/maintenance.yml)和[维护工具](maintenance.py)帮助发现公告变化、冲突和缺口。维护者核对原文、校区和生效日期后再发布。用户投票不会改写校车时刻、生成新政策或训练模型。

[本地模拟](evaluation/evolution_replay.py)中，食堂组的五种问法从 0/5 提升到 5/5，随后三次负反馈使新映射回退。同一轮测试里，地铁组原本就是 5/5，健身组有记录冲突，因此两组都没有启用。这里测的是固定样例的证据覆盖，使用临时数据库，没有线上用户参与。[维护与回退细节](docs/self-evolution.md)

## 从两个原型到西丽小灵通

我们最初有两个独立项目。文档问答助手从给定文件找依据，搜索 Agent 负责寻找外部信息。把两种思路放到校园场景后，多出了一道关键判断。**缺的是校园资料、公开信息，还是问题本身的条件？** 这决定了下一步要查指南、联网还是追问。

| 使用中暴露的问题 | 对应改动 |
| --- | --- |
| 新住户还没有拿到文件 | [内置指南](https://github.com/zhaoqda/agentic-rag-demo/commit/db1e213)和[双语问法](https://github.com/zhaoqda/agentic-rag-demo/commit/dc5e9da)让学生直接提问。 |
| 第一次检索没覆盖全部条件 | 从固定检索扩展到[判断后补查](https://github.com/zhaoqda/agentic-rag-demo/commit/34c1448)，再加入[联网搜索](https://github.com/zhaoqda/agentic-rag-demo/commit/9f57d88)。 |
| 同一地点的不同版本互相矛盾 | [字段级对照](https://github.com/zhaoqda/agentic-rag-demo/commit/53dfa5c)把每个值和出处放在一起。 |
| 高频问题每次都要等模型 | [六个速查入口和行程工具](https://github.com/zhaoqda/agentic-rag-demo/commit/3ba9abb)直接使用指南。 |
| 同类检索错误反复出现 | 增加[反馈回放和自动回退](https://github.com/zhaoqda/agentic-rag-demo/commit/f309c93)，并[分开主答与复核](https://github.com/zhaoqda/agentic-rag-demo/commit/498815f)。 |

**一次人机协作排查**　同学问「哪里能健身」，页面却推荐了很远的校外场馆。团队给出原始问题、截图和现场资料，Coding Agent 对照部署分支、HTML 和检索结果，发现线上只有三条旧示例。团队核实楼栋后，[导入完整条目并调整检索](https://github.com/zhaoqda/agentic-rag-demo/commit/46e1489)，再用原问题检查能否命中 `XC-SPORT-001`、引文是否匹配、是否仍需联网。这次排查也让我们把「有没有查到」和「查到后答得对不对」拆成两项评测。

[架构与部署](docs/architecture.md) · [开发沿革与历史版本](docs/history.md) · [提交记录](https://github.com/zhaoqda/agentic-rag-demo/commits/main/)

## 如何评估回答质量

我们分开测量资料检索、回答生成和复核。三个环节用的样本和判断标准不同。

| 测试 | 观察结果 |
| --- | --- |
| 20 个需要多条指南的复合问题 | 前 3 条包含全部所需证据的有 13 题，扩大到前 6 条后有 17 题。 |
| 5 个模型各回答 48 题，固定证据 | 在 40 道可回答题中，DeepSeek V4.1 Flash 首次输出有 34 道通过程序校验和语义评阅。 |
| 独立复核 48 份固定草稿 | HY4 Flash 接受了 24 份正确草稿，识别出 24 份错误草稿中的 23 份，另一次返回格式无效。 |

这些是开发集上的分项结果，不能推算线上准确率。测试也暴露了两类问题。用户自己提供的时间可能被误当成需要引文证明的时刻，补查新资料时也可能挤掉已经找到的依据。[查看题目、原始输出、评分方式和复现命令](docs/xili48.md)。

### 复现本页示例

按下方说明安装依赖后，在仓库根目录运行。这四项检查无需模型或联网额度。

```bash
python -m evaluation.guide_health
python -m evaluation.xili_multi
python -m evaluation.xili48_report
python -m evaluation.evolution_replay
```

<details>
<summary>展开查看三个中文问题的本地检索代码</summary>

下方只运行首轮关键词检索，方便检查排序。它不会生成回答或向外部服务发送问题。

```python
from campus_sources import assemble
from documents import read_document
from rag_core import retrieve_document

guide, checks = assemble()
document = read_document(guide, "guide.html")
for question in (
    "住在 7C，外卖和快递在同一个地方取吗？",
    "周末从 6D 坐车去龙岗，几点上车？",
    "西丽校区及附近的健身房有哪些？",
):
    hits = retrieve_document(document, question, source_limit=6)
    print(question, [hit.locations[0] for hit in hits])
```

</details>

## 本地运行

推荐 Python 3.13。在 macOS 或 Linux 终端运行以下命令。Windows PowerShell 请将激活命令替换为 `.venv\Scripts\Activate.ps1`。

```bash
git clone https://github.com/zhaoqda/agentic-rag-demo.git
cd agentic-rag-demo
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run xili_app.py
```

无需 API 密钥即可使用速查、指南检索和行程规划。要启用模型、联网补检或共享反馈存储，请参考[配置说明](docs/architecture.md)和[环境变量示例](.env.example)。

**隐私提醒**　模型模式可能向服务商发送问题、相关指南片段和最近对话。启用联网后，公开检索词可能发送至 Tavily。请勿输入学号、手机号、房间号或私人聊天记录。只想查原文时，选择「仅查指南原文」。

## 参与项目

[提交指南更正或报告问题](https://github.com/zhaoqda/agentic-rag-demo/issues/new) · [反馈时请勿包含个人信息](CONTRIBUTING.md)

- **纠正一条信息**　可在回答下方评价，或按[贡献指南](CONTRIBUTING.md)提供公开出处、适用范围和日期。
- **接入自己的助手**　[只读 MCP 服务](campus_mcp.py)支持按关键词搜索、按编号读取原文。[校园问答 Skill](.agents/skills/campus-help-desk/SKILL.md)定义证据判断与回答规则。
- **了解项目**　[手机与速查指南](docs/xili-next.md) · [产品使用说明](docs/campus-assistant.md) · [知识库](campus/guide.html) · [双语 FAQ](campus/faq.json) · [测试工作流](.github/workflows/tests.yml)

本项目由学生独立维护，未经学校官方背书。代码采用 [MIT 许可](LICENSE)。[校徽及校名](https://www.cuhk.edu.cn/sites/default/files/zh-hans_logo.png)归原权利人所有。字体许可见 [Noto Serif SC](assets/campus-title-OFL.txt)、[DM Serif Display](assets/dm-serif-display-OFL.txt) 和[Ma Shan Zheng](assets/wordmark-OFL.txt)。
