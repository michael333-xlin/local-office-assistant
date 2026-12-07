<div align="center">

# Local Office Assistant · 内网办公助手

**A self-hosted AI office assistant that runs entirely inside your company network.**<br>
**一个完全运行在公司内网中的 AI 办公助手，数据不出内网。**

![Python](https://img.shields.io/badge/Python-3.8%2B-3776AB?logo=python&logoColor=white)
![Ollama](https://img.shields.io/badge/LLM-Ollama-000000)
![Install](https://img.shields.io/badge/pip%20install-not%20needed-brightgreen)
![License](https://img.shields.io/badge/license-MIT-blue)
![Status](https://img.shields.io/badge/status-early%20development-orange)

</div>

## Why · 为什么

Employees often paste internal emails and documents into public AI websites, where the content may be stored or used for training. This project gives every employee an AI assistant in the browser, powered by a local model via [Ollama](https://ollama.com). Nothing leaves the intranet.

员工常把内部邮件和文件粘贴到公开的 AI 网站，内容可能被保存或用于训练。本项目基于 Ollama 本地模型，让员工在浏览器中使用 AI 助手，数据始终留在内网。

- **Private · 私有**: no external APIs, CDNs or telemetry · 不调用外部 API，不加载外网资源，无遥测
- **No installation · 开箱即用**: Python standard library plus bundled pure-Python libraries; no `pip install`, works offline · Python 标准库加随仓库附带的纯 Python 库，无需 pip 安装，可离线部署
- **No fine-tuning · 无需训练**: answers come from documents the company maintains · 回答依据公司维护的资料
- **Model-agnostic · 模型可替换**: change one line of config · 修改一行配置即可换模型

## Features · 功能

| Module · 模块 | Description · 说明 | Status · 状态 |
|---|---|---|
| **AI Assistant**<br>AI 办公助手 | Answers questions on leave, working hours, expenses, products, etc. from company documents. Sources and original files are shown only for documents the admin allows. Employees rate answers with thumbs up / down. Code blocks with copy, response time and token counts, file upload (PDF / Word / Excel / TXT, text only, not stored), and saved conversations in the browser with auto titles, pin, rename, export and delete. Memory: say "remember …" or add notes on the Memory page; answers show which memories were used, with a global and a per-conversation switch. Other useful details are suggested in the background and collected under "To confirm"; a small, skippable bubble asks at most once every few days, and nothing is saved until you choose.<br>依据员工手册、规章制度和产品手册回答问题。管理员可按文档决定是否显示来源和原文件。员工可对回答点赞或点踩。支持代码框和一键复制、显示用时与 token 数、上传文件提问（只提取文字，不保存文件），对话保存在本机浏览器，可自动生成标题、置顶、改名、导出、删除。记忆：对话里说“记住……”或在记忆页手动添加，回答下方标注用到了哪条记忆，可整体暂停或只对当前对话关闭。其他可能有用的信息会在后台提炼到“待确认”，攒够几条后用一个可跳过的小气泡合并提醒，几天最多一次，只有你选了才保存。 | Available · 已完成 |
| **Email Assistant**<br>邮件助手 | Two tabs: auto-translate (with an optional key-points summary), and email generation: write a new email from a prompt or reply to a customer email, with optional sender and customer details.<br>两个标签：自动翻译（可只看要点），邮件生成（按提示写新邮件或回复客户来信，可选填发件人和客户信息）。 | Available · 已完成 |
| **Spec Extractor**<br>规格书要点 | Upload a customer specification (PDF / Word, Chinese or English) and get a table of requirements, exportable to Excel.<br>上传客户规格书（PDF / Word，中英文均可），生成可导出 Excel 的要求清单。 | Available · 已完成 |
| **Knowledge Base**<br>资料库 | Admin console for documents, company info, glossary, email rules, skills, answer feedback and unanswered questions.<br>管理参考文档、公司信息、术语表、邮件要求、Skill，查看回答反馈和未答问题。 | Available · 已完成 |
| **Better Retrieval**<br>检索增强 | Hybrid search: keyword (BM25) plus local embeddings (`bge-m3` via Ollama), pure Python, falls back to keywords when the embedding model is unavailable. Next: article-level chunking, document categories, evaluation set.<br>混合检索：关键词（BM25）加本地向量（Ollama 的 `bge-m3`），纯 Python 实现，嵌入模型不可用时自动退回关键词检索。下一步：按条款切片、资料分类、评测题库。 | In progress · 进行中 |
| **Company News**<br>公司动态 | Dated announcements and approved FAQ answers.<br>带有效期的公司通知和标准问答。 | v0.6 |
| **Accounts**<br>账号权限 | Optional login (local / LDAP) and department permissions.<br>可选登录（本地 / LDAP）和部门权限。 | Later · 远期 |

## How it works · 工作原理

```mermaid
flowchart LR
    U["Employee browser<br/>员工浏览器"] --> S["Local Office Assistant"]
    A["Admin<br/>管理员"] -->|upload| KB[("Knowledge base<br/>资料库")]
    S -->|retrieve| KB
    S -->|prompt + context| O["Ollama<br/>local LLM"]
    O -->|answer| S
    S -->|answer + sources| U
    subgraph Intranet["Company intranet · 公司内网"]
        U
        A
        S
        KB
        O
    end
```

Instead of fine-tuning, each request is enriched with relevant passages from company documents (retrieval-augmented generation), plus enforced glossary terms for translation. Admins can add **skills**: when a question contains a trigger word, the assistant replies with a fixed template or follows the admin's guidance. Upload a new file and it takes effect immediately.

本项目不微调模型，而是在每次请求时附上公司资料中的相关段落（检索增强生成），翻译时还会强制使用术语表。管理员可添加 **Skill**：问题中出现触发词时，直接用预设模板回复，或按管理员的说明引导 AI 回答。上传新文件后立即生效。

## Quick start · 快速开始

Requirements · 环境要求: Python 3.8+, Ollama. PDF support is bundled in `vendor/` · PDF 读取组件已随仓库附带（`vendor/`）。

```bash
ollama pull qwen3:14b     # 16 GB+ RAM; smaller machines: qwen3:4b-instruct · 内存较小可用 qwen3:4b-instruct
ollama pull bge-m3        # optional, for vector search · 可选，向量检索用
git clone https://github.com/<your-account>/local-office-assistant.git
cd local-office-assistant
# create config.local.json with your admin_password (see Configuration) · 新建 config.local.json 写入管理密码（见“配置”）
python3 server.py        # Windows: start.bat
```

Open `http://<server-ip>:8080`. Upload documents at `/admin`.

访问 `http://服务器IP:8080`，在 `/admin` 上传资料。详细部署说明见 [docs/deployment.zh-CN.md](docs/deployment.zh-CN.md)。

## Configuration · 配置

Main settings in `config.json` (can be overridden by environment variables) · 主要配置（可用环境变量覆盖）:

| Key · 配置项 | Default · 默认 | Description · 说明 |
|---|---|---|
| `ollama_url` | `http://127.0.0.1:11434` | Ollama address · Ollama 地址 |
| `model` | `qwen3:14b` | Model name · 模型名称 |
| `think` | `false` | Thinking output of hybrid models such as Qwen3; `null` to omit · 混合推理模型的思考输出，`null` 为不传该参数 |
| `title_model` | (empty) | Model for chat titles; empty uses `model` · 生成对话标题的模型，留空则用 `model` |
| `embed_model` | `bge-m3` | Embedding model for vector search; empty for keyword-only · 向量检索的嵌入模型，留空则只用关键词检索 |
| `listen_port` | `8080` | Web port · 网页端口 |
| `admin_password` | `change-me` | Must be changed to enable admin · 修改后才能使用管理后台 |
| `record_questions` | `true` | Save question text for feedback and unanswered questions · 保存反馈和未答问题的提问原文 |

See `config.json` for retrieval and context settings · 检索与上下文等其他配置见 `config.json`。

Private settings such as `admin_password` can go in `config.local.json` (git-ignored), which overrides `config.json`:

管理密码等私有配置可写在 `config.local.json`（已在 .gitignore 中，不会提交），其中的项会覆盖 `config.json`：

```json
{ "admin_password": "your-password" }
```

## Roadmap · 路线图

- [x] v0.1 Email translation · 邮件翻译
- [x] v0.2 Knowledge base · 资料库
- [x] v0.3 Toolbox home + AI assistant · 工具箱首页 + AI 助手
- [x] v0.4 Feedback, skills, spec extractor, email assistant · 回答反馈、Skill、规格书要点、邮件助手
- [ ] v0.5 Better retrieval · 检索增强（in progress · 进行中）
  - [x] qwen3:14b as default model, thinking disabled · 默认模型改为 qwen3:14b，关闭思考输出
  - [x] Hybrid keyword + vector search with `bge-m3` · 关键词 + 向量混合检索
  - [x] Chat: code blocks, file upload, saved conversations, auto titles, usage stats · AI 助手：代码框、文件上传、对话记录、自动标题、用量统计
  - [x] Memory (phase 1): manual edit, explicit "remember", source shown, pause switches · 记忆第一期：手动增删改、明说时记住、标注来源、暂停开关
  - [x] Memory (phase 2): background suggestions, merged reminder bubble, to-confirm list · 记忆第二期：后台提炼候选、合并提醒气泡、待确认列表（阈值见 `config.json` 的 `memory_remind_*`）
  - [x] Private settings in git-ignored `config.local.json` · 私有配置放在不提交的 `config.local.json`
  - [x] Safe rendering: all untrusted content escaped, including inside HTML attributes · 安全渲染：所有外来内容一律转义（包括放进 HTML 属性的内容）
  - [ ] Article-level chunking · 按条款切片
  - [ ] Retrieval evaluation set (keyword vs hybrid) · 检索评测题库（关键词与混合检索对比）
  - [ ] Optional deep-thinking toggle · 可选的深度思考开关
- [ ] v0.6 Company news & FAQ · 公司动态与标准问答
- [ ] v0.7 Docker, accounts & permissions · Docker、账号与权限

## Security · 安全

Deploy on the intranet only. The server log never contains chat or email content, and files sent to the spec extractor are not stored. To help admins improve the knowledge base, rated answers and unanswered questions are saved with the question text in `data/`; set `record_questions` to `false` to turn this off, or clear the records in the admin console. Uploaded documents, including original files, are stored in `data/`; restrict access and back it up. Employees can open original files only for documents whose sources are shown. Files uploaded in the AI assistant are read for text only and not stored; chat history is kept only in each employee's browser. Model output, document text, file names and imported data are always escaped before being shown, so HTML or scripts hidden in a document, email or specification are displayed as plain text and never run in the browser. AI answers may be wrong; verify important details.

仅在内网部署。运行日志不记录对话和邮件内容，规格书要点上传的文件不会保存。为便于管理员补充资料，员工评价过的回答和未答出的问题会连同提问原文保存在 `data/`，可将 `record_questions` 设为 `false` 关闭，也可在后台随时清空。上传的资料（含原文件）保存在 `data/` 目录，请控制权限并定期备份。只有设置为显示来源的文档，员工才能打开原文件。AI 助手中上传的文件只提取文字，不会保存；对话记录和记忆只保存在员工自己的浏览器中，记忆只在提问时随请求临时使用，服务器不保存、日志不记录；自动提炼只把员工本轮的话发给本机模型，结果直接返回浏览器，服务器同样不保存。模型输出、文档内容、文件名和导入的数据在显示前一律转义，资料、邮件或规格书里夹带的 HTML 或脚本只会显示为普通文字，不会在浏览器中执行。AI 回答可能有误，重要信息请人工核对。

## License · 许可证

[MIT](LICENSE). Bundled third-party libraries keep their own licenses, see [vendor/README.md](vendor/README.md) · 随附的第三方库沿用各自许可证，见 [vendor/README.md](vendor/README.md)。
