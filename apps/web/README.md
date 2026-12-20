# 网页问答插件前端

本目录是 `knowledge-assistant` 的前端工程，使用 React、TypeScript 和 Vite，包含可嵌入普通网页的桌面聊天插件，以及独立的知识库文件管理页。

当前已接通本地后端：点击发送后优先调用千问问答接口，显示回答和引用；后端没有配置模型密钥时，自动显示检索到的原文，并明确标注“尚未生成答案”。本项目当前不做移动端。

## 本地使用

1. 按[两端联调](#两端联调windows-powershell)启动后端和前端。首次安装依赖见[启动与环境准备](文件管理页接入说明.md#启动)。
2. 打开本地[文件管理页](http://127.0.0.1:5173/files.html)，创建或选择知识库，点「添加文件」导入资料，确认文件状态为「可检索」。
3. 点页头「前往问答演示」，打开右下角的知识助手并提问。带回答编号的结果可以点「有用」或「无用」直接提交，也可以点「添加备注」同时提交评价和备注。直接改选会保留已保存的备注，提交失败时可以重试。仅展示检索原文的结果没有反馈入口。

## 记录在哪里

| 记录 | 查看与存储 |
| --- | --- |
| 当前标签页的对话 | 刷新后在同一标签页重新打开同一知识库的插件，即可恢复已完成的对话、引用和已提交的反馈。记录存在浏览器的 `sessionStorage`，由标签页、宿主来源和知识库隔离。「新对话」清空当前会话，后端已保存的回答和反馈仍可查询。 |
| 待补充问题 | 在文件管理页选中对应知识库，点「待补充问题」。这里列出资料不足或收到无用反馈的回答，可以展开引用、查看备注，并把原问题带入问答对录入表单。 |
| 后端回答与反馈 | 在后端 [FastAPI 文档](http://127.0.0.1:8000/docs)执行 `GET /api/knowledge-bases/{kb_id}/answer-records`。使用 `needs_review=false` 查看该知识库的完整记录，结果按页返回。默认数据库是仓库根目录下的 `storage/knowledge.sqlite3`，包含 `answer_records` 和 `answer_feedback` 两张表。设置 `KNOWLEDGE_ASSISTANT_DB` 时使用该变量指定的数据库。 |

## 文件管理前端

打开 `/files.html` 可创建和切换知识库、查看真实文件列表、上传 UTF-8 MD/TXT、DOCX、XLSX 和文本型 PDF、删除文件、搜索筛选、查看版本和检索状态。再次上传同路径文件时，由后端判断更新或跳过，也可恢复已删除文件；刷新页面后读取后端保存的数据。文件管理和本地检索不需要模型 API Key。

“添加文件”位于文件列表搜索筛选行的右侧。知识库选择通过 URL 的 `kbId` 保留，管理页与问答演示页往返使用同一个知识库。后端不可用时显示错误和重试入口，不回退到演示数据。

- [文件管理页接入说明](文件管理页接入说明.md)：环境准备、两个终端的启动方法、使用流程和当前限制。
- [前端接口说明](前端接口说明.md)：前端提供的页面、脚本、配置和事件，以及前端调用的后端接口。
- [问答对管理入口说明](../../docs/问答对管理入口说明.md)介绍网页操作和 API 调用示例。
- [前端功能验收操作手册](../../docs/前端功能验收操作手册.md)提供 Windows 启动步骤、测试资料和手工验收用例。

文件详情可预览提取文本、切换版本并下载原件。选定当前知识库后，可在「上传文件」「问答对」「待补充问题」「历史回答核验」之间切换。「问答对」页显示问题原文、版本和检索状态，支持录入、编辑、查看详情和删除。如果打开编辑器后有人先保存，页面会保留草稿。点「加载最新内容」查看对方的版本，再选择采用最新内容或保留草稿继续修改。管理员可在「待补充问题」查看资料不足或收到无用反馈的回答，并将问题带入问答对表单。

删除需在弹窗中确认，收到后端成功响应后刷新列表；请求失败保留错误提示，删除成功但列表刷新失败时会明确区分，避免重复删除。旧版 DOC/XLS 需先转换，扫描 PDF 需先 OCR，加密 PDF 需先解除保护；Excel 公式只读取已缓存的结果。

### 历史回答核验

1. 在 `/files.html` 选择知识库，点击「历史回答核验」。进入页面或点击「刷新检查」时只检查引用和检索结果，不调用模型。上方显示全库统计，筛选、排序和勾选只作用于当前页，可选每页 10 或 20 条。
2. 点击「查看详情」对照原回答、引用变化和当前候选片段。展开引用后可查看对应文件版本。原文件删除后仍可阅读保存的片段。风险等级反映证据变化，无法直接说明原回答是否正确。
3. 点击「重新核验」生成一条候选回答，或勾选后点击「批量核验」并确认。生成可能产生模型费用。批量默认复用当前版本待审核和已通过的结果，可单独重试失败项。单条重新核验会发起新一轮，响应中断后请先检查核验历史。
4. 从「核验历史」切换记录。仅当前知识库版本的待审核记录可通过或驳回，备注最多 2000 字。审核决定保存后不可改写。知识库有更新时，旧结果可能过期，需重新核验。
5. 点击「补录问答对」核对问题和答案，手动保存后才写入知识库。资料不足或需澄清时仅预填问题。需要修改既有条目时，到「问答对」中编辑。

「对照实验」展示[项目实施说明](../../docs/创新功能实施与前端对接说明.md)第 11–12 节的固定开发集结果和仓库中[已保存的模型实验数据](../../evals/agent_insight/live_impact_results.json)。打开窗口不发起新的实验，也不会混入当前知识库的统计。开发和构建时需保留仓库内的评测数据文件。

## 两端联调（Windows PowerShell）

在仓库根目录打开两个终端。每条命令单独输入并按回车；不要把 `cd` 和下一条命令接在同一行：

```powershell
# 终端 1：后端；交互输入 API Key 时不会回显或保存
cd apps/api
& ..\..\.venv\Scripts\python.exe -m app.dev_server

# 终端 2：前端
cd apps/web
pnpm.cmd dev
```

如果只想检查检索链路，不调用付费模型，终端 1 改用 `-m app.dev_server --without-model`。打开 `http://127.0.0.1:5173/?kbId=本机知识库ID`，点击右下角按钮提问。知识库 ID 用后端终端中的 `python -m app.cli kb list` 查看。启动时按密钥管理页选择地域（1 北京、2 新加坡、3 美国、4 中国香港），然后在终端隐藏输入密钥；也可用 `--region beijing` 等参数跳过地域选择。后端终端会打印请求路径、命中片段数、回答状态和引用数，不打印密钥或问题正文。演示库可问“Agent Insight 如何管理实验？”；每次提问会调用模型并产生费用。

Vite 开发服务和 `pnpm preview` 均将 `/api` 转发到 `127.0.0.1:8000`；浏览器分别访问前端服务的端口。两端停止均按 `Ctrl+C`。构建后的静态文件不自带服务器端代理，实际部署仍需配置同源转发。

## 目录结构

```text
web/
├─ README.md
├─ index.html               # 普通网页宿主演示，通过 embed.js 加载插件
├─ files.html               # 独立知识库文件管理入口
├─ widget.html              # iframe 内的 React 页面入口
├─ public/embed.js          # 独立加载脚本，生产构建时保留固定文件名
├─ src/
│  ├─ main.tsx              # 界面组件、状态、消息通信与焦点管理
│  ├─ answer-feedback.tsx   # 回答评价和备注交互
│  ├─ feedback-api.ts       # 回答反馈请求
│  ├─ conversation.ts       # 对话会话存储
│  ├─ style.css             # 插件样式
│  └─ features/file-management/ # 管理页、上传弹窗、请求层、类型和独立样式
├─ scripts/check-embed.mjs  # 加载脚本的轻量边界检查
├─ package.json
├─ pnpm-lock.yaml           # 依赖锁文件
├─ pnpm-workspace.yaml      # 本工程的 pnpm 配置
├─ tsconfig.json
└─ vite.config.ts           # 演示页、管理页、插件页及本地 API 代理
```

组件职责：

| 组件 | 职责 |
|---|---|
| `App` | 展开状态、宿主消息通信、Esc 关闭与焦点恢复 |
| `Launcher` | 右下角悬浮入口 |
| `ChatPanel` | 面板标题、关闭按钮和内容布局 |
| `WelcomeState` | 欢迎图标、标题与说明 |
| `Composer` | 输入区、发送按钮和键盘快捷键 |

## 环境准备

已有开发记录使用 Node.js 24.22.1、pnpm 11.25.0，项目依赖由 `pnpm-lock.yaml` 固定。前端不需要 Python 虚拟环境。

先确认终端可以运行以下命令：

```shell
node --version
pnpm --version
```

若命令不可用，先在自己的环境中准备 Node.js 和 pnpm，再重新打开终端。本工程不依赖个人电脑的盘符、用户名或编辑器缓存路径。

## 本地开发

从 `knowledge-assistant` 仓库根目录运行：

```shell
cd apps/web
pnpm install --frozen-lockfile
pnpm dev
```

打开终端显示的地址，通常为 `http://127.0.0.1:5173/`，点击右下角按钮查看插件。按 `Ctrl+C` 停止服务。若已进入本目录，直接执行安装和启动命令即可。

Windows PowerShell 中若 `pnpm` 被解析为不可执行的脚本，可以使用 `pnpm.cmd` 替代。

## 检查、构建与预览

以下命令均在本目录执行：

| 命令 | 作用 |
|---|---|
| `pnpm typecheck` | 执行 TypeScript 类型检查，不生成构建产物 |
| `node --check public/embed.js` | 检查加载脚本语法 |
| `node scripts/check-embed.mjs` | 检查重复加载、子路径解析、消息过滤、卸载和重新挂载 |
| `node scripts/check-file-management.mjs` | 检查上传格式、路径、大小、目录文件名、204 删除与逐文件结果处理 |
| `node scripts/check-answer-feedback.mjs` | 检查评价与备注请求、空 204 响应、错误状态及断网 |
| `node scripts/check-answer-impact.mjs` | 检查历史核验六个接口、筛选排序、审核条件、批量边界和错误提示 |
| `pnpm build` | 生成生产静态文件到 `dist/` |
| `pnpm preview` | 预览已经生成的生产静态文件 |

生产预览需先构建，再运行预览命令；地址以终端输出为准。页面必须通过 HTTP(S) 服务访问，不能直接双击 HTML 文件代替运行。

构建可能提示演示页中的普通 `embed.js` 无法作为模块打包。该脚本有意保持独立，由 Vite 原样复制到 `dist/`，不能直接给它添加 `type="module"`，因为加载逻辑使用 `document.currentScript` 定位自身地址。

轻量检查使用模拟宿主，不替代真实浏览器、实际网站或 Agent Insight 的交互验证。`node_modules/`、`.pnpm-store/` 和 `dist/` 是本地生成目录，已通过 `.gitignore` 排除。

## 嵌入普通网页

加载关系：

```text
宿主页 → embed.js → iframe（widget.html）→ React 插件界面
```

将 `dist/` 全部文件放到可访问的静态目录，保留 `embed.js`、`widget.html` 与 `assets/` 之间的目录关系。宿主添加一条脚本标签，并把示例地址替换为实际的插件地址：

```html
<script src="https://example.com/knowledge-assistant/embed.js" data-kb-id="kb_本网站的知识库ID" defer></script>
```

每个宿主网页在 `data-kb-id` 中配置**它要查询的一个知识库**。ID 由该环境的建库/列库接口取得；不同电脑的本地数据库会产生不同 ID，不要把某个人电脑的真实 ID 提交到仓库。加载脚本会把 ID 传到 iframe 的 `widget.html?kbId=...`；插件页面使用该 ID 请求后端；没有 ID 就不发送请求。知识库 ID 只是路由参数，不是访问凭证。

本目录的演示页可以用 `http://127.0.0.1:5173/?kbId=你的本机知识库ID` 测试配置，不用编辑共享文件。这个查询参数**只用于演示页**；真正接入其他网站时在脚本标签设置 `data-kb-id`。

宿主不需要安装 React。加载脚本会根据自身地址找到同目录的 `widget.html`，支持静态资源部署到子路径。iframe 隔离内部样式，外围容器使用 Shadow DOM；重复加载只保留一个实例。宿主需允许加载相应脚本和 iframe。

插件首次加载和刷新后默认收起，展开区域约为 380 × 600 像素。较小桌面窗口会约束尺寸。支持关闭按钮、悬浮按钮收起和 Esc，收起后焦点回到入口。

宿主与插件通过 `knowledge-assistant:state` 消息同步展开状态，校验来源窗口、origin 和布尔状态。该通信只控制界面，不是问答 API。

### 单页应用卸载

宿主页离开对应布局时，可以向插件容器发送卸载事件：

```javascript
document
  .getElementById('knowledge-assistant-embed')
  ?.dispatchEvent(new Event('knowledge-assistant:dispose'));
```

该事件会移除容器和消息监听。再次挂载时需重新加载接入脚本。

## Agent Insight 接入说明

1. 启动助手后端和 Web 前端。通过 `/files.html` 创建或选择一个已导入资料的知识库，从地址栏复制 `kbId`。需要检查生产构建时，在 Web 前端运行 `pnpm.cmd build` 和 `pnpm.cmd preview`，此时插件地址通常使用 `4173` 端口。
2. 在 Agent Insight 的启动终端设置以下环境变量，再按宿主的启动说明运行。两个值都已设置时，主布局加载插件。替换示例端口和知识库 ID 后重启宿主。

   ```powershell
   $env:NEXT_PUBLIC_KNOWLEDGE_ASSISTANT_EMBED_URL = 'http://127.0.0.1:5173/embed.js'
   $env:NEXT_PUBLIC_KNOWLEDGE_ASSISTANT_KB_ID = 'kb_本机知识库ID'
   ```

3. 打开 Agent Insight 主界面，点右下角的知识助手。在两个主界面路由间切换，检查悬浮入口及已完成的对话仍可用。对同一知识库验证流式文案、引用展开、追问和反馈。

宿主接入点为 `src/app/(main)/layout.tsx` 和 `src/components/shell/KnowledgeAssistantPreview.tsx`。`embed.js` 根据自身 URL 加载同来源的 iframe。该 iframe 向助手服务发起同源 `/api/knowledge-bases/...` 请求，本地由 Vite 转发给 FastAPI。团队共用环境需替换为浏览器可访问的 HTTPS 助手地址，并在该来源配置 `/api` 转发及允许宿主嵌入的安全策略。

## 后端对接边界

后端位于同一仓库的 `apps/api/`，与前端分别运行。前端调用 `POST /api/knowledge-bases/{kb_id}/answers/stream`，逐段显示正文，收到最终结果后显示完整答案和引用。后端返回 503（缺少模型密钥）时，改用 `POST /api/knowledge-bases/{kb_id}/questions` 展示原文。Vite 开发服务把 `/api` 代理到本机 `http://127.0.0.1:8000`；此代理不适用于构建后的生产部署。

管理页调用知识库创建和列表、文档列表、详情、下载、上传、删除、问答对新增与编辑及回答记录接口。聊天插件使用流式最终结果的 `answer_id` 提交反馈。请求与响应字段、上传结果语义及错误处理见 [前端接口说明](前端接口说明.md)。

已有建库、上传、文档列表和删除接口见 [后端接口约定](../../docs/api/knowledge-base-v1.md)。插件将最近三轮已完成请求的用户问题作为 `history`，按从旧到新排序。流式回答与 503 检索回退传递相同历史，后端依靠显式指代词理解追问。 [多轮追问接口](../../docs/api/answer-generation-v1.md#多轮追问)

收起或刷新会中断正在生成的回答，生成中的内容和未提交的草稿不进入恢复记录。

模型调用及密钥由后端负责；浏览器端传问题、最近用户问题历史和知识库 ID。
