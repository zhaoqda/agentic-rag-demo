<a href="https://xili-xiaolingtong.streamlit.app/"><img src="assets/xili-radio.svg" width="88" height="88" alt="打开西丽小灵通"></a>

# 西丽小灵通 · Xili Help Desk

**Self-Evolving Agentic RAG System** — 香港中文大学（深圳）西丽校区学生共建的校园生活问答助手。

> 西丽虽远，答案很近。Life at Xili, one question away.

## 西丽速查与双语问答

支持校车、食堂、取件取餐、自习、健身和 40 条双语常见问题。速查直接读取内置资料。问答框可切换到「仅查指南原文」，没有模型密钥也能用。点击查看[使用方法、知识库维护和实测数据](docs/xili-next.md)。

[六项新能力与测试方法](docs/campus-assistant.md) · 试试问“明早九点去龙岗上课，想先吃早餐”，或打开「读公告」对照新旧通知。

下方链接指向当前发布版，可能与 main 不同。试用最新源码请运行 `python -m streamlit run xili_app.py`。

## 回答准确性与评测

[检索、复核与评测说明](docs/campus-accuracy-phase1.md) · 校园模式默认取最多 6 条候选，按问题主题、校区和来源重排。高级设置可选混合检索。模型复核默认开启，每条结论必须能找到对应摘句，复核仍可能误判。

在回答下方选择「评价这条回答」。错误、过期和不完整的评价会进入侧栏「知识库维护」，仅在本次会话中可见。导出评价默认不带问答原文。用户评价不直接改写指南。

### 自迭代维护

