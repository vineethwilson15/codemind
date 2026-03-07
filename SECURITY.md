# Security Policy

## Supported Versions

| Version | Supported |
|---------|-----------|
| main (latest) | ✅ |

## Reporting a Vulnerability

**Please do not report security vulnerabilities via public GitHub Issues.**

Instead, use [GitHub Private Security Advisories](https://github.com/vineethwilson15/codemind/security/advisories/new).

You can expect:
- **Acknowledgement** within 48 hours
- **Status update** within 7 days
- Credit in the release notes if you'd like

## Scope

The following are in scope:
- Remote code execution via the indexer or chat engine
- Secrets leaking from `.env` files into the graph or vector store
- Authentication bypass in the FastAPI layer
- Prompt injection leading to exfiltration of indexed code

## Out of scope
- Issues in Docker images or third-party services (Neo4j, Qdrant, Ollama)
- Denial of service via large repositories (use `MAX_FILE_BYTES` config)
