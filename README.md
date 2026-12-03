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
| **AI Assistant**<br>AI 办公助手 | Answers questions on leave, working hours, expenses, products, etc. from the handbook, policies and brochures, with source citations.<br>依据员工手册、规章制度和产品手册回答请假、作息、报销、产品等问题，并注明出处。 | Available · 已完成 |
| **Email Assistant**<br>邮件翻译 | EN⇄ZH translation, write English emails from Chinese notes, polish, summarize.<br>中英互译、中文要点写英文邮件、润色、摘要。 | Available · 已完成 |
| **Knowledge Base**<br>资料库 | Admin console for documents, company info, glossary and writing rules.<br>管理参考文档、公司信息、术语表和翻译要求。 | Available · 已完成 |
| **Better Retrieval**<br>检索增强 | Document categories, optional local embeddings, cross-language search.<br>资料分类、可选本地向量检索、跨语言搜索。 | v0.4 |
| **Company News**<br>公司动态 | Dated announcements and approved FAQ answers.<br>带有效期的公司通知和标准问答。 | v0.5 |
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

Instead of fine-tuning, each request is enriched with relevant passages from company documents (retrieval-augmented generation), plus enforced glossary terms for translation. Upload a new file and it takes effect immediately.

本项目不微调模型，而是在每次请求时附上公司资料中的相关段落（检索增强生成），翻译时还会强制使用术语表。上传新文件后立即生效。

## Quick start · 快速开始

Requirements · 环境要求: Python 3.8+, Ollama. PDF support is bundled in `vendor/` · PDF 读取组件已随仓库附带（`vendor/`）。

```bash
ollama pull qwen3:4b-instruct
git clone https://github.com/<your-account>/local-office-assistant.git
cd local-office-assistant
# edit config.json: set admin_password · 修改 config.json 中的管理密码
python3 server.py        # Windows: start.bat
```

Open `http://<server-ip>:8080`. Upload documents at `/admin`.

访问 `http://服务器IP:8080`，在 `/admin` 上传资料。详细部署说明见 [docs/deployment.zh-CN.md](docs/deployment.zh-CN.md)。

## Configuration · 配置

Main settings in `config.json` (can be overridden by environment variables) · 主要配置（可用环境变量覆盖）:

| Key · 配置项 | Default · 默认 | Description · 说明 |
|---|---|---|
| `ollama_url` | `http://127.0.0.1:11434` | Ollama address · Ollama 地址 |
| `model` | `qwen3:4b-instruct` | Model name · 模型名称 |
| `listen_port` | `8080` | Web port · 网页端口 |
| `admin_password` | `change-me` | Must be changed to enable admin · 修改后才能使用管理后台 |

See `config.json` for retrieval and context settings · 检索与上下文等其他配置见 `config.json`。

## Roadmap · 路线图

- [x] v0.1 Email translation · 邮件翻译
- [x] v0.2 Knowledge base · 资料库
- [x] v0.3 Toolbox home + AI assistant · 工具箱首页 + AI 助手
- [ ] v0.4 Better retrieval · 检索增强
- [ ] v0.5 Company news & FAQ · 公司动态与标准问答
- [ ] v0.6 Docker, accounts & permissions · Docker、账号与权限

## Security · 安全

Deploy on the intranet only. Chat and email content is never logged. Uploaded files are stored in `data/`; restrict access and back it up. AI answers may be wrong; verify important details.

仅在内网部署。日志不记录对话和邮件内容。上传的资料保存在 `data/` 目录，请控制权限并定期备份。AI 回答可能有误，重要信息请人工核对。

## License · 许可证

[MIT](LICENSE). Bundled third-party libraries keep their own licenses, see [vendor/README.md](vendor/README.md) · 随附的第三方库沿用各自许可证，见 [vendor/README.md](vendor/README.md)。