[运行说明、实测方法与回滚](docs/self-evolution.md) · 另点「匿名分享这条反馈」可贡献分类计数。系统按来源和日期调整排序，定位常见错误，测试预审问法，保存回归样本，并按反馈回退。侧栏「共建动态」展示匿名趋势。[定时巡检](https://github.com/zhaoqda/agentic-rag-demo/actions/workflows/maintenance.yml)汇总来源变化供团队复查，不自动修改校园政策。

## 使用入口

| 想做什么 | 打开链接 |
| --- | --- |
| 在电脑或手机浏览器提问 | [打开西丽小灵通网页版](https://xili-xiaolingtong.streamlit.app/) |
| 从手机入口直接进入对话 | [直接进入校园问答](https://zhaoqda.github.io/agentic-rag-demo/?open=1) |
| 把小灵通添加到 iPhone 主屏幕 | [用 Safari 打开安装页](https://zhaoqda.github.io/agentic-rag-demo/) |

也可以用 iPhone 扫下方二维码，在 Safari 中选择「分享 → 添加到主屏幕」。

<a href="https://zhaoqda.github.io/agentic-rag-demo/"><img src="assets/xili-mobile-qr.svg" width="144" height="144" alt="扫码打开西丽小灵通"></a>

[校园知识库](campus/guide.html) · [开发提交记录](https://github.com/zhaoqda/agentic-rag-demo/commits/main/) · [课程项目说明](docs/course-project.md)

[问答与补检代码](rag_core.py) · [多文档核对](campus_sources.py) · [知识库维护](maintenance.py) · [Skill](.agents/skills/campus-help-desk/SKILL.md) · [MCP](campus_mcp.py)

## 1. 项目背景与目标

我们是西丽校区首批住户的一部分。入住初期，报修、食堂、校车、健身房、打印、快递等信息散落在学校通知、物业文件、群聊和住户经验中。后来入住的同学也可能重复遇到相同的问题。我们希望把已经核实的信息沉淀为一个可以长期维护的知识库，让大家直接用自然语言查询。

课程要求使用 Coding Agent 协作开发，并在期末展示中说明项目如何逐步完善。因此我们在已有文档问答原型基础上，通过多轮需求讨论、代码生成、实际体验、失败定位与回归测试，逐步开发出校园场景的 Agentic RAG 助手。课程展示后，我们计划继续深化为成熟的 AI 产品项目。

**版本说明**　主分支 `main` 已合入西丽小灵通的完整课程版本。线上应用仍从 `xili-campus` 分支的 `xili_app.py` 部署。通用文档问答可运行 `app.py`，也可以查看[合并前的完整原型及原有说明](https://github.com/zhaoqda/agentic-rag-demo/tree/d22d4bc434c7f9debaa4a0cca45e29c629c44fe2)。

## 2. 快速体验与当前功能

打开 [线上应用](https://xili-xiaolingtong.streamlit.app/) 后直接输入问题，右上角 **EN / 中文** 可切换语言。无需自行上传文件。

| 功能 | 当前实现 |
| --- | --- |
| 内置校园知识库 | v2.6 的 57 条结构化事实条目（原有 46 条 + 新增 11 条），另有三条历史背景与校外/龙岗参考、两条周边健身目录，共 62 条 |
| 自主证据判断 | 默认 Agentic RAG；支持固定检索作为课堂对照 |
| 内部检索 | BM25 按完整条目检索，同时提高标题和常见问法匹配权重；可切换本地语义检索 |
| 外部检索 | Tavily Search API；配置密钥后默认开启，由 Agent 判断何时需要 |
| 校园回答规则 | `campus-help-desk` Skill，实际加载到证据判断与回答阶段 |
| 可复用的查询工具 | 自研只读 Campus Knowledge MCP，支持搜索与按编号取原文 |
| 回答可信度 | 结构化 claims、程序核验原文摘句、集中来源列表；证据不足时提示无法确认 |
| 中英文交互 | 中文与英文界面、快捷问题、问答；英文问题可以检索同一中文知识库 |
| 在线部署 | Streamlit Community Cloud，支持 DeepSeek Flash 和 Kimi Pro |

### 多文档核对 / Cross-check sources

网页和 MCP 共同读取 [基础指南](campus/guide.html) 和 [补充文件](campus/sources/)。学生直接提问。答案引用带有多份记录的条目时，打开 **Cross-check sources** 可以对照来源、核对日期和各自的值。比如，周末校车在 6D 的预计时间有两个版本，需向预约系统确认。

- 在 `campus/sources/` 增加文字版 PDF、DOCX、UTF-8 TXT、Markdown 或带 `data-entry-id` 的 HTML 后，系统按段落或条目纳入检索。PDF 保留页码，扫描件需事先 OCR。HTML 条目编号必须唯一。
- 需要精确比对的字段按 [official.json](campus/sources/official.json) 的格式分别录入。文件中 `source` 为出处，`kind` 为 official、resident 或 previous，`checked` 为核对日期。每条事实用 `entry` 和 `field` 指定同一对象和条件，`value` 使用统一格式。
- 当前三个 JSON 文件是团队从现有指南中按出处整理的摘录。程序按字段比较，原始值不一致时提示复核。自由文本由问答模型随检索结果一起判断，系统只为已标注的字段生成确定性的差异提示。核对日期不等于生效日期。

### 知识维护 / Knowledge maintenance

侧栏按本会话的提问次数列出证据缺口和记录差异。系统合并大小写、空格和问号等差异，排除服务错误和缺少个人条件的请求。首次提问授权后，可以用当前选择的模型生成更新建议。

1. 选择任务。**Draft update** 先核对本地资料。若已开启联网，可填写可公开的检索词，允许维护 Agent 在需要时调用一次 Tavily。留空时只用本地证据。逐次预览开启或禁用模型时，不会从此面板发送请求。
2. 模型可暂缓更新或提出带摘句的草稿。程序检查每段引文，冲突任务还要覆盖不同记录。可编辑、驳回，或直接审核程序汇总的差异。
3. **Approve and retest** 在当前会话加入补充，按检索词重跑关键词检索，显示前三条是否包含新增记录。此操作检验召回，回答质量仍由团队复核。旧会话记录保留各自的引文。
4. 会话结束前用 **Download reviewed entries** 导出 HTML。团队复核来源、日期和私人信息后把文件合并到 `campus/sources/`，通过 GitHub 发布。相同编号应更新原条目。访客之间不共享问题、草稿或本地审核状态。

## 3. 技术架构

### 3.1 运行全链路

```mermaid
flowchart TD
    U["学生提问（中文 / English）"] --> F{"命中有效且无相关冲突的普通问答？"}
    F -->|"是"| R["分点回答 + 参考来源"]
    F -->|"否"| P["处理追问、语言转换与补检预算"]
    P --> L["检索内置校园知识库"]
    KB["校园指南 HTML · 62 条"] --> L
    L --> A{"Agent 判断证据覆盖"}
    S["campus-help-desk Skill"] -.-> A
    A -->|"本地证据不全"| Q["生成新的内部检索词"]
    Q --> L
    A -->|"需要公开外部信息"| W["Tavily 联网搜索"]
    W --> C["合并候选证据"]
    C --> A
    A -->|"证据充分"| G["生成结构化回答"]
    S -.-> G
    A -->|"证据不足 / 预算耗尽"| X["提示缺少可靠资料"]
    G --> V{"程序核验来源编号与摘句"}
    V -->|"默认开启"| H{"HY4 Flash 对照原文复核"}
    H -->|"通过"| R
    H -->|"有依据的异议且可修正"| G
    H -->|"未通过或预算耗尽"| X
    V -->|"通过且关闭复核"| R
    V -->|"未通过"| X
```

内部检索覆盖基础指南和已导入的补充文件。校园模式首次检索后按下表分配上限，候选证据默认最多六条，高级设置可缩至三条。程序会记录每轮的检索词、来源渠道、命中数量、新增证据及停止原因，避免无限循环。若证据充分，校园版允许模型在同一次证据判断中直接生成带摘句的回答，随后仍进行程序核验。必要时再单独调用回答模型。

#### 校园版按需检索和复核

| 问题 | 额外内部检索 | 额外联网检索 | 纠错复核上限 |
| --- | ---: | ---: | ---: |
| 已匹配且有效的普通 FAQ | 0 | 0 | 0 |
| 常规问答 | 2 | 1 | 1 |
| 多个询问点 | 3 | 2 | 2 |
| 周边、价格、时效等 | 3 | 3 | 2 |
| 用电等安全事项 | 3 | 1 | 2 |

[本地规则](campus_policy.py)根据独立问题分配上限，不额外调用分类模型。模型在每一步评估是否还缺证据。启用 Tavily 后，每次最多取五条网页摘要，跨轮去除重复链接、跟踪参数和重复正文。每次都检查公开检索词。关闭联网时不调用 Tavily。默认快速问答检查摘要版本、来源和 90 天核对期限。超过期限或存在相关冲突时退出直答。联网不可用时不会把网页缺失解读为校内服务不存在。

同一条目、同一字段按已生效校方通知、校方指南、住户记录排列。仅在确认通知已适用后，维护者才可将其标为 `official_notice`。同级冲突不自动选择，旧版仅供比较。核对日期不等于生效日期。模型和复核方都能看到冲突说明，引用仍只能来自编号原文。校外场所优先对应机构官网，普通网页不能覆盖校内规定。

默认 TokenHub 部署由所选模型主答，`hy4-flash` 替代原来的同模型复核。复核模型只接收复核请求。自定义服务列表保留同模型核对。若复核服务不可用，页面回退到指南原文，不把未经核对的草稿当作已通过。常规路径仍为一次证据判断兼生成、一次复核。实际耗时取决于检索轮数、重试和服务响应。检索过程展示主答及实际复核模型。

[五模型 48 题对照与 20 道跨主题检索测试](docs/xili48.md) · [首轮小样本记录](docs/model-comparison.md)

### 3.2 组件及设计目的

| 层 | 组件 | 作用 |
| --- | --- | --- |
| 用户界面 | Streamlit、`app.py`、`xili_app.py`、`assets/campus.css` | 校园主题、中英切换、对话、编号来源、检索过程 |
| 数据 | `campus/guide.html`、`campus/contributions.csv` | 基础指南与采集表，发布时合并 campus/sources/ 的增量资料 |
| 数据解析 | `campus_knowledge.py`、`documents.py` | 提取完整条目及图片说明，保留条目 ID 和原文 |
| 内部检索 | `retrieval.py`、`vector_retrieval.py` | BM25，以及可选的 BGE + Chroma 语义检索 |
| Agentic 决策 | `rag_core.py` | 追问补全、英文查询转换、内外部路由、证据合并、停止条件 |
| 行为规则 | `.agents/skills/campus-help-desk/SKILL.md` | 西丽优先、来源区分、未核实信息的处理、校园化语气 |
| 外部搜索 | `web_search.py` | 调用 Tavily，返回带网址和检索日期的网页摘要 |
| 模型接口 | `model_services.py` | HTTPS Chat Completions、模型参数适配、发送范围、调用记录 |
| 引用核验 | `grounding.py`、`answer_checks.py` | 检查 claims、source_id、原文摘句与可选的关键条件核对 |
| 会话与工具 | `conversation.py`、`send_preview.py`、`campus_mcp.py` | 多轮对话、发送预览、只读标准工具接口 |
| 部署与验证 | GitHub、GitHub Actions、Streamlit Cloud、`test_*.py`、`evaluation/` | 版本留痕、离线回归、真实 API 联调和线上发布 |

## 4. 知识库如何设计

### 4.1 从住户经验到可检索条目

```mermaid
flowchart TD
    A["学校/物业通知、现场实拍、住户确认"] --> B["小组收集、核对日期及来源"]
    B --> C["结构化条目：XC-类别-序号"]
    C --> D["转入 campus/guide.html"]
    D --> E["网页浏览"]
    D --> F["应用内 BM25 / 语义检索"]
    D --> G["只读 MCP 查询"]
```

每条事实以独立的 HTML `article` 存储，通过唯一的 `data-entry-id` 定位。v2.6 中的主要字段：

| 字段 | 意义 |
| --- | --- |
| `id` | 稳定编号，例如 `XC-SPORT-001` |
| `question_patterns` | 同学实际可能使用的表达，改善口语化查询的召回 |
| `answer_steps` | 可直接参考的事实与办理步骤 |
| `source` | 对应学校材料、物业通知、实拍或住户确认 |
| `verified_at` | 最后核对日期 |
| `confidence` | 资料整理时记录的可信度，仅用于证据判断 |
| `caveats` | 适用限制、例外及待确认信息 |

知识内容覆盖交通、校车、宿舍、报修、餐饮、生活服务、学习空间、运动设施、医疗服务入口和周边生活。HTML 可显示表格、链接和图片；检索提取正文、图片 alt 和图注，目前不做图片 OCR。

**典型条目**：`XC-SPORT-001` 从住户现场确认得知，校内健身房位于 3 栋、5 栋与 7B 楼下。3 栋只有有氧器械；7B 的开放时间属于转述推测。对应回答必须区分已确认事实和 caveats，不应把推测当成官方开放时间。

### 4.2 为什么采用完整条目检索

早期原型用于上传 PDF、Word 和 TXT，按段落或句子分块并保留位置。校园知识库已经有独立的问答条目，因此当前校园版将整个 article 作为一个证据单元，通过标题、`question_patterns` 和正文的 BM25 加权排序。这样，楼栋、时间、来源与适用限制能够在同一个条目内检索、引用。固定检索与 Agentic RAG 使用相同的检索入口，区别在于后者会基于证据决定是否继续检索。

维护用 Markdown 原稿：[西丽校区生存指南 v2.6](campus/xili-survival-guide-v2.6.md)。2026-12-03 依据校区官方信息汇总（含可读图片）更新 17 条、新增 11 条，保留其余旧条目及稳定 ID；官方与住户记录冲突时分列说明，日期是文档核对日期而非实时验证。

新增资料时，由小组先填写 [采集表](campus/contributions.csv)，核对来源与日期后再更新 [guide.html](campus/guide.html)。不确定的事实标注为待核实。外部搜索结果是当次候选证据，不会自动写入知识库。

## 5. Agent、Skill 与 MCP 的关系

### 5.1 Agentic RAG：自主决策

| 模型动作 | 程序执行 |
| --- | --- |
| `answer` | 证据充分，生成结构化结论；校园版可以在同次决策中生成 claims |
| `search` | 使用新关键词补查内置知识库，合并新条目 |
| `web_search` | 使用公开搜索词调用 Tavily，加入外部网页证据 |
| `stop` | 提示资料不足，或需要澄清问题条件 |

模型只负责提出动作，程序负责校验动作、限制预算、检索、来源去重与执行。补检词重复、预算耗尽、返回格式错误或联网不可用时都有相应状态。

输出包含 `text`、`source_id`、`quote`。例如：

```json
{
  "action": "answer",
  "answerable": true,
  "claims": [
    {
      "text": "7B 楼下健身房已开放。",
      "source_id": 1,
      "quote": "7B 楼下：健身房，已开放"
    }
  ]
}
```

这里的编号指向当前候选原文。程序验证编号范围和连续摘句是否存在，重新生成展示用编号，用户在回答下方看到 `[1]` 对应的来源标题、条目 ID、资料来源及日期，并可展开完整原文。外部网页另外显示链接及搜索日期。摘句检查是形式层验证，不能保证所有语义推理都正确。

### 5.2 Skill：规定 Agent 如何工作

[Campus Help Desk Skill](.agents/skills/campus-help-desk/SKILL.md) 是项目独立维护的行为说明，启动时由 `campus_guide.py` 读取，规则确实进入模型提示。它覆盖：

- 优先回答西丽校内的可核实信息，明确区分龙岗和校外地点。
- 判断本地证据是否已足够，减少无必要的重复搜索。
- 保留 source、verified_at、caveats 的信息边界，资料缺失时不凭空补全。
- 日常语气简洁亲切，可以适当幽默；医疗、安全及严肃办事场景保持准确审慎。
- 将回答收敛为相关要点，来源详情集中展示。

小组可以通过修改 Skill 调整行为规则，侧栏「当前 Skill」可查看实际加载的内容。

### 5.3 MCP：让其他 Agent 也能访问校园资料

```mermaid
flowchart TD
    A["外部 MCP 客户端"] --> B["campus-knowledge MCP"]
    B --> C["search_campus"]
    B --> D["get_campus_entry"]
    C --> E["campus/guide.html"]
    D --> E
    F["西丽小灵通网页"] --> E
```

[Campus MCP](campus_mcp.py) 使用 stdio JSON-RPC，通过 [`.mcp.json`](.mcp.json) 为支持 MCP 的客户端提供查询工具。它与网页通过 campus_sources.assemble() 读取相同的已发布文件，复用同一套排序逻辑。会话内的私人草稿与未发布补充仅在当前网页会话可见。

| 工具 | 输入 | 输出 |
| --- | --- | --- |
| `search_campus` | `query`（关键词）、`limit`（1–6） | 匹配的条目 ID 和完整原文 |
| `get_campus_entry` | `entry_id`（如 `XC-SPORT-001`） | 对应完整条目及元数据，未命中返回 `no_match` |

MCP 是一个实际可调用的只读工具接口，不要求 API Key，也不会调用大模型。网页内部目前直接调用本地检索函数；MCP 服务为其他 Agent 独立提供查询能力。客户端应从项目根目录以 `python3 campus_mcp.py` 配置 stdio 启动，或指定脚本绝对路径。

## 6. 我们如何与 Coding Agent 一步步协作

项目采取以需求为起点的反复迭代。小组主要提供场景、事实、课程约束和真实反馈；Coding Agent 负责阅读代码、提出技术改动、实现、运行测试、排查失败并提交 Git。小组继续体验和修正需求。

```mermaid
flowchart TD
    H["小组：需求与使用场景"] --> A["Coding Agent：分析代码、拆解任务"]
    A --> B["修改功能 / Prompt / 数据 / UI"]
    B --> T["单元测试与实际运行"]
    T --> C["小组体验、核对结果"]
    C -->|"发现问题"| H
    C -->|"达到当前验收目标"| G["Git 提交与部署"]
    G --> C
```

### 6.1 迭代记录与功能演进

下表以真实需求、可查的提交及已有测试记录为基础。提交可点击查看具体 diff；部分线上联调及浏览器反馈发生在 Coding Agent 对话中。

| 时间 / 阶段 | 小组提出的问题和要求 | Coding Agent 的实施与验证 | 代码证据 |
| --- | --- | --- | --- |
| 9–10 月：原型 | 原有 RAG 项目需要查询文档和可靠出处 | 完成 PDF/Word/TXT 解析、BM25、BGE/Chroma、历史追问和结构化引用，积累单元测试及合成需求题 | [5dbcec7](https://github.com/zhaoqda/agentic-rag-demo/commit/5dbcec7)、[9b00cc7](https://github.com/zhaoqda/agentic-rag-demo/commit/9b00cc7) |
| 11/20：Agentic RAG | 课程讲授 Vibe Coding 和 RAG，希望在期末显示逐步改进 | 加入自动证据判断、补检词、预算与停止条件；保留固定检索以做对照，并编写课程任务文档和回归测试 | [34c1448](https://github.com/zhaoqda/agentic-rag-demo/commit/34c1448)、[3ba6110](https://github.com/zhaoqda/agentic-rag-demo/commit/3ba6110) |
| 11/22：西丽校园场景 | 沿用室友 Campus Help Desk 提案，服务西丽首批住户及后来的学弟学妹；提供周边备选、适当自嘲 | 新增校园专用入口、内置指南、居民信息采集模板和校园回答规则 | [db1e213](https://github.com/zhaoqda/agentic-rag-demo/commit/db1e213) |
| 11/29：Skill | 小组希望展示真正参与运行的 Agent 机制，而非仅在项目中列出术语 | 将行为规则提取为 Skill 文件，在实际证据判断与回答中加载；通过测试确认变更会传到模型调用 | [14bcfa0](https://github.com/zhaoqda/agentic-rag-demo/commit/14bcfa0) |
| 11/29：HTML 与 MCP | 希望内置文档能放图片，也能给其他助手使用 | HTML 成为统一知识来源；实现两个只读 MCP 工具，使用 stdio 客户端测试搜索和读取 | [eb17569](https://github.com/zhaoqda/agentic-rag-demo/commit/eb17569) |
| 12/3：外部搜索 | 内置知识库不一定全面，希望 Agent 自行判断何时查网 | 接入 Tavily、公开查询词、URL/日期、候选证据合并和一次联网预算；配置后默认开启；实测模型触发联网并回答 | [9f57d88](https://github.com/zhaoqda/agentic-rag-demo/commit/9f57d88)、[c82a3ce](https://github.com/zhaoqda/agentic-rag-demo/commit/c82a3ce) |
| 12/3：模型联调 | 原 Hy3 的可用期限临近，团队希望换 Kimi K3 | 复用腾讯云 TokenHub，针对 Kimi K3 适配 reasoning_effort 和 max_completion_tokens；实测证据判断及回答 | [a7cc5b9](https://github.com/zhaoqda/agentic-rag-demo/commit/a7cc5b9) |
| 12/3：UI 与部署 | 反馈界面杂乱、缺少港中深元素；希望有可共享的链接 | 首屏移除统计和复杂选项，折叠侧栏，加入校徽、紫金主题与宋体标题；根据反馈优化西丽校区标识及标语；部署至 Streamlit Cloud | [68fae5c](https://github.com/zhaoqda/agentic-rag-demo/commit/68fae5c)、[02a4103](https://github.com/zhaoqda/agentic-rag-demo/commit/02a4103)、[918f3ee](https://github.com/zhaoqda/agentic-rag-demo/commit/918f3ee)、[deb9b06](https://github.com/zhaoqda/agentic-rag-demo/commit/deb9b06) |
| 12/3：交互改进 | 希望删除「开始提问」，打开就能打字；国际同学也要使用 | 将首次发送确认合并至对话输入，加入 EN / 中文，英文问题转换为中文检索词、原文引用保留；线上实测英文问答 | [7256f0b](https://github.com/zhaoqda/agentic-rag-demo/commit/7256f0b)、[c9789fd](https://github.com/zhaoqda/agentic-rag-demo/commit/c9789fd) |
| 12/3：真实反馈驱动修复 | 队友问「哪里能健身」，系统误判内置资料不足、回答约 72.6 秒且外部来源混乱 | 定位线上仍是三条示例数据，导入小组整理的 46 条 v2.5 知识；按完整条目加权检索；切换 Hy4 Flash、合并证据充分时的判断和回答调用，并重做编号来源。线上同题复测 6.2 秒 | [46e1489](https://github.com/zhaoqda/agentic-rag-demo/commit/46e1489) |
| 12/3：官方知识库合并 | 小组提供旧版结构化 KB 与校区官方 Word 信息汇总 | AI 逐项比对正文和可读图片，保留住户经验、修订冲突，新增 11 条、更新 17 条；维护 Markdown 与运行时 HTML 同步，验证检索与 MCP | 本次知识库更新 |

### 6.2 代表性人机协作案例：从 72.6 秒到 6.2 秒

| 步骤 | 我们实际做了什么 |
| --- | --- |
| 团队体验 | 用共享链接提问「哪里能健身」，截图反馈：知识库明明应有健身房，但系统转向网络搜索，回答冗长 |
| AI 诊断 | 对照 GitHub 的实际部署分支、HTML 文件和检索逻辑，发现组员整理的 v2.5 未导入，线上仅有三条旧示例 |
| 人工知识提供 | 小组此前整理了包含 question_patterns、answer_steps、source、verified_at、caveats 的 v2.5 文档 |
| AI 数据与检索修改 | 将 46 条事实转入 HTML，保留历史三条背景/替代信息；改为完整条目检索，提高标题和常见问法权重 |
| AI 性能与输出修改 | 实测模型接口，使用 Hy4 Flash、关闭深度思考；让证据充分时一次模型调用完成判断及生成，回答分点并集中显示参考来源 |
| 回归验证 | 增加健身房完整条目命中、MCP 同源查询、单次模型调用且不联网的自动化测试 |
| 真实部署验证 | 推送更新并检查线上页面，以相同问题实测：命中 `XC-SPORT-001`，回答三处健身房，有清晰来源，6.2 秒 |

**这不是单纯更换模型的性能对照。** 两次测试的知识库、检索策略、模型与调用次数都有变化，6.2 秒只是一次实际线上案例，并非稳定延迟指标或平均值。后续应固定数据集与代码条件、多次测试并报告统计分布。

### 6.3 如何组织协作与分工

| 角色 | 具体工作 |
| --- | --- |
| 小组成员（场景与数据） | 收集可靠校园信息、核实事实和时效、设计常见问题、提供真实使用截图及反馈 |
| Coding Agent（开发） | 分析已有仓库、编写代码与提示规则、实现检索/API/UI、运行测试、定位失败并修复 |
| 小组成员（验收） | 通过公开链接比较结果、检查是否符合现场事实、提出下一轮需求 |
| GitHub（协作记录） | 用实际提交保存每轮技术改动，便于队友阅读 diff、提出修订和还原演进过程 |

[早期检索代码](docs/agentic_rag_prototype.py.txt)记录了另一 Coding Agent（Devin）完成的原型迭代：[2f25e96](https://github.com/zhaoqda/agentic-rag-demo/commit/2f25e96)。当前线上校园分支使用独立的技术演进记录，队友应以本分支的代码和演示为准。课程展示时可打开上述提交、实际聊天与检索轨迹，说明 AI 协作的过程。

## 7. 课堂演示顺序

| 演示主题 | 建议问题 / 操作 | 观察点 |
| --- | --- | --- |
| 本地知识命中 | 哪里能健身？ | 命中 XC-SPORT-001，回答 3 栋、5 栋和 7B；不需联网 |
| 多条件查询 | 西丽有哪些健身房，几点开放，能不能练力量？ | 不能把 7B 转述时间或未知力量器械写为确定事实 |
| 资料不足与外部搜索 | 西丽周边的深圳大学，其官方网站地址是什么？ | 展开「检索过程」，查看 Agent 是否选择联网及网站引用 |
| 中英跨语言 | 点击 EN，再问 Where is the Longgang library? | 英文界面、中文查询检索、英文回答、原文来源 |
| 外部工具 | 使用 MCP 搜「哪里能健身」，再取 XC-SPORT-001 | 网页和 MCP 共享同一个知识库与条目编号 |
| 固定检索对照 | 使用同一个问题，切换「固定检索」「Agentic RAG」 | 比较候选证据、补检次数、来源、耗时；不需要保证每题都出现补检 |

现场建议提前打开网页并完成一轮复测，确保云端服务可用；对动态或未收录的校园信息，展示清楚可信来源和不确定性。

## 8. 本地运行与部署

建议使用 Python 3.13。

```bash
git clone --branch main https://github.com/zhaoqda/agentic-rag-demo.git
cd agentic-rag-demo
python -m venv .venv
# macOS / Linux:
source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
cp .env.example .env
python -m streamlit run xili_app.py
```

在本地 `.env` 中配置以下变量（真实值由部署者保存，不写入 GitHub）：

```env
TENCENT_API_KEY=YOUR_TOKENHUB_KEY
TENCENT_API_BASE_URL=https://tokenhub.tencentmaas.com/v1
TENCENT_MODEL=hy4-flash
TAVILY_API_KEY=YOUR_TAVILY_KEY
```

校园输入框内、发送箭头左边可以切换版本。**日常版**使用 DeepSeek Flash（`deepseek-v4.1-flash`），是默认选项；**深思版**使用 Kimi Pro（`kimi-k3.1-pro`）。两个版本共用部署者的腾讯云密钥，账户需有相应模型的调用权限。所选模型负责追问改写、判断证据是否足够、提出补检词和生成带引用的回答；网页结果由 Tavily 提供。切换模型保留聊天记录，仅在发送问题时发起请求。自定义 `MODEL_SERVICES_JSON` 或 `MODEL_SERVICES_CONFIG` 时，菜单仅显示服务列表中已配置的对应版本。

未配置模型时仍可浏览校园指南和本地关键词检索；未配置 Tavily 时只做内部检索。模型和搜索服务使用各自的密钥，二者通过程序独立调用。其他兼容模型服务的配置可参考 [model_services.example.json](model_services.example.json) 与 [DeepSeek 接入说明](docs/deepseek-setup.md)。

**云端部署**：Streamlit Community Cloud 选择 `zhaoqda/agentic-rag-demo`、`main` 分支和 `xili_app.py` 主文件，使用 Python 3.13，在 Secrets 内设置上述环境变量。更新分支后由平台部署。线上应用：[xili-xiaolingtong.streamlit.app](https://xili-xiaolingtong.streamlit.app/)。

## 9. 测试、评测与可核查的结果

```bash
# 所有离线单元测试（模拟模型/搜索响应，不消耗付费 API）
python -m unittest discover -v

# 本次校园版关键回归
python -m unittest test_agentic_rag test_campus_guide_v25 test_campus_skill test_campus_mcp test_campus_language test_web_search -v
```

截至 2026-12-03，校园版最近一次开发环境完整测试 **135 项通过**。GitHub Actions 配置为推送/PR 后安装依赖、运行测试并检查语法。测试覆盖固定检索、补检预算、引用验证、模型失败、MCP 握手与只读工具、双语查询、联网调用分支、请求预览及新知识库的完整条目召回。

| 真实联调 | 已观察到的结果 |
| --- | --- |
| 模型 + Tavily | 线上实测 Agent 自主调用网络工具，并返回带网页来源的答案 |
| 中英文切换 | 线上实测英文 Longgang library 问题生成英文答案和来源 |
| v2.5 健身房回归 | 同一问题从旧版截图的 72.6 秒变为新版单次线上实测 6.2 秒；检索内置条目完成，未触发联网 |
| MCP | stdio 客户端测试工具发现、按词查询、按编号读取，及最新条目的同源检索 |

历史通用 RAG 原型的合成评测、对照命令及记录见 [evaluation/README.md](evaluation/README.md)。这些开发集检查不等同于真实用户总体准确率。校园版仍需独立采样和人工复核，包括同义词、复合问题、缺失信息、冲突、两种语言与不同模型延迟。

## 10. 队友维护指南与展示后深化

- **内容维护**：将居民提供的信息录入采集模板，核实后通过独立条目更新 HTML；保持唯一 ID 和日期，保留限制条件。
- **需求维护**：在小组沟通中记录症状、原始问题、预期结果及截图。开发时让 Coding Agent 先复现，再修改最相关模块。
- **代码协作**：项目改动直接提交 `main`。提交前跑相关测试，保留简洁 commit message，不提交真实密钥。
- **后续评测**：建设独立的校园测试集，记录检索召回、回答完整性、引用正确性、拒答和响应耗时。
- **后续产品化**：持续更新资料与冲突版本、评估权限保护、会话持久化、访问限流及费用监控。

当前为学生项目与课程演示原型。住户知识有时效和覆盖边界，联网摘要也需要核实；程序的引用校验确保编号和摘句形式可追溯。对未核实事项，尤其是正式规定与服务时间，仍应参考实际官方通知。公开部署下调用会消耗部署者额度；项目暂无账号系统、跨设备历史同步或服务级限流。请勿在问题中输入私人信息。

### 历史资料与素材

- [早期通用文档问答 README（固定检索、开发评测、数据控制）](https://github.com/zhaoqda/agentic-rag-demo/blob/46e1489386a9cd73bc1563b9fb73cb60eb8b3932/README.md)
- [课程原型的展示目标与验收](docs/course-project.md)、[数据发送控制](docs/data-controls.md)、[信任流程](docs/trust-workflow.md)、[评测历史](evaluation/README.md)
- 校徽及校名组合图取自[香港中文大学（深圳）官网](https://www.cuhk.edu.cn/sites/default/files/zh-hans_logo.png)，用于学生项目校园识别。标题字体采用 Noto Serif SC 子集，授权见 [OFL](assets/campus-title-OFL.txt)。
