<div align="center">
 
# Local Office Assistant · 内网办公助手
 
**A self-hosted AI office assistant that runs entirely inside your company network.**<br>
**一个完全运行在公司内网中的 AI 办公助手，数据不出内网。**
 
Email translation · Policy Q&A · Product Q&A · Company knowledge — powered by local LLMs via [Ollama](https://ollama.com).<br>
邮件翻译 · 规章制度问答 · 产品问答 · 公司知识 —— 基于 Ollama 本地大模型。
 
![Python](https://img.shields.io/badge/Python-3.8%2B-3776AB?logo=python&logoColor=white)
![Ollama](https://img.shields.io/badge/LLM-Ollama-000000)
![Dependencies](https://img.shields.io/badge/dependencies-zero-brightgreen)
![License](https://img.shields.io/badge/license-MIT-blue)
![Status](https://img.shields.io/badge/status-early%20development-orange)
 
</div>
 
---
 
## Why this project · 为什么做这个项目
 
Employees increasingly paste internal emails, specifications and documents into public AI websites. That content leaves the company and may be stored or used for model training by third parties. Many companies, especially manufacturers and SMEs, want the productivity of AI **without** that risk, but lack the engineering team to build a private solution.
 
越来越多的员工把内部邮件、规格书和文件粘贴到公开的 AI 网站上。这些内容一旦离开公司，就可能被第三方保存或用于训练模型。许多企业（尤其是制造业和中小企业）希望享受 AI 带来的效率，又不想承担这种风险，但往往没有能力自建私有方案。
 
**Local Office Assistant** is a ready-to-deploy answer: clone the repository, point it at a local Ollama server, and every employee gets an AI assistant in the browser. No data ever leaves the intranet.
 
**内网办公助手**就是一个可以直接部署的方案：克隆本仓库，连接内网的 Ollama 服务，员工即可在浏览器中使用 AI 助手，所有数据始终留在内网。
 
## Design principles · 设计原则
 
| | English | 中文 |
|---|---|---|
| 🔒 | **Nothing leaves the network.** No external APIs, no CDNs, no telemetry. The browser talks only to this server; this server talks only to your Ollama. | **数据不出内网。** 不调用外部 API，不加载外网 CDN，没有任何遥测。浏览器只访问本服务，本服务只访问你的 Ollama。 |
| 🧩 | **Zero dependencies.** Pure Python standard library. Works on offline servers: copy the folder and run. | **零依赖。** 只使用 Python 标准库，离线服务器拷贝文件夹即可运行。 |
| 👷 | **Built for non-technical staff.** Simple Chinese/English UI, one-click copy, clear error messages. | **为非技术员工设计。** 界面简洁、中英文友好，一键复制，出错提示清楚易懂。 |
| 📚 | **Company knowledge without training.** Answers are grounded in documents the company maintains, not in model fine-tuning. | **不训练也能懂公司。** 回答依据公司自己维护的资料，而不是微调模型。 |
| 🔁 | **Model-agnostic.** Swap models by editing one line of config. | **模型可替换。** 修改一行配置即可更换模型。 |
| 🧾 | **Transparent answers.** Every answer shows which glossary terms and documents it used. | **回答可追溯。** 每次回答都会列出用到的术语和参考文档。 |
 
## Features · 功能
 
| Module · 模块 | Description · 说明 | Status · 状态 |
|---|---|---|
| ✉️ **Email Assistant**<br>邮件助手 | Translate EN⇄ZH with auto-detection, write an English email from Chinese bullet points, polish English, summarize long threads.<br>中英互译（自动识别方向）、中文要点生成英文邮件、英文润色、长邮件摘要。 | ✅ Available<br>已完成 |
| 📖 **Knowledge Base**<br>公司资料库 | Admin console for glossaries (Excel/CSV), reference documents (Word/Excel/PDF/text) and company-wide writing rules. Enforced terminology + relevant passages are injected into every request.<br>管理后台：术语表（Excel/CSV）、参考文档（Word/Excel/PDF/文本）、全局写作要求。每次请求自动带入强制术语和相关段落。 | ✅ Available<br>已完成 |
| 💬 **Policy Q&A**<br>规章制度问答 | Chat with the employee handbook and internal regulations. Answers cite the exact clause and say "not found" instead of guessing.<br>以对话形式查询员工手册和规章制度，回答注明出处条款；找不到依据时明确说明，不编造。 | 🚧 Planned v0.3<br>规划中 |
| 🏭 **Product Q&A**<br>产品问答 | Answer questions about products, specs and models using brochures and datasheets, with source references; ideal for sales and customer-service staff.<br>依据产品手册和规格书回答型号、参数等问题，并给出来源，适合销售和客服人员。 | 🚧 Planned v0.4<br>规划中 |
| 📰 **Company Info & Updates**<br>公司信息与动态 | A maintained "company facts" and "latest news" board (with effective/expiry dates) so the assistant can answer basic and up-to-date questions that a local model cannot know.<br>可维护的“公司基本信息”和“最新动态”（含生效/过期日期），让助手能回答本地模型本身无法知道的公司基本情况和最新状况。 | 🚧 Planned v0.5<br>规划中 |
| 🔐 **Accounts & Audit**<br>账号与审计 | Optional login (local accounts / LDAP), per-department knowledge visibility, usage statistics without storing content.<br>可选登录（本地账号 / LDAP）、按部门控制资料可见范围、仅统计用量不保存内容。 | 🗓️ Later<br>远期 |
 
## How it works · 工作原理
 
```mermaid
flowchart LR
    U["Employee browser<br/>员工浏览器"] -->|intranet HTTP| S["Local Office Assistant<br/>Python server"]
    A["Admin<br/>管理员"] -->|upload / edit| KB[("Knowledge base<br/>资料库<br/>glossary · docs · rules · news")]
    S -->|"1. match terms<br/>2. retrieve passages"| KB
    S -->|"3. prompt + context"| O["Ollama<br/>local LLM"]
    O -->|streamed answer| S
    S -->|answer + sources| U
    subgraph Intranet["Company intranet · 公司内网"]
        U
        A
        S
        KB
        O
    end
```
 
**Why not fine-tune the model? · 为什么不微调模型？**
 
A local model knows nothing about your company, and it never will by itself: its knowledge is frozen at training time. Fine-tuning a model on company data is expensive, hard to update, hard to audit, and still prone to inventing facts. Instead, this project uses **retrieval-augmented generation (RAG)**:
 
本地模型本身不了解你的公司，它的知识在训练完成时就固定了。用公司数据微调模型成本高、难以更新、难以审查，而且仍然可能编造事实。因此本项目采用**检索增强生成（RAG）**：
 
1. **Glossary enforcement · 术语强制**: terms found in the input (Chinese or English, plurals and abbreviations included) are passed to the model as mandatory translations.<br>输入中出现的术语（中英文均可，支持复数和缩写）会作为必须遵守的译法交给模型。
2. **Passage retrieval · 段落检索**: documents are split into passages and indexed (BM25 with Chinese bi-grams today; optional local embedding models later). The most relevant passages are added as context.<br>文档被切分成段落并建立索引（目前为 BM25 + 中文二元切分，后续可选本地向量模型），最相关的段落作为背景交给模型。
3. **Company rules & updates · 公司规定与动态**: short, admin-maintained facts that apply to every request.<br>由管理员维护的简短事实，对每次请求生效。
 
Updating knowledge is as simple as uploading a new file. It takes effect immediately and survives model upgrades.
 
更新知识只需上传新文件，立即生效，换模型后依然可用。
 
## Quick start · 快速开始
 
**Requirements · 环境要求**: Python 3.8+, [Ollama](https://ollama.com) on the same server or reachable on the intranet. No pip packages are needed (optional: `pypdf` for PDF upload).
 
**环境要求**：Python 3.8 以上；同一台服务器或内网中可访问的 Ollama。无需安装任何 pip 包（可选：安装 `pypdf` 以支持上传 PDF）。
 
```bash
# 1. Pull a model · 下载模型
ollama pull qwen3:4b-instruct
 
# 2. Get the code · 获取代码
git clone https://github.com/<your-account>/local-office-assistant.git
cd local-office-assistant
 
# 3. Edit config.json — at least change admin_password · 修改配置，至少修改管理密码
 
# 4. Run · 启动
python3 server.py          # Windows: double-click start.bat · 双击 start.bat
```
 
Open `http://<server-ip>:8080` for employees and `http://<server-ip>:8080/admin` for administrators.
 
员工访问 `http://服务器IP:8080`，管理员访问 `http://服务器IP:8080/admin`。
 
For offline installation, firewall and auto-start instructions, see [docs/deployment.zh-CN.md](docs/deployment.zh-CN.md).
 
离线安装、防火墙和开机自启等详细说明见 [docs/deployment.zh-CN.md](docs/deployment.zh-CN.md)。
 
## Configuration · 配置
 
All settings live in `config.json` and can be overridden by environment variables (`OLLAMA_URL`, `OLLAMA_MODEL`, `PORT`, `DATA_DIR`, `ADMIN_PASSWORD`).
 
所有配置位于 `config.json`，也可以用环境变量覆盖（`OLLAMA_URL`、`OLLAMA_MODEL`、`PORT`、`DATA_DIR`、`ADMIN_PASSWORD`）。
 
| Key · 配置项 | Default · 默认 | Description · 说明 |
|---|---|---|
| `ollama_url` | `http://127.0.0.1:11434` | Ollama address · Ollama 地址 |
| `model` | `qwen3:4b-instruct` | Model name · 模型名称 |
| `listen_port` | `8080` | Web port · 网页端口 |
| `admin_password` | `change-me` | Admin console is disabled until changed · 修改前管理后台不可用 |
| `num_ctx` | `16384` | Context window · 模型上下文长度 |
| `max_input_chars` | `8000` | Max characters per request · 单次最大字数 |
| `ref_top_k` / `ref_max_chars` | `3` / `1800` | Passages per request and their total size · 每次参考的段落数与总字数 |
| `ref_min_score` | `3.0` | Relevance threshold for passages · 参考段落相关度门槛 |
 
## Model recommendations · 模型建议
 
| Use case · 场景 | Suggested · 建议 | Notes · 说明 |
|---|---|---|
| Email translation on CPU / small GPU<br>CPU 或小显存翻译 | `qwen3:4b-instruct` | Fast, good EN⇄ZH quality for everyday email. · 速度快，日常邮件中英互译效果好。 |
| Policy / product Q&A<br>制度与产品问答 | 7B–14B instruct models · 7B–14B 指令模型 | Better reasoning over long context. Test with your own documents before rollout. · 长文本理解更好，上线前请用自己的资料测试。 |
 
Hardware needs depend on the model and concurrent users. Pilot with one department first.
 
硬件需求取决于模型大小和同时使用的人数，建议先在一个部门试点。
 
## Roadmap · 路线图
 
- [x] **v0.1** Email translation web app · 邮件翻译网页
- [x] **v0.2** Knowledge base: glossary, reference documents, company rules, retrieval test · 资料库：术语表、参考文档、公司规定、检索测试
- [ ] **v0.3** Chat interface + policy Q&A with clause citations and "no answer found" handling · 对话界面 + 规章制度问答（引用条款，找不到依据时明确告知）
- [ ] **v0.4** Product Q&A from brochures and datasheets; document categories (policy / product / general); optional local embedding retrieval via Ollama · 基于产品手册和规格书的产品问答；资料分类；可选 Ollama 本地向量检索
- [ ] **v0.5** Company facts & news board with effective/expiry dates; FAQ with approved answers · 公司信息与动态（含有效期）；标准问答库
- [ ] **v0.6** Docker image, accounts (local / LDAP), department-level permissions · Docker 镜像、账号（本地 / LDAP）、部门权限
- [ ] **v1.0** Stable release with an evaluation set for translation and Q&A quality · 稳定版，附带翻译和问答质量评测集
 
## Project structure · 项目结构
 
```
local-office-assistant/
├─ server.py            HTTP server, routes, prompts · 服务入口、路由、提示词
├─ kb.py                Knowledge base: glossary matching, BM25 retrieval · 资料库：术语匹配、检索
├─ extract.py           Text extraction for docx / xlsx / pdf / txt · 文件文字提取
├─ config.json          Configuration · 配置
├─ static/
│  ├─ index.html        Employee UI · 员工页面
│  └─ admin.html        Admin console · 管理后台
├─ docs/                Deployment guide, glossary template · 部署文档、术语表模板
└─ data/                Runtime data, created on first start (git-ignored) · 运行数据，首次启动自动创建（不提交）
```
 
## Security notes · 安全说明
 
- Deploy on the intranet only; do not expose the service to the internet. · 仅在内网部署，不要暴露到公网。
- Keep Ollama bound to `127.0.0.1` when it runs on the same machine. · Ollama 与本服务同机时保持只监听 `127.0.0.1`。
- Email content is never written to logs; only the feature used and character counts are logged. · 日志不记录邮件正文，只记录功能类型和字数。
- Uploaded documents are stored under `data/`; restrict access to that folder and back it up. · 上传的资料保存在 `data/` 目录，请控制访问权限并定期备份。
- AI output can be wrong. Staff should review prices, quantities, dates and contract terms before sending. · AI 结果可能有误，涉及价格、数量、日期和合同条款的内容发送前请人工核对。
 
## FAQ · 常见问题
 
**Will our data be used to train a model? · 我们的数据会被用来训练模型吗？**<br>
No. Everything runs on your own servers and nothing is sent outside. The model is not fine-tuned on your data; documents are only used as reference at request time.<br>
不会。所有处理都在你自己的服务器上完成，不向外发送任何数据。模型也不会用你的数据微调，资料只在请求时作为参考。
 
**Can it answer questions about our latest company news? · 它能回答公司的最新情况吗？**<br>
Only what you put into the knowledge base. A local model has no internet access and no built-in knowledge of your company; the planned "Company Info & Updates" module makes keeping this current a simple admin task.<br>
只能回答资料库里有的内容。本地模型无法上网，也不了解你的公司；规划中的“公司信息与动态”模块会让维护最新信息变成简单的后台操作。
 
**Can I use a different model? · 可以换其他模型吗？**<br>
Yes. Any chat model available in Ollama works; change `model` in `config.json` and restart.<br>
可以。Ollama 中任何对话模型都可以使用，修改 `config.json` 中的 `model` 后重启即可。
 
## Contributing · 参与贡献
 
Issues and pull requests are welcome, especially real-world feedback on translation quality, document formats and deployment environments.
 
欢迎提交 Issue 和 Pull Request，特别欢迎关于翻译质量、文档格式和部署环境的实际反馈。
 
## License · 许可证
 
[MIT](LICENSE)
 
