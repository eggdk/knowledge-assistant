# Knowledge Assistant

BUAA course project: an embeddable knowledge-base Q&A assistant.

## 本地使用与记录

- [启动和使用前端](apps/web/README.md#本地使用)包含前后端启动命令，以及从导入资料到提问和提交反馈的步骤。
- [查看反馈与记录](apps/web/README.md#记录在哪里)说明「待补充问题」入口、完整回答记录的查询方式和本地存储位置。
- [动态知识核验实施与前端对接](docs/创新功能实施与前端对接说明.md)包含历史回答影响检测、风险分级、后台扫描、批量核验、审核接口和对照实验。

## 课程交付材料（2026-12-22）

- [交付材料索引](docs/交付材料索引.md)：先看这一页，快速定位报告、测试、实验、PPT 与复现脚本。
- [课程报告](docs/课程报告.pdf)（[Markdown 源](docs/课程报告.md)）：27 页，含摘要、架构、实现、测试、实验、不足与附录。
- [零基础使用手册](docs/零基础使用手册.md)：用大白话全面介绍产品、概念、全部功能和详细图文操作，适合第一次接触项目的同学边看边点。
- [正式测试报告](docs/正式测试报告.pdf)：119 项后端通过、1 项符号链接限制跳过；前端检查与八项验收口径。
- [实验结果与复现说明](docs/实验结果与复现说明.pdf)与[结构化结果工作簿](docs/正式测试与实验结果.xlsx)：检索、40 题离线、50 题 × 3 场景扩展真实模型验证的全套图表和来源；包含初版 72.09% 与同集降噪后 93.94% 两个口径。
- [答辩演示](docs/答辩演示.pptx)（[PDF 预览](docs/答辩演示.pdf)）：19 页技术增强极简版，按 11:30—12:00 课堂要求设计：问题→功能→Agent Insight 现场演示→后端/前端实现→实验→创新 v1→v2 的单线叙事；新增前端、数据构造、v1→v2 三页深挖；[答辩讲稿与演示手册](docs/答辩讲稿与演示手册.md)提供 11 分 40 秒排练讲稿、评分对照、演示流程与高频问答；[后端技术讲稿](docs/后端技术讲稿.md)供不熟悉后端的队友配合。
- [H2 独立留出验证](docs/独立留出验证方案.md)：已执行 **100 道新题 × 4 个新场景 = 400 对、500 次有效调用**；TP 80 / FP 1 / FN 0，查准率 **98.77%**、召回 **100%**、F1 **99.38%**；冻结规则后未再调参。详细结果见[实验结果与复现说明](docs/实验结果与复现说明.pdf)与 [live_impact_holdout_summary.json](evals/formal_results/live_impact_holdout_summary.json)。
- [H2 独立留出验证工作簿](docs/H2独立留出验证结果.xlsx)：总体/分场景/置信区间/质量审计和 400 行逐题配对。

本轮分析基于本地 `main@2182868`。分析时该分支比 `origin/main` 多 2 个提交；本地代码为准，推送前需先解决当前电脑的 GitHub 认证。

New to this repository? Start with the Chinese
[project architecture map](docs/learning/00-project-architecture.md), then follow the
[A-role learning path from zero](docs/learning/00-from-zero-to-current.md).
For the current backend handoff, read the [November 18 update](docs/2026-11-18-backend-handoff.md).
For both sides' completed work, remaining requirements, and API handoff, read the
[team progress checklist](docs/2026-12-03-team-progress-and-requirements.md).

This repository has a **local directory import and file-upload API**, a
traceable keyword retrieval baseline, and an embeddable web widget connected to
the local answer API. The backend also accepts a question and returns matching source
passages through [the question API v1](docs/api/question-retrieval-v1.md).
An optional [Qwen answer API](docs/api/answer-generation-v1.md) now generates a
grounded answer from those passages when a backend `DASHSCOPE_API_KEY` is
configured. It checks that cited passages came from the retrieval result;
answer correctness still needs evaluation. The widget supports streamed answers,
up to three previous user questions for simple follow-ups, and expandable source
passages. Users can rate an answer directly or add an optional comment. Completed
conversations and saved feedback can be restored after refreshing the same browser tab.
The file management page supports document preview and version downloads, QA entry
and editing with version checks, and review of insufficient or negatively rated answers.
The companion Agent Insight checkout loads the widget from a configured assistant URL
and knowledge-base ID. See the [host setup](apps/web/README.md#agent-insight-接入说明).
When no model key is set, the widget shows retrieved passages.
For a capped three-question real-model check on public Agent Insight docs,
follow [the Qwen smoke-test lesson](docs/learning/10-real-qwen-smoke.md).

## Backend setup (Windows PowerShell)

Use Python 3.12. From the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r apps/api/requirements.txt
Set-Location apps/api
& ..\..\.venv\Scripts\python.exe -m pytest
& ..\..\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Open <http://127.0.0.1:8000/health> to check the API, or
<http://127.0.0.1:8000/docs> to see FastAPI's interactive API documentation.
Use `Ctrl+C` to stop the server.

The `/docs` page lets you create a knowledge base and upload MD, TXT, DOCX,
XLSX, and text-based PDF files
without a separate frontend. See [Backend lesson 03](docs/learning/03-web-upload-api.md)
for a guided walkthrough and the [A/B API handoff](docs/api/knowledge-base-v1.md)
for exact requests and responses. Upload and document-list responses now report
`searchable` from current-version chunks. This indicates retrieval readiness,
not model availability or guaranteed answer quality. Read the
[November 10 backend update](docs/learning/11-search-status-and-retrieval-diagnostics.md)
for the exact meaning and a reproducible broad-question retrieval failure.
The [broad-question retrieval fix](docs/learning/12-broad-question-retrieval-fix.md)
now recovers all three diagnostic passages in Top-5 while preserving the original
development-set answer ranks; real-model answer quality still needs review.
The [chunk-boundary update](docs/learning/13-complete-chunk-boundaries.md)
uses `mdtxt-v2` to preserve nearby list/sentence starts and ordinary ASCII words.
Existing databases need `python -m app.cli chunks rebuild --kb YOUR_KB_ID` from
`apps/api` before the new strategy can retrieve their stored text. This rebuild
preserves original files and document versions; restart an existing API process
after updating its code.

## Local directory import

From `apps/api`, create a knowledge base and copy its printed `kb_...` ID:

```powershell
& ..\..\.venv\Scripts\python.exe -m app.cli kb create --name "Course demo"
& ..\..\.venv\Scripts\python.exe -m app.cli kb list
& ..\..\.venv\Scripts\python.exe -m app.cli import --kb YOUR_KB_ID --dir ..\..\examples\sample_docs
& ..\..\.venv\Scripts\python.exe -m app.cli docs list --kb YOUR_KB_ID
& ..\..\.venv\Scripts\python.exe -m app.cli chunks list --kb YOUR_KB_ID
& ..\..\.venv\Scripts\python.exe -m app.cli search --kb YOUR_KB_ID --query "自动回答问题"
```

The team chose to keep original files by default: exact source bytes are saved
inside the local SQLite database alongside parsed text and source path. An
explicit `--originals skip` is available for a special import where no original
copy is wanted. Runtime data is saved in ignored `storage/`; do not commit
private documents or the database.

The `.venv/` directory is local to each developer and must not be committed.
SQLite is used for knowledge bases, documents, and active document versions.
Missing files from a later partial import are never deleted automatically.

## Project decisions

See [the first backend decision record](docs/decisions/0001-backend-foundation.md)
for confirmed choices and remaining questions.
See [the import decision record](docs/decisions/0002-local-import.md)
for file identity, versioning, and original-copy policy.
For a plain-language walkthrough of the first request and tests, read
[Backend lesson 01](docs/learning/01-backend-foundation.md).
For the import flow and commands, read
[Backend lesson 02](docs/learning/02-local-import.md).
For the next search-preparation step, read
[Backend lesson 04](docs/learning/04-text-chunks.md) and
[chunking decision 0004](docs/decisions/0004-mdtxt-chunking.md).
For the first CLI-only retrieval baseline, read
[Backend lesson 05](docs/learning/05-keyword-search.md) and
[retrieval decision 0005](docs/decisions/0005-keyword-baseline.md).
To measure its actual misses and false matches on a small, fictional dataset,
run `python -m app.evaluation` from `apps/api` and read
[Backend lesson 06](docs/learning/06-retrieval-evaluation.md). The demo labels
are separate from the imported documents; the results are not a course-quality
claim or evidence that end-user answering is ready.
For a first run on pinned public Agent Insight user-guide documents, run
`python -m app.evaluation --dataset ../../evals/agent_insight` from `apps/api`.
Read [Backend lesson 07](docs/learning/07-agent-insight-real-docs.md) and
[the source manifest](evals/agent_insight/SOURCE.md) for provenance, scores,
and the important limitation that the course task did not specify a particular
Agent Insight repository version.
The local CLI keyword ranker now combines the original Chinese bigram channel
with a pinned local `jieba` search-word channel. Read
[Backend lesson 08](docs/learning/08-local-retrieval-improvement.md) and
[decision 0006](docs/decisions/0006-local-hybrid-keyword-search.md) for the
before/after evaluation and remaining misses. This is still diagnostic
retrieval, not a user-facing answer feature.
