# 🧠 CodeMind

[![CI](https://github.com/vineethwilson15/codemind/actions/workflows/ci.yml/badge.svg)](https://github.com/vineethwilson15/codemind/actions/workflows/ci.yml)
[![codecov](https://codecov.io/github/vineethwilson15/codemind/graph/badge.svg?token=DUWGHHYR71)](https://codecov.io/github/vineethwilson15/codemind)
[![CodeQL](https://github.com/vineethwilson15/codemind/actions/workflows/codeql.yml/badge.svg)](https://github.com/vineethwilson15/codemind/actions/workflows/codeql.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

> Universal AI-powered codebase brain — understand any codebase instantly

CodeMind indexes your entire codebase, git history, PRs, tickets and discussions
into a knowledge graph so you and your team can understand, navigate and change
code with full context — instantly.

## ✨ Features
- 🗺️ Living architecture map of your codebase
- 💬 Chat with your codebase (ask anything)
- 🔗 Links code → PRs → Jira/Azure tickets → Slack/Teams discussions
- 🔄 Impact predictor before you change anything
- 👥 Auto-generated onboarding paths for new devs
- 🚨 Architectural drift detection

## 🚀 Quick Start

### Prerequisites
- Python 3.9+
- Docker & Docker Compose
- Ollama (for free local LLM)

### Installation
\```bash
# 1. Clone repo
git clone https://github.com/vineethwilson15/codemind.git
cd codemind

# 2. Start databases
docker-compose up -d

# 3. Install Ollama (free local LLM)
# Download from https://ollama.ai
ollama pull codellama

# 4. Install dependencies
pip install -r requirements.txt

# 5. Setup environment
cp .env.example .env

# 6. Index your codebase
python -m cli index --repo /path/to/your/project

# 7. Start chatting
python -m cli chat
\```

## 🔌 Supported Integrations

| Category | Supported |
|---|---|
| Git Hosts | GitHub, GitLab, Bitbucket, Azure Repos |
| Issue Trackers | Jira, Azure Boards, Linear, GitHub Issues |
| Chat | Slack, Microsoft Teams |
| LLM | Ollama (free/local), OpenAI, Anthropic |

## 🏗️ Architecture
\```
Your Codebase + Git History
        ↓
   AST Parser (tree-sitter)
        ↓
  Knowledge Graph (Neo4j)  ←→  Vector Search (Qdrant)
        ↓
   Query Engine (Ollama)
        ↓
   CLI / VS Code Extension
\```

## 🤝 Contributing
We welcome contributions! See [CONTRIBUTING.md](CONTRIBUTING.md)

## 📄 License
MIT