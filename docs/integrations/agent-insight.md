# Agent Insight 宿主接入与验收状态

2026-12-08 已将同学的三个提交合入助手项目主分支。管理页已有独立问答对管理、待补充问题、文档详情及版本下载，聊天插件支持反馈备注。以[前端验收操作手册](../前端功能验收操作手册.md)为操作入口。

## 在上游宿主中加载插件

团队已有接入分支时，先使用该版本验收。使用我们评测资料对应的 [openEuler Agent Insight 上游版本 bfdd201](https://github.com/openeuler-mirror/agent-insight/commit/bfdd20131330c495707220dc11d7facc9795a3b4) 时，可在该宿主源码的根目录执行以下命令。命令假设两份仓库放在同一目录下。

~~~powershell
$patch = (Resolve-Path '../knowledge-assistant/docs/integrations/agent-insight-bfdd201.patch').Path
git apply --check $patch
~~~

检查成功后执行 `git apply $patch`。补丁在 `src/app/(main)/layout.tsx` 用 Next.js 的 Script 加载 `embed.js`，由脚本创建问答 iframe。宿主地址和助手地址可使用不同端口，iframe 内的 `/api` 请求由助手的 Vite 服务转给 FastAPI。

按[验收手册](../前端功能验收操作手册.md)启动服务并配置两个变量。

- `NEXT_PUBLIC_KNOWLEDGE_ASSISTANT_EMBED_URL` 指向浏览器能访问的 `embed.js` 地址。
- `NEXT_PUBLIC_KNOWLEDGE_ASSISTANT_KB_ID` 使用当前助手数据库的验收知识库 ID。

## 本轮实测与剩余验收

- 后端回归 114 项通过、1 项跳过。前端类型检查、构建、嵌入、文件管理和反馈回归均通过。
- 用独立数据库，经真实 Vite 代理和 FastAPI 验证了资料不足结果、反馈备注、待补充查询、问答对补录及复问检索、编辑版本冲突、旧版原件下载、删除后退出检索。这轮复问使用无密钥原文回退。
- 23 题开发集复跑，有答案题 Top-1 为 13/18、Top-5 为 17/18。5 道无答案题仍都有检索候选，最终拒答表现需用独立题验证。
- 补丁已通过固定上游提交的应用检查。真实 Agent Insight 页面启动、模型流式问答与引用，以及另一台电脑复现，仍待验收。
