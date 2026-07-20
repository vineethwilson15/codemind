<div align="center">

# 🧠 CodeMind

### AI-powered codebase brain — understand any codebase, instantly

[![CI](https://github.com/vineethwilson15/codemind/actions/workflows/ci.yml/badge.svg)](https://github.com/vineethwilson15/codemind/actions/workflows/ci.yml)
[![codecov](https://codecov.io/github/vineethwilson15/codemind/graph/badge.svg?token=DUWGHHYR71)](https://codecov.io/github/vineethwilson15/codemind)
[![CodeQL](https://github.com/vineethwilson15/codemind/actions/workflows/codeql.yml/badge.svg)](https://github.com/vineethwilson15/codemind/actions/workflows/codeql.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.9+](https://img.shields.io/badge/python-3.9+-blue.svg)](https://www.python.org/downloads/)
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](CONTRIBUTING.md)
[![Open Collective](https://img.shields.io/opencollective/all/codemind?label=sponsors)](https://opencollective.com/codemind)

<br/>

> Index your entire codebase, git history, PRs, tickets and discussions into a knowledge graph — then chat with it in plain English.

<br/>

</div>

---

## 🤔 What problem does this solve?

Every developer has felt this: you join a project (or return to your own after 6 months) and spend **days** just figuring out *how* code connects, *why* decisions were made, *what breaks* if you change something.

CodeMind fixes that. One command indexes your repo into a queryable knowledge graph — then you just ask it.

```
$ codemind chat
> Why does the auth middleware skip OPTIONS requests?
> Which files would break if I rename UserService?
> Who wrote the payment module and what PR introduced it?
```

---

## ✨ Features

| Feature | Description |
|---|---|
| 🗺️ **Living architecture map** | Auto-generated graph of your codebase — files, functions, classes and their relationships |
| 💬 **Chat with your code** | Natural language Q&A powered by a free local LLM (no API keys needed) |
| 🔗 **Code + context linked** | Connects code to the PRs, Jira tickets, and Slack threads that explain *why* it exists |
| 🔄 **Impact predictor** | Ask "what breaks if I change X?" before touching anything |
| 👥 **Onboarding paths** | Auto-generate "start here" guides for new team members |
| 🚨 **Drift detection** | Alerts when the codebase diverges from its documented architecture |

---

## 🚀 Quick Start

### Prerequisites

- **Python 3.9+**
- **Docker + Docker Compose** — runs Neo4j and Qdrant
- **[Ollama](https://ollama.ai)** — free local LLM runtime

### Install in 5 steps

```bash
# 1. Clone
git clone https://github.com/vineethwilson15/codemind.git
cd codemind

# 2. Start databases (Neo4j + Qdrant)
docker compose up -d

# 3. Pull the LLM (free, runs locally — no API key needed)
ollama pull codellama

# 4. Install Python dependencies
pip install -r requirements.txt

# 5. Configure environment
cp .env.example .env   # defaults work out of the box
```

### Index & chat

```bash
# Index any codebase (yours, an OSS project, anything)
python -m cli index --repo /path/to/your/project

# Start chatting
python -m cli chat
```

---

## 🔌 Integrations

CodeMind is **pluggable** — connect only what your team uses.

| Category | Supported |
|---|---|
| **Git Hosts** | GitHub · GitLab · Bitbucket · Azure Repos |
| **Issue Trackers** | Jira · Azure Boards · Linear · GitHub Issues |
| **Chat / Discussions** | Slack · Microsoft Teams |
| **LLM** | Ollama *(default, free, local)* · OpenAI · Anthropic |

Configure via `.env` — see [`.env.example`](.env.example) for all options.

---

## 🏗️ Architecture

```
Your Codebase + Git History
          │
          ▼
  ┌───────────────────┐
  │    AST Parser     │  tree-sitter — extracts functions,
  │ (core/ast_parsers)│  classes, imports per language
  └────────┬──────────┘
           │
           ▼
  ┌───────────────┐       ┌──────────────────┐
  │  Neo4j Graph  │◄─────►│  Qdrant Vectors  │
  │  knowledge    │       │  semantic search  │
  │  graph        │       │  (local embeddings│
  └───────┬───────┘       └──────────────────┘
          │
          ▼
  ┌───────────────┐
  │  Ollama LLM   │  free, local — codellama by default
  │  (core/chat)  │
  └───────┬───────┘
          │
          ▼
  ┌──────────────────────────┐
  │  CLI  ·  API  ·  VS Code │
  └──────────────────────────┘
```

By default, everything runs **100% locally** — no data leaves your machine. Enabling cloud LLMs (OpenAI, Anthropic) or external integrations (GitHub, Jira, Slack) will send the relevant data to those providers.

See [docs/adr/](docs/adr/) for the architecture decision records explaining *why* these choices were made.

---

## 🛣️ Roadmap

- [x] **Phase 1 — Core Engine**: repo indexer, knowledge graph, local LLM chat, CLI
- [ ] **Phase 2 — Integrations**: GitHub/GitLab, Jira/Azure Boards, Slack/Teams
- [ ] **Phase 3 — UI & Extension**: VS Code extension, web UI with live architecture map

---

## 🤝 Contributing

Contributions are welcome and appreciated!

- 🐛 [Report a bug](https://github.com/vineethwilson15/codemind/issues/new?template=bug_report.yml)
- 💡 [Request a feature](https://github.com/vineethwilson15/codemind/issues/new?template=feature_request.yml)
- 💬 [Ask a question](https://github.com/vineethwilson15/codemind/discussions)
- 📖 [Read CONTRIBUTING.md](CONTRIBUTING.md)

```bash
# Run unit tests (no Docker needed)
python -m pytest tests/unit/

# Run integration tests (requires docker compose up -d)
python -m pytest tests/integration/
```

---

## 📄 License

MIT — see [LICENSE](LICENSE)
