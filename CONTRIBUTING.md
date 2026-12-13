# 参与西丽小灵通 · Contributing to Xili Help Desk

[中文首页](README.md) · [English overview](README.en.md) · [Issues](https://github.com/zhaoqda/agentic-rag-demo/issues)

## 补充或更正校园信息

如果你只想指出一次回答的问题，可以在网页里选择「评价这条回答」。默认评价只保留在当前会话。另选「匿名分享这条反馈」后，维护系统才会收到分类计数。

如果你希望维护者看到一项具体更正，请在 [Issues](https://github.com/zhaoqda/agentic-rag-demo/issues) 提供可公开的信息。写明以下四点即可。

- 需要修正的条目编号或问题原句，去掉身份信息。
- 适用校区、楼栋、方向、时间和例外情况。
- 当前说法、建议修改内容和公开出处。实地观察请写明观察日期。
- 最后核对日期。若知道规定的生效日期，请单独注明。

请勿公开个人信息、群聊截图、校内访问凭据、私人通知或含密钥的日志。可用[采集表](campus/contributions.csv)整理多项更正。涉及规定时优先核对适用的校方文件，保留住户观察的范围与日期。

## 修改资料或代码

1. 按[本地运行说明](README.md#本地运行)安装依赖。请从最新 `main` 开始，向 `main` 提交 Pull Request。
2. 更新[基础指南](campus/guide.html)时保留已有的 `data-entry-id`。补充文件放入 [campus/sources](campus/sources/)。参考[官方记录样例](campus/sources/official.json)，仅对地点、事项和适用条件相同的值使用同一 `entry` 和 `field`。
3. 如果引文发生变化，逐条核对受影响的[中英文 FAQ](campus/faq.json)。确认两种语言都符合原文后，按[版本更新说明](docs/xili-next.md)更新对应摘要的 revision。
4. 修复问题时补一条最小复现用例。提交说明请列出修改前后的行为、验证命令和仍有疑问的地方。请勿上传真实凭据或私有数据库。

## Reporting a correction in English

Use [Issues](https://github.com/zhaoqda/agentic-rag-demo/issues) for a public correction. Include the entry ID or a sanitized question, the relevant campus and building, the proposed wording, a public source or first-hand observation, and the date checked. State the effective date separately if known. Keep sensitive and restricted material out of the report.

For a code or content change, start from `main` and open a pull request against it. Preserve existing entry IDs and review both language versions of any affected FAQ before updating its revision. Include a small regression test and describe what changed. See [setup instructions](README.en.md#run-locally).

## 提交前验证 · Offline checks

```bash
python -m unittest discover
python -m evaluation.guide_health
python -m evaluation.xili_multi
```

[检索与复核](docs/campus-accuracy-phase1.md) · [维护与回退](docs/self-evolution.md) · [Model evaluation](docs/xili48.md)
