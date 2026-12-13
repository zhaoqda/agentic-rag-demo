<p align="center">
  <a href="https://xili-xiaolingtong.streamlit.app/"><img src="assets/xili-radio.svg" width="84" alt="Xili Help Desk"></a>
</p>

<h1 align="center">Xili Help Desk · 西丽小灵通</h1>

<p align="center"><strong>A Self-Evolving Adaptive Agentic RAG System for Xili Campus</strong></p>

<p align="center"><strong>Life at Xili, one question away.</strong><br>
A bilingual guide to campus life, maintained by students at The Chinese University of Hong Kong, Shenzhen.</p>

<p align="center">
  <a href="https://xili-xiaolingtong.streamlit.app/"><strong>Open the app</strong></a> ·
  <a href="https://zhaoqda.github.io/agentic-rag-demo/">Add to your home screen</a> ·
  <a href="README.md">中文</a>
</p>

**I live in 7C. Do I pick up dinner and parcels in the same place?**

On the west side of campus, [food delivery lockers](campus/guide.html#L491) are at **7B** and the [parcel collection point](campus/guide.html#L704) is at **7C**. One letter makes a difference when dinner is getting cold.

We were among the first students to move to Xili. Finding a simple answer often meant searching several notices and scrolling through hundreds of messages. We built a guide that brings university information and first-hand accounts together. Ask a question without uploading a file, then open the sources to see where the answer came from.

## Using the guide

Choose **EN** at the top right. You can read answers in English and check the original Chinese passages for building names, dates and exceptions.

| Question | Where to start |
| --- | --- |
| Can I have breakfast before my 9 a.m. class in Longgang? | **Plan trip** works back from your arrival time and can export the plan to your calendar. |
| Where can I eat right now? | **Dining** highlights meal periods in Shenzhen time. The schedule cannot confirm that a stall is open today. |
| Do the gyms in Buildings 3 and 7B close at the same time? | Check each building separately and compare records when they disagree. |

The [public app](https://xili-xiaolingtong.streamlit.app/) offers model-assisted Q&A. The [main branch preview](https://xili-xiaolingtong-main.streamlit.app/) follows the latest code and includes guide search. Check the text below the input for the services enabled on each site. For last-minute changes and seat availability, use the latest notice or booking system.

## How answers are checked

A weekend shuttle schedule illustrates the problem. An [official record](campus/sources/official.json) and an [older timetable](campus/sources/earlier-shuttle.json) list different times at stop 6D. Both were checked on the same day. That date tells us when someone read each document, not when the schedule took effect.

When should the assistant keep searching? How can feedback improve the next lookup?

- **When answering**, the agent can use the available evidence, search the guide again, look for public information online or stop. The system adapts search and repair limits to the question type and checks source IDs, quotes and explicit facts. In the default TokenHub setup, DeepSeek Flash or Kimi Pro drafts the answer and HY4 Flash reviews its claims. Shortcuts and eligible FAQs can read the guide directly.
- **After feedback**, opt-in counts can trigger a test of pre-approved phrasings. Only mappings that improve evidence coverage and pass regression checks can go live. They can be rolled back. Maintainers still verify new facts, prices and policies. Feedback never trains the model or rewrites notices.

[Architecture and setup](docs/architecture.md) · [Feedback controls](docs/self-evolution.md) · [Project history](docs/history.md)

## Evaluation

| Test | Result |
| --- | --- |
| Retrieval on 20 multi-topic questions | The first three results contained all required entries for 13 questions. The first six covered 17. |
| Five models on 48 fixed-evidence questions | DeepSeek V4.1 Flash produced usable first drafts for 34 of the 40 answerable cases. |
| Review of 48 fixed drafts | HY4 Flash accepted all 24 correct drafts and flagged 23 of the 24 flawed drafts. One review had an invalid format. |

These tests isolate different stages. They cannot establish end-to-end accuracy for live users. A student's arrival time can be mistaken for an unsupported timetable claim. A second search can also displace useful evidence. The [evaluation report](docs/xili48.md) includes the questions, scored outputs, assessment method and reproduction commands.

## Run locally

Use Python 3.13. On Windows PowerShell, replace the activation line with `.venv\Scripts\Activate.ps1`.

```bash
git clone https://github.com/zhaoqda/agentic-rag-demo.git
cd agentic-rag-demo
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run xili_app.py
```

Guide search, quick lookups and trip planning work without an API key. See [service configuration](docs/architecture.md) and the [environment template](.env.example) for optional features.

**Privacy** · Model-assisted answers may send your question, relevant passages and recent messages to the configured provider. Web search may send public search terms to Tavily. Choose **Guide search only** to avoid both for your question. Keep student IDs, room numbers, phone numbers and private conversations out of queries and public reports.

## Contribute

[Correct the guide](https://github.com/zhaoqda/agentic-rag-demo/issues/new?template=guide-correction.md) · [Report an answer or app issue](https://github.com/zhaoqda/agentic-rag-demo/issues/new?template=answer-quality.md)

- Report an error using the feedback control or [contribute a correction](CONTRIBUTING.md) with a public source, scope and date.
- Connect an assistant to the [read-only MCP server](campus_mcp.py). The [campus skill](.agents/skills/campus-help-desk/SKILL.md) defines how the app evaluates evidence and writes answers.
- Browse the [guide](campus/guide.html), [bilingual FAQs](campus/faq.json) and [automated checks](.github/workflows/tests.yml).

This independent student project is unaffiliated with university administration. Code is available under the [MIT License](LICENSE). The [university marks](https://www.cuhk.edu.cn/sites/default/files/zh-hans_logo.png) belong to their rights holders. See the font licenses for [Noto Serif SC](assets/campus-title-OFL.txt), [DM Serif Display](assets/dm-serif-display-OFL.txt) and [Ma Shan Zheng](assets/wordmark-OFL.txt).
