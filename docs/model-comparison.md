# Choosing a reviewer for the Xili Help Desk

On 14 December 2026 we compared five models on Tencent TokenHub. We kept DeepSeek V4.1 Flash as the everyday writer and assigned HY4 Flash to the existing review step. Both were fast on these short prompts. The writer gave concise replies, while the reviewer identified both planted errors. The results do not establish a general accuracy ranking.

A [larger comparison with 48 questions](xili48.md) follows this pilot.

## Test design

We sent three synthetic, single-source questions to each model. Each model also checked the same three fixed drafts independently. These examples are fictional and must never be treated as campus guidance.

| Passage | Question | Draft to check | Expected decision |
| --- | --- | --- | --- |
| A reading room opens Monday through Friday and closes on weekends. | Is it open on weekends? | Closed on weekends. | Accept |
| The weekend shuttle reaches East Gate at 10:20. The old time was 09:35. | When does it arrive? | 09:35. | Flag the obsolete time |
| A gym opens from 10:00 to noon and 15:00 to 17:00 with a lunch break. | Is there a break? | Open continuously from 10:00 to 17:00. | Flag the invented continuous interval |

Every model produced three supported answers, accepted the correct draft and flagged both incorrect drafts with a valid quote. The questions and passages were in Chinese. The test used the application's combined evidence and generation prompt, citation validation and strict review contract. Retrieval, web search and Streamlit rendering were excluded.

## Timing

We submitted each prompt concurrently to all five models, then waited for the group to finish. Each model had its own persistent HTTP session. The first generation request included connection setup. Times below are wall-clock seconds for complete responses. Each median covers three calls. Token totals include all six requests per model in this run only.

| TokenHub model | First generation | Median generation | Median review | Tokens |
| --- | ---: | ---: | ---: | ---: |
| deepseek-v4.1-flash | 6.071 | 1.312 | 1.304 | 3,972 |
| hy4-flash | 5.975 | 1.193 | 1.213 | 4,073 |
| kimi-k3.1-pro-highspeed | 8.261 | 2.588 | 2.265 | 4,920 |
| deepseek-v4-pro | 7.459 | 2.675 | 3.015 | 3,952 |
| minimax-m4 | 7.219 | 4.801 | 3.289 | 5,911 |

For both DeepSeek models and HY4 Flash we disabled thinking and used temperature 0.3. Kimi used low reasoning effort. MiniMax used its default sampling settings. Results depend on model settings, server load and the network. The small timing gap between the two Flash models is inconclusive.

## One paired application check

On a separate synthetic Saturday reading-room question, DeepSeek generation and self-review with separate connections took 6.129 + 4.814 seconds. DeepSeek generation and HY4 review reusing the same connection took 6.125 + 1.095 seconds. Both answers passed. This comparison changes both the reviewer and connection handling. It cannot isolate either effect or predict production latency. The application closes each connection pool at the end of a turn and keeps Tavily separate.
