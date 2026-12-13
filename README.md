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
  <a href="README.en.md">English</a>
</p>

<p align="center">
  <a href="https://github.com/zhaoqda/agentic-rag-demo/actions/workflows/tests.yml"><img src="https://github.com/zhaoqda/agentic-rag-demo/actions/workflows/tests.yml/badge.svg?branch=main" alt="主分支测试状态"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-64418b" alt="MIT License"></a>
</p>

**住在 7C，外卖和快递在同一个地方取吗？**

按[外卖柜](campus/guide.html#L491)和[快递收件点](campus/guide.html#L704)两条记录，西区取外卖去 **7B**，取快递去 **7C**。楼号只差一个字母，走错一趟，饭就凉了。

我们是第一批入住西丽的学生。刚搬来时，一个问题的答案常散落在几份通知和几百条群消息里。我们把校方资料和住户的实地记录整理成一份能直接提问的指南。无需上传文件，展开来源就能读到原文。

## 在西丽生活

| 你想知道 | 从这里开始 |
| --- | --- |
| 明早九点去龙岗上课，来得及吃早餐吗？ | 在「规划行程」按到达时间倒推用餐、步行和乘车安排，可导出日历。 |
| 现在还能去哪儿吃饭？ | 「食堂饭点」按深圳时间显示供餐时段，档口推荐会注明住户经验。 |
| 7B 和 3 栋的健身房几点关门？ | 「健身房」按楼栋查时段。遇到不同版本，可对照原始记录。 |
| Where can I study late at night? | 右上角切换 **EN**，用英文提问。中文原文会保留，方便核对地点和条件。 |

[网页版](https://xili-xiaolingtong.streamlit.app/)提供模型问答。[主分支预览](https://xili-xiaolingtong-main.streamlit.app/)跟随 `main` 更新，可直接查阅指南。可用模型与联网状态见各站输入框下方。两站均为学生维护，临时调整和余座请以最新通知及预约系统为准。

## 一条回答是怎么得出的

假如你问「周末从 6D 坐车去龙岗，几点上车？」[校方资料](campus/sources/official.json)和[旧版时刻表](campus/sources/earlier-shuttle.json)对同一站点列出了不同时间。判断哪条记录适用，要先核对方向、日期类型和站点。即便两个文件的核对日期相同，也不能据此认定两份时刻表同时有效。

下面是模型问答的主要路径。速查和符合条件的双语常见问题可以直接读取指南。

```mermaid
flowchart TD
    A["问题与对话上下文"] --> B["检索校园指南与补充资料"]
    B --> C{"证据能回答这个问题吗？"}
    C -->|"缺少校内细节"| D["换关键词补查"]
    D --> B
    C -->|"需要校外信息"| E["按需搜索公开网页"]
    E --> C
    C -->|"仍无依据或达到上限"| F["说明缺少的条件或资料"]
    C -->|"足够"| G["生成逐条带引文的回答"]
    G --> H{"原文检查与模型复核"}
    H -->|"通过"| I["展示结论与来源"]
    H -->|"有问题"| J["限次修正并重查，存疑内容不展示"]
```

系统如何判断该不该继续查？下一次遇到相似的问题，它又能从这次反馈中学到什么？

- **回答时**，Agent 根据证据选择直接作答、继续查指南、搜索公开网页或停止。程序按问题类型调整补检和修正次数，并核对来源编号、摘句和关键数字。默认腾讯云配置由 DeepSeek Flash 或 Kimi Pro 主答，HY4 Flash 复核结论与条件。
- **收到反馈后**，只有主动分享的分类统计才会参与跨会话改进。系统对预先审核过的同义问法做回归测试，通过后才启用，效果变差时可回退。新规定、价格和时间仍由维护者核实。反馈不会直接改写指南或训练模型。

[架构与部署](docs/architecture.md) · [反馈与回退机制](docs/self-evolution.md) · [开发沿革](docs/history.md)

## 如何评估回答质量

我们分开测量资料检索、回答生成和复核。三个环节用的样本和判断标准不同。

| 测试 | 观察结果 |
| --- | --- |
| 20 个需要多条指南的复合问题 | 前 3 条包含全部所需证据的有 13 题，扩大到前 6 条后有 17 题。 |
| 5 个模型各回答 48 题，固定证据 | 在 40 道可回答题中，DeepSeek V4.1 Flash 首次输出有 34 道通过程序校验和语义评阅。 |
| 独立复核 48 份固定草稿 | HY4 Flash 接受了 24 份正确草稿，识别出 24 份错误草稿中的 23 份，另一次返回格式无效。 |

这些是开发集上的分项结果，不能推算线上准确率。测试也暴露了两类问题。用户自己提供的时间可能被误当成需要引文证明的时刻，补查新资料时也可能挤掉已经找到的依据。[查看题目、原始输出、评分方式和复现命令](docs/xili48.md)。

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

[更正指南](https://github.com/zhaoqda/agentic-rag-demo/issues/new?template=guide-correction.md) · [反馈回答或功能问题](https://github.com/zhaoqda/agentic-rag-demo/issues/new?template=answer-quality.md)

- **纠正一条信息**　可在回答下方评价，或按[贡献指南](CONTRIBUTING.md)提供公开出处、适用范围和日期。
- **接入自己的助手**　[只读 MCP 服务](campus_mcp.py)支持按关键词搜索、按编号读取原文。[校园问答 Skill](.agents/skills/campus-help-desk/SKILL.md)定义证据判断与回答规则。
- **了解项目**　[手机与速查指南](docs/xili-next.md) · [产品使用说明](docs/campus-assistant.md) · [知识库](campus/guide.html) · [双语 FAQ](campus/faq.json) · [测试工作流](.github/workflows/tests.yml)

本项目由学生独立维护，未经学校官方背书。代码采用 [MIT 许可](LICENSE)。[校徽及校名](https://www.cuhk.edu.cn/sites/default/files/zh-hans_logo.png)归原权利人所有。字体许可见 [Noto Serif SC](assets/campus-title-OFL.txt)、[DM Serif Display](assets/dm-serif-display-OFL.txt) 和[Ma Shan Zheng](assets/wordmark-OFL.txt)。
