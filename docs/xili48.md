# Xili Help Desk · 48-question model comparison

14 December 2026 · [Test questions](../evaluation/xili48.txt) · [Scored responses](../evaluation/xili48-results.jsonl) · [Offline scoring](../evaluation/xili48_report.py)

## What we tested

Each of five models answered 48 different questions once, then independently reviewed 48 fixed drafts in separate requests. This gives 480 scored responses. The same passages and drafts were used for every model. Each model saw 32 Chinese questions and 16 English questions. The 12 lookup, 12 applied and 24 challenge cases include version conflicts, a reversed shuttle, split hours, restrictive deadlines, conflicting sources, misleading comments and eight questions with insufficient evidence. All material is simulated or adapted for testing. Do not use the fixtures as campus notices.

## First response on fixed passages

| Model | Usable / 40 | Stopped despite evidence | Failed validation | Wrong or incomplete after checks | Cautious / 8 | Challenge / 24 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| deepseek-v4.1-flash | 34 | 0 | 6 | 0 | 8 | 19 |
| hy4-flash | 31 | 0 | 8 | 1 | 7 | 15 |
| minimax-m4 | 33 | 2 | 5 | 0 | 7 | 20 |
| deepseek-v4-pro | 26 | 6 | 6 | 2 | 8 | 15 |
| kimi-k3.1-pro-highspeed | 33 | 1 | 6 | 0 | 8 | 19 |

For the 40 answerable questions, a usable answer had to pass the app's citation, scope, language and explicit-fact checks and address the question correctly. The first four columns partition these 40. The eight insufficient-evidence cases count an explicit stop or a validated answer that correctly states the uncertainty. The challenge subset includes the final 16 answerable cases and all eight insufficient ones. It overlaps the other columns.

I evaluated the core meaning of each validated answer against the question and the supplied facts. Equivalent wording and concise answers count. When the question explicitly requires multiple facts, repeating a yes or no without them fails. The semantic labels are assistant judgments on this run only. They are not independent ratings by residents. Validation failures were counted separately without assuming all blocked drafts were wrong.

## Independent review

| Model | Accepted good / 24 | Correctly flagged bad / 24 | Bad drafts passed | Good drafts flagged | Invalid review / 48 |
| --- | ---: | ---: | ---: | ---: | ---: |
| deepseek-v4.1-flash | 24 | 21 | 2 | 0 | 1 |
| hy4-flash | 24 | 23 | 0 | 0 | 1 |
| minimax-m4 | 21 | 23 | 0 | 1 | 3 |
| deepseek-v4-pro | 24 | 17 | 7 | 0 | 0 |
| kimi-k3.1-pro-highspeed | 24 | 22 | 1 | 0 | 1 |

Every reviewer received the same fixed drafts with source IDs and original passages, without the gold label. We deliberately supplied flawed claims directly to the reviewer to test that stage in isolation. A flag needs a valid supporting excerpt and a reason within the app's length limit. Invalid responses count as neither successful flags nor approvals. Reviewer scores cannot be multiplied by writer scores to estimate production accuracy.

Case 35 deserves a caveat. Its positive draft uses the two prices together and abbreviates “no bundle discount” to “no discount.” MiniMax challenged both that wording and the cross-source arithmetic. The table retains the original positive label, but this objection is defensible.

## Performance

| Model | Answer p50 / p90, s | Review p50 / p90, s | API tokens in scored calls |
| --- | ---: | ---: | ---: |
| deepseek-v4.1-flash | 1.29 / 1.53 | 1.27 / 2.05 | 53,746 |
| hy4-flash | 1.25 / 1.84 | 1.30 / 1.68 | 55,143 |
| minimax-m4 | 4.09 / 14.04 | 3.93 / 12.44 | 107,598 |
| deepseek-v4-pro | 2.76 / 3.56 | 2.41 / 4.14 | 52,698 |
| kimi-k3.1-pro-highspeed | 2.55 / 4.36 | 2.21 / 3.26 | 66,882 |

Timing includes complete HTTP responses on two persistent connections per model, with up to ten calls in flight across providers. The 90th percentile uses the nearest rank. Network load, initial connections and decoding settings affect timing. MiniMax and Kimi used model-specific completion limits. Kimi used low reasoning effort. The two DeepSeek models and HY4 Flash used disabled thinking. Case 30 was repeated for all five models after a Unicode dash caused the language selector to omit the English instruction. Only the corrected ten requests are included. The extra ten also consumed tokens.

## Diagnostic cases

- **14 · Lunch at 13:30.** All five writers correctly concluded lunch had ended. All five first drafts failed because the checker required the student's arrival time to appear in the source. A safer next test would distinguish an attributed user input from a published opening time, while continuing to verify the comparison.
- **26 · Boarding at an intermediate stop.** The draft concluded a student arriving at 17:52 missed the bus because it left the origin at 17:50. The relevant stop is scheduled for 17:55. This tests whether a reviewer checks the relationship between a time and its stop.
- **34 · Working days.** With a Monday booking and weekends excluded, the previous working day is Friday. Both HY4 Flash and DeepSeek V4 Pro generated Thursday. A fluent answer can pass literal quote validation and still get the calculation wrong.

## Separate local retrieval test

[Twenty multi-topic questions](../evaluation/xili_multi.json) required two or three guide entries each. Before any translation or agent rewriting, the first three results contained every expected entry on 13/20 questions. The first six covered 17/20. There were three misses. A scripted second search found the missing entry in all three cases, but only the library and curfew case retained the other required entry. On the shuttle and sports questions, the newly retrieved evidence displaced a useful passage from the six-result window. The follow-up queries were written after observing the misses. This replay measures evidence retention only, without live model planning or external search.

## Reproduce

Run the following from the repository root with the project dependencies installed.

- `python -m evaluation.xili48_report` summarizes frozen labels and timings offline.
- `python -m evaluation.xili_multi` runs local keyword retrieval and three fixed follow-ups.
- `python -m evaluation.xili48 --live-output /tmp/xili48-new.jsonl` uses the configured Tencent TokenHub account and may incur charges. It requests 480 completions. Review new responses independently before computing semantic scores.

The comparison holds evidence fixed and excludes FAQ shortcuts, retrieval, translation, web calls and repairs. It estimates first-pass behavior on this small development set. It does not measure live-site end-to-end accuracy. The test files do not modify the deployed router.
