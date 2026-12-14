# Xili Help Desk · Architecture and deployment

[中文首页](../README.md) · [English overview](../README.en.md) · [Evaluation](xili48.md)

## Entry points

| Entry point | Role |
| --- | --- |
| [xili_app.py](../xili_app.py) | Opens the bilingual campus application with the bundled guide. Use this for a campus deployment. |
| [app.py](../app.py) | Provides a general document Q&A interface when launched directly. It also hosts the shared Streamlit implementation. |
| [campus_mcp.py](../campus_mcp.py) | Gives an MCP client read-only access to the published guide over standard input and output. |

The [public deployment](https://xili-xiaolingtong.streamlit.app/) tracks `xili-campus`. The [development preview](https://xili-xiaolingtong-main.streamlit.app/) tracks `main`. They have separate service settings. The behavior described below refers to the code on `main`.

## Following a question through the system

1. **Prepare evidence.** [Source assembly](../campus_sources.py) combines the [HTML guide](../campus/guide.html) with [supplementary files](../campus/sources/). A stable entry ID joins an article to its sources. Field-level comparisons operate on explicitly tagged facts. Two documents with different dates do not automatically describe different policies.
2. **Choose a path.** Shortcuts can read schedules and summaries directly. [FAQ revisions](../campus_faq.py) bind bilingual text to the referenced evidence. A changed source invalidates the old summary. Open-ended questions can continue to retrieval.
3. **Retrieve whole entries.** [Ranking](../campus_ranking.py) accounts for topic, location, provenance and recency. The default campus search uses keywords. Optional hybrid search combines BM25 with a local vector index. Its first run may download an embedding model.
4. **Decide whether to continue.** The [agent loop](../rag_core.py) accepts an answer, a local query, a public web query or a stop decision. [Policy code](../campus_policy.py) enforces a finite budget. A nearby venue's website cannot establish a campus rule.
5. **Validate individual claims.** [Grounding checks](../grounding.py) match IDs and quotes. [Explicit-fact checks](../claim_checks.py) inspect buildings, times and other values. A reviewer can flag a claim with supporting evidence. Repaired drafts are checked again. A correct quote alone cannot establish that a time belongs to the right stop.
6. **Collect optional feedback.** Session feedback stays local to that session by default. A separate opt-in action contributes category counts. [Maintenance checks](self-evolution.md) can activate or disable approved FAQ mappings. Changes to published facts require human review.

### Search and repair limits

The rows below follow the first matching rule in [budget_for](../campus_policy.py). Counts exclude the initial local lookup. A limit is the maximum allowed, not the number of requests made for every question.

| Question category | Extra local searches | Public searches | Repairs |
| --- | ---: | ---: | ---: |
| Safety-sensitive policy | 3 | 1 | 2 |
| Nearby places, comparisons, recency or prices | 3 | 3 | 2 |
| Multiple question cues | 3 | 2 | 2 |
| Other questions | 2 | 1 | 1 |

## Configuration

Follow the [local setup](../README.en.md#run-locally) first. For guide-only use, leave provider settings unset. Configure only the services you intend to use in a local `.env` or in Streamlit Secrets. Replace placeholders with credentials in your own environment. Never include live values in issues, screenshots, commits or CI logs.

| Setting | Purpose |
| --- | --- |
| `TENCENT_API_BASE_URL` and `TENCENT_API_KEY` | Enable the built-in campus model menu using `https://tokenhub.tencentmaas.com/v1` and a TokenHub key with model access. |
| `TAVILY_API_KEY` | Makes web supplementation available in model mode. It can be disabled in the UI. |
| `AMAP_WEB_KEY` | Enables optional road and nearby food lookups when requested. |
| `XILI_MAINTENANCE_DB` | Optional private PostgreSQL connection for shared maintenance state. The default SQLite database is local to the host and may be lost on redeployment. |
| `XILI_EVOLUTION=off` | Disables automatic FAQ adaptation. |

The built-in campus menu selects `deepseek-v4.1-flash` for Everyday or `kimi-k3.1-pro-highspeed` for Deep Think. When review is enabled, the built-in TokenHub configuration uses `hy4-flash` for review. Deep Think uses the [tested Highspeed settings](xili48.md) with low reasoning effort and a 4,096-token completion cap. Check access for that exact model ID. A rejected request does not trigger a second writer. The session call records show an HTTP status and recognized TokenHub error codes when available. `TENCENT_MODEL` controls the generic application. A [custom service registry](../model_services.example.json) replaces the built-in list and does not automatically route reviews to HY4. See [model_services.py](../model_services.py).

For Streamlit Community Cloud, select your repository, the intended branch, `xili_app.py` and Python 3.13. Enter settings at the root of the Secrets configuration using TOML strings. Each deployment needs its own settings. A published home page alone does not confirm model access. Check the input caption and use a non-sensitive test question to verify citations and the reported reviewer. Model and search requests can incur charges.

## Connecting an MCP client

Start a client that supports project-level [MCP configuration](../.mcp.json) from the repository root with the virtual environment active. If the client launches elsewhere, use absolute paths to the virtual environment's Python executable and to `campus_mcp.py` in its local settings.

| Tool | Example arguments | Output |
| --- | --- | --- |
| `search_campus` | `{"query":"健身房","limit":3}` | Matching entry IDs and original text, up to six entries. |
| `get_campus_entry` | `{"entry_id":"XC-SPORT-001"}` | The full guide entry or a no-match result. |

The server reads published files on each call. It needs no model or search key. Client applications may still send the retrieved text to their own providers. The [campus skill](../.agents/skills/campus-help-desk/SKILL.md) supplies separate evidence and answer instructions loaded by [campus_guide.py](../campus_guide.py). The Streamlit application reads the guide directly and can run without an MCP client.

## Offline checks

```bash
python -m unittest discover
python -m evaluation.guide_health
python -m evaluation.xili_multi
python -m evaluation.xili48_report
python -m evaluation.evolution_replay
```

The model report reads saved results. A fresh evaluation against real services is a separate, billable operation documented in the [benchmark report](xili48.md). The [guide maintenance workflow](../.github/workflows/maintenance.yml) checks public sources separately from the app. See [maintenance and rollback](self-evolution.md) before enabling shared storage.
