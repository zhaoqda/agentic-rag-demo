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
  <a href="#course-guide">Course guide</a> ·
  <a href="README.md">中文</a>
</p>

**I live in 7C. Do I pick up dinner and parcels in the same place?**

On the west side of campus, [food delivery lockers](campus/guide.html#L491) are at **7B** and the [parcel collection point](campus/guide.html#L704) is at **7C**. One letter makes a difference when dinner is getting cold.

We were among the first students to move to Xili. Finding a simple answer often meant searching several notices and scrolling through hundreds of messages. We built a guide that brings university information and first-hand accounts together. Ask a question without uploading a file, then open the sources to see where the answer came from.

## Course guide

The numbers match the folders in Group 14’s submission. Open `00_START_HERE.html` after extracting the ZIP for the full index.

| Folder | Material | Where to start |
| --- | --- | --- |
| 01 | Final product | [Open the bilingual app](https://xili-xiaolingtong-main.streamlit.app/) · [Sample questions](#using-the-guide) |
| 04 | Source code | [Local setup](#run-locally) · [Entry point](xili_app.py) · [Architecture](docs/architecture.md) · [Retrieval](campus_ranking.py) · [Claim checks](claim_checks.py) |
| 07 | Coding agent extensions | [Campus Skill](.agents/skills/campus-help-desk/SKILL.md) · [MCP configuration](.mcp.json) · [Read-only server](campus_mcp.py) |
| 09 | Supporting materials | [Evaluation](#evaluation) · [Model comparison](docs/xili48.md) · [Saved responses](evaluation/xili48-results.jsonl) |

The ZIP also includes **02** slides, **03** final report, **05** development prompts, **06** agent logs and **08** feedback and revisions.

## Using the guide

Choose **EN** at the top right. You can read answers in English and check the original Chinese passages for building names, dates and exceptions.

| Question | Where to start |
| --- | --- |
| Can I have breakfast before my 9 a.m. class in Longgang? | **Plan trip** works back from your arrival time and can export the plan to your calendar. |
| Where can I eat right now? | **Dining** highlights meal periods in Shenzhen time. The schedule cannot confirm that a stall is open today. |
| Do the gyms in Buildings 3 and 7B close at the same time? | Check each building separately and compare records when they disagree. |

The [public app](https://xili-xiaolingtong.streamlit.app/) offers model-assisted Q&A. The [main branch preview](https://xili-xiaolingtong-main.streamlit.app/) follows the latest code and includes guide search. Check the text below the input for the services enabled on each site. For last-minute changes and seat availability, use the latest notice or booking system.

[Sources](#building-the-guide) · [Answer path](#following-a-question) · [Adaptive limits](#adaptive-limits) · [Feedback](#learning-from-feedback) · [History](#how-the-project-evolved) · [Evaluation](#evaluation) · [Setup](#run-locally)

## Building the guide

A timetable contains several trips in both directions. A time on its own tells a student very little. Each guide entry keeps the instructions, source, date checked and exceptions together under one stable ID.

```mermaid
flowchart TD
    A["University notices"] --> C["Maintainers check dates, scope and wording"]
    B["First-hand resident reports"] --> C
    C --> D["HTML guide and supplementary files"]
    D --> E["Join records by entry ID"]
    E --> F["Compare tagged fields across versions"]
    E --> G["Bind bilingual FAQs to source revisions"]
    E --> H["Read-only MCP tools"]
    F --> I["Guide search and answers"]
    G --> I
```

- The [guide](campus/guide.html) holds full articles. [Additional records](campus/sources/) link facts by entry and field. Automatic comparison covers explicitly tagged fields.
- A change to a referenced passage invalidates the old [FAQ summary](campus/faq.json). Maintainers check both languages before renewing it.
- The application and the [MCP server](campus_mcp.py) both use [source assembly](campus_sources.py). A client can call `search_campus` and then `get_campus_entry` to read a full passage. The website works independently of the server.

## Following a question

**What time should I board at 6D for Longgang on a weekend?**

We ran the Chinese wording of this question through local keyword retrieval. The first result was `LG-01`. The [weekend timetable](campus/guide.html#L153) came second. Finding it still leaves three times to interpret.

| Recorded time | Meaning in the guide |
| --- | --- |
| 09:30 | Departure from Buildings 3 and 4. The student is asking about an intermediate stop. |
| 09:35 | The estimated time at 6D in an [older timetable](campus/sources/earlier-shuttle.json). |
| 10:20 | The estimate in the [university attachment](campus/sources/official.json). The guide flags a possible anomaly in the attachment itself. |

An answer should explain the discrepancy and direct the student to the booking page. None of these entries guarantees a boarding time. This example illustrates evidence checking. Consult the current timetable before traveling.

### Choosing a path

```mermaid
flowchart TD
    A["Question in Chinese or English"] --> B{"Recognized ambiguity?"}
    B -->|"Yes"| C["Ask for a missing detail"]
    C --> A
    B -->|"No"| D{"Eligible FAQ or approved phrasing?"}
    D -->|"Current and applicable"| E["Return guide note with sources"]
    D -->|"Further checks needed"| F{"Model configured and allowed?"}
    F -->|"No"| G["Search original passages"]
    F -->|"Yes"| H["Resolve follow-ups and prepare search terms"]
    H --> I["Retrieve and assess evidence"]
```

The [app](app.py) checks ordinary FAQ matches before active aliases. It bypasses shortcuts for stale sources and relevant conflicts. Safety questions receive further checks in model mode. English queries can use paired Chinese search terms or a translation step. Quotes stay in the original language.

### When to search again

BM25 ranks whole entries. A multi-topic query stays intact while up to three recognized topics get additional lookups. [Ranking](campus_ranking.py) considers the title, campus, source and date checked. The default window holds six candidates. Optional hybrid search combines lexical and vector ranks.

```mermaid
flowchart TD
    A["Search the guide"] --> B["Merge and deduplicate evidence"]
    B --> C{"Does the evidence cover the question?"}
    C -->|"search"| D["Try different guide terms"]
    C -->|"web_search"| E["Screen public query and use Tavily"]
    D --> B
    E --> B
    C -->|"stop or no further search"| F["Explain the gap and retain passages"]
    C -->|"answer"| G["Draft claims with quotes"]
    G --> H{"Do validation and review pass?"}
    H -->|"Yes"| I["Show answer, sources and search trace"]
    H -->|"Repairable"| J["Revise against evidence within limits"]
    J --> H
    H -->|"Unresolved"| K["Withhold unsupported claims"]
```

The [campus skill](.agents/skills/campus-help-desk/SKILL.md) provides separate instructions for assessment and writing. The [agent loop](rag_core.py) checks actions, repeated queries and budgets. The [web module](web_search.py) screens queries and removes duplicate results. A venue's website can describe its own facilities but cannot establish a campus rule.

For example, the guide already covers on-campus gyms, nearby commercial gyms and a public sports center. A request for nearby options might need no web search. A follow-up about a venue's latest opening hours may require one.

## Adaptive limits

The first matching [policy rule](campus_policy.py) sets the limits below. The initial local lookup is separate. The agent can finish early.

| Question category | Extra local searches | Public searches | Repair budget |
| --- | ---: | ---: | ---: |
| Safety-sensitive policy | 3 | 1 | 2 |
| Nearby places, comparisons, recency or prices | 3 | 3 | 2 |
| Multiple question cues | 3 | 2 | 2 |
| Other questions | 2 | 1 | 1 |

### Drafting, validation and review

1. **Drafting.** The built-in TokenHub setup offers DeepSeek V4.1 Flash for Everyday and Kimi K3.1 Pro Highspeed for Deep Think. The prompt requests up to four claims, each with `text`, a `source_id` and a verbatim `quote`.
2. **Validation.** Code checks [IDs and excerpts](grounding.py) and [explicit facts](claim_checks.py) such as buildings, prices and times. A dish recommendation can survive removal of an unsupported price if the remaining claim passes. If the user asked for a price, removing it would leave the question unanswered.
3. **Review.** HY4 Flash checks whether each claim follows from the evidence in the default TokenHub setup. Two times can both appear in a quote and still be assigned to the wrong stops. Supported objections can trigger a repair. Revisions must pass validation and review again. [Routing](model_services.py) · [Reviewer](answer_checks.py)

## Learning from feedback

Suppose students keep asking for budget-friendly canteen picks. If the guide already has a list of stalls and resident recommendations, the next improvement may be as small as recognizing a colloquial phrase.

```mermaid
flowchart TD
    A["Rate an answer"] --> B{"Opt in to anonymous sharing?"}
    B -->|"No"| C["Keep in the current session"]
    B -->|"Yes"| D["Count by topic, version and likely cause"]
    D --> E{"Eligible approved phrasing?"}
    E -->|"No"| F["Keep counts for investigation"]
    E -->|"Yes"| G["Check sources, FAQs and retrieval"]
    G -->|"Failure or no gain"| H["Keep original retrieval"]
    G -->|"Pass and gain coverage"| I["Activate versioned mapping"]
    I --> J{"Evidence changed or negative threshold met?"}
    J -->|"Yes"| K["Return to regular retrieval"]
    J -->|"No"| I
```

- **Trigger.** Seven approved FAQ families are eligible. Three qualifying retrieval, generation or verification failures for the same family and version can trigger testing if there is no stale-data signal. Counts exclude message text. Three signals need not represent three different people.
- **Check.** The system audits freshness and conflicts, replays 58 retrieval cases and 80 bilingual FAQ matches, then checks five candidate phrasings in both languages. Activation requires better evidence coverage and passing regression checks.
- **Rollback.** At least three negative signals accounting for half or more of feedback on the active route in 30 days disable it. Changes to underlying evidence also invalidate old mappings.
- **Update facts.** [Scheduled monitoring](.github/workflows/maintenance.yml) and [maintenance tools](maintenance.py) surface possible changes. Maintainers verify scope, wording and effective dates before publication. Votes cannot change policy, edit timetables or train the model.

In a [synthetic replay](evaluation/evolution_replay.py), the food recommendation group improved from 0/5 to 5/5 on five approved phrasings. Three negative signals then triggered rollback. The metro group already scored 5/5, and the gym group had a source conflict. Neither was activated. This test uses a temporary database and measures evidence coverage on fixtures. [Maintenance details](docs/self-evolution.md)

## How the project evolved

Two earlier projects informed the design. A document assistant searched supplied files and a search agent gathered external material. A campus question adds a decision. Is the missing piece a guide entry, a public fact or something only the student can clarify?

| Observation | Implementation |
| --- | --- |
| New residents rarely have all the notices | A [built-in guide](https://github.com/zhaoqda/agentic-rag-demo/commit/db1e213) with [bilingual FAQs](https://github.com/zhaoqda/agentic-rag-demo/commit/dc5e9da). |
| One search may miss a condition | [Evidence-driven retrieval](https://github.com/zhaoqda/agentic-rag-demo/commit/34c1448) with [optional web search](https://github.com/zhaoqda/agentic-rag-demo/commit/9f57d88). |
| Two sources disagree about one place | [Field comparisons](https://github.com/zhaoqda/agentic-rag-demo/commit/53dfa5c) preserve both records. |
| Routine lookups can avoid model latency | [Six shortcuts and trip planning](https://github.com/zhaoqda/agentic-rag-demo/commit/3ba9abb) read the guide directly. |
| Similar omissions recur | [Feedback replay and rollback](https://github.com/zhaoqda/agentic-rag-demo/commit/f309c93) and [separate drafting and review](https://github.com/zhaoqda/agentic-rag-demo/commit/498815f). |

**Debugging with a coding agent.** A student asked where to exercise and received suggestions far from campus. The team provided the question, screenshot and local records. A coding agent compared the deployed branch, HTML and search results. Only three sample entries were live. After the team verified the buildings, we [imported full entries and adjusted ranking](https://github.com/zhaoqda/agentic-rag-demo/commit/46e1489). We repeated the question to check for `XC-SPORT-001`, correct citations and unnecessary web calls. This experience led us to evaluate retrieval and answer quality separately.

[Architecture and setup](docs/architecture.md) · [Development history](docs/history.md) · [Commits](https://github.com/zhaoqda/agentic-rag-demo/commits/main/)

## Evaluation

| Test | Result |
| --- | --- |
| Retrieval on 20 multi-topic questions | The first three results contained all required entries for 13 questions. The first six covered 17. |
| Five models on 48 fixed-evidence questions | DeepSeek V4.1 Flash produced usable first drafts for 34 of the 40 answerable cases. |
| Review of 48 fixed drafts | HY4 Flash accepted all 24 correct drafts and flagged 23 of the 24 flawed drafts. One review had an invalid format. |

These tests isolate different stages. They cannot establish end-to-end accuracy for live users. A student's arrival time can be mistaken for an unsupported timetable claim. A second search can also displace useful evidence. The [evaluation report](docs/xili48.md) includes the questions, scored outputs, assessment method and reproduction commands.

### Reproduce the examples

Install the dependencies below and run these checks from the repository root. They use local files and saved results. The [Chinese edition](README.md#复现本页示例) also includes the three original retrieval queries.

```bash
python -m evaluation.guide_health
python -m evaluation.xili_multi
python -m evaluation.xili48_report
python -m evaluation.evolution_replay
```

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

[Submit a correction or report an issue](https://github.com/zhaoqda/agentic-rag-demo/issues/new) · [How to share feedback safely](CONTRIBUTING.md)

- Report an error using the feedback control or [contribute a correction](CONTRIBUTING.md) with a public source, scope and date.
- Connect an assistant to the [read-only MCP server](campus_mcp.py). The [campus skill](.agents/skills/campus-help-desk/SKILL.md) defines how the app evaluates evidence and writes answers.
- Browse the [guide](campus/guide.html), [bilingual FAQs](campus/faq.json) and [automated checks](.github/workflows/tests.yml).

This independent student project is unaffiliated with university administration. Code is available under the [MIT License](LICENSE). The [university marks](https://www.cuhk.edu.cn/sites/default/files/zh-hans_logo.png) belong to their rights holders. See the font licenses for [Noto Serif SC](assets/campus-title-OFL.txt), [DM Serif Display](assets/dm-serif-display-OFL.txt) and [Ma Shan Zheng](assets/wordmark-OFL.txt).
