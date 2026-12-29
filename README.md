# Edit desk agent

A small AI agent for a video editor, built by following the eight stages in the "How to Build an AI Agent" chart (GenAI.works). It runs a real open model on your own computer.

وكيل ذكاء صغير لمونتير الفيديو: حساب التايم كود ومجموع المقاطع، ملاحظات ومهام، وأسئلة عن مستندات المشروع. يشتغل على جهازك بنموذج مفتوح، بدون مفتاح ولا دفع.

## Run it (Linux x64, Python 3.10+)

```sh
scripts/start_model.sh            # first run downloads about 1.1 GB; leave it running
python3 -m agent --web            # second terminal, then open http://127.0.0.1:8600/
python3 -m agent --trace "How many frames is 00:01:30:12 at 24 fps?"
```

On macOS or Windows, start any OpenAI-compatible server with tool calling (for example Ollama) and set `AGENT_BASE_URL` and `AGENT_MODEL`. That route has not been tested.

## The eight stages

| Stage | Where | What is built | Left out |
|---|---|---|---|
| 1. Purpose and scope | `docs/PURPOSE.md` | Use case, success criteria, limits | |
| 2. System prompt | `prompts/system.md` | Role, goals, instructions, guardrails | |
| 3. Model | `agent/config.py`, `agent/llm.py` | Qwen2.5 1.5B by default, any compatible server, temperature and top-p | Cost tracking (the local model is free) |
| 4. Tools | `agent/tools.py`, `agent/mcp_server.py` | Nine local tools, also served over MCP | Web APIs, agent as a tool |
| 5. Memory | `agent/memory.py`, `agent/retrieval.py` | Conversation window, SQLite notes and tasks, keyword search over files | Vector database |
| 6. Orchestration | `agent/agent.py`, `agent/router.py` | Routes, step limit, one retry, error messages | Triggers, queues, agent-to-agent |
| 7. Interface | `agent/__main__.py`, `agent/web.py` | Terminal, web page, HTTP API | Slack or Discord bot |
| 8. Testing | `tests/`, `evals/` | Unit tests, real-model checks with timing | |

## Tests

```sh
python3 -m unittest            # no model needed
python3 evals/run.py           # needs the model running
```

## Guardrails

- Numbers come from code. A calculation that uses a number you did not write is refused.
- The agent cannot say it saved something unless the save happened.
- Text from documents cannot add tasks or notes.
- The web server listens on this computer only and rejects requests from other sites.

## Known limits

- The small model misses some phrasings, especially Arabic ones for saving. "احفظ ملاحظة:", "ذكرني", "remember" and "add a task:" work by rule.
- Document search matches words, so an Arabic question will not find an English passage.
- Timecode is non-drop (NDF). Drop-frame is not supported.
- `samples/docs/` is made-up sample data. Point `AGENT_DOCS` at your own folder.

## First-try scores on new questions

Each set was written before it was run and scored once before any fix: 6 of 10, then 4 of 8, then 5 of 8. Fixes followed, so later scores on those sets are higher and say less. Expect roughly two in three on phrasing the rules have not seen.
