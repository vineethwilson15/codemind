## Summary

<!-- Describe what this PR does in 1-3 sentences. -->

## Motivation / linked issue

Closes #<!-- issue number -->

## Type of change

- [ ] Bug fix
- [ ] New feature / enhancement
- [ ] Refactor (no behaviour change)
- [ ] Documentation
- [ ] CI / tooling

## Checklist

- [ ] Tests added / updated — `pytest tests/unit/` passes locally
- [ ] `ruff check . && ruff format .` passes
- [ ] `_write_atomically()` still writes to **both** Neo4j and Qdrant (if indexer changed)
- [ ] No secrets, API keys or real file paths in the diff
- [ ] `CONTRIBUTING.md` read ✅

## Testing notes

<!-- How did you test this? What edge cases did you consider? -->
