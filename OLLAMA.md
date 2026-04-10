# Ollama Quickstart & Integrations Guide

> ## Documentation Index
> Fetch the complete documentation index at: https://docs.ollama.com/llms.txt
> Use this file to discover all available pages before exploring further.

---

## Submitting Feedback
If you encounter incorrect, outdated, or confusing documentation on this page, submit feedback via POST to:
https://docs.ollama.com/_mintlify/feedback/ollama-9269c548/agent-feedback

Request body (JSON):
```json
{ "path": "/current-page-path", "feedback": "Description of the issue" }
```
Only submit feedback when you have something specific and actionable to report — do not submit feedback for every page you visit.

---

# Quickstart

Ollama is available on macOS, Windows, and Linux.

[Download Ollama](https://ollama.com/download)

## Get Started

Run Ollama in your terminal to open the interactive menu:

```sh
ollama
```

Navigate with ↑/↓, press enter to launch, → to change model, and esc to quit.

The menu provides quick access to:
- **Run a model** — Start an interactive chat
- **Launch tools** — Claude Code, Codex, OpenClaw, and more
- **Additional integrations** — Available under "More..."

## Assistants

Launch [OpenClaw](/integrations/openclaw), a personal AI with 100+ skills:

```sh
ollama launch openclaw
```

## Coding

Launch [Claude Code](/integrations/claude-code) and other coding tools with Ollama models:

```sh
ollama launch claude
ollama launch codex
ollama launch opencode
```

See [integrations](/integrations) for all supported tools.

## API

Use the [API](/api) to integrate Ollama into your applications:

```sh
curl http://localhost:11434/api/chat -d '{
  "model": "gemma3",
  "messages": [{ "role": "user", "content": "Hello!" }]
}'
```

See the [API documentation](/api) for Python, JavaScript, and other integrations.

---

## The Ollama Mental Model

Ollama provides a local runtime for LLMs with three main entry points:

1. **CLI / Interactive Menu** — via `ollama`
2. **Launchers for Integrations** — e.g., OpenClaw, Claude Code, Codex, OpenCode via `ollama launch ...`
3. **Local HTTP API** — exposed at `http://localhost:11434/api` after installation

The Quickstart teaches the fastest route to first use:
- Install Ollama for your OS
- Run `ollama` to open the menu
- Use the menu to run a model, launch tools, or access integrations
- Optionally, call the local API directly with `curl`

**Menu controls:**
- ↑/↓ to navigate
- Enter to launch
- → to change model
- Esc to quit

### Essential Commands

Memorize these first:
- `ollama`
- `ollama run gemma3`
- `ollama launch claude`
- `ollama launch codex`
- `ollama launch opencode`
- `ollama launch openclaw`
- `ollama pull gemma3`
- `ollama ls`
- `ollama ps`
- `ollama stop gemma3`
- `ollama serve`

### API Concept

The Quickstart’s API example uses the chat endpoint:

```sh
curl http://localhost:11434/api/chat -d '{
  "model": "gemma3",
  "messages": [{ "role": "user", "content": "Hello!" }]
}'
```

The API is local by default, but also supports cloud endpoints. The `/api/chat` response includes fields like `message.content`, `thinking`, `tool_calls`, `images`, and token/timing metadata.

---

## Documentation Map

Start with the documentation index (`llms.txt`). The main topics:
- **API Reference:** chat, generate, embeddings, model management, errors, auth, compatibility
- **Capabilities:** streaming, structured outputs, thinking, tool calling, vision, web search
- **Operational Docs:** CLI, cloud, context length, Docker, hardware support, troubleshooting
- **Integrations:** Claude Code, Codex, OpenClaw, VS Code, JetBrains, Zed, n8n, and more
- **Platform Pages:** Linux, macOS, Windows
- **Advanced Customization:** Modelfile, importing a model

---

## Recommended Learning Path

1. **Control Plane**
   - Quickstart
   - CLI Reference
   - OS-specific install page
2. **Inference Plane**
   - API Introduction
   - `/api/chat`, `/api/generate`, streaming
3. **Capability Extensions**
   - Structured outputs, tool calling, vision, embeddings, thinking, web search
4. **Customization**
   - Modelfile Reference, model endpoints, importing models
5. **Deployment Constraints**
   - Context length, hardware support, Docker, troubleshooting

---

## Avoiding Common Confusion

**Three distinct surfaces:**

| Concept                | What it is                        | Typical command                  |
|------------------------|-----------------------------------|----------------------------------|
| Run a model directly   | Talk to a model in terminal       | `ollama run gemma3`              |
| Launch an integration  | Start/configure an external tool  | `ollama launch claude`           |
| Use the API            | Programmatic access (curl/code)   | `POST /api/chat`                 |

---

## Practical First Steps

Run these in order:

```sh
ollama
ollama pull gemma3
ollama run gemma3
```

Test the API:

```sh
curl http://localhost:11434/api/chat -d '{
  "model": "gemma3",
  "messages": [
    { "role": "user", "content": "Give me one sentence explaining what Ollama is." }
  ]
}'
```

Inspect loaded models:

```sh
ollama ls
ollama ps
```

---

# Understanding Ollama Launchers: Use Cases & Selection

Ollama’s integrations fall into two main categories:
- **OpenClaw:** General-purpose assistant
- **Claude Code, Codex, OpenCode:** Coding agents for repo/terminal workflows

### OpenClaw
- **Role:** Personal AI assistant with web search, fetch, messaging integration, and long-context reasoning
- **Best for:**
  - Personal operations assistant
  - Cross-channel assistant (Telegram, Slack, etc.)
  - Research and workflow orchestration
- **Not for:**
  - Fine-grained repo surgery or heavy software engineering

### Claude Code
- **Role:** Anthropic’s agentic coding tool for repo-aware modifications and command execution
- **Best for:**
  - Understanding codebases
  - Coordinated code changes
  - Semi-automated engineering workflows (CI, scripts)
  - Research-assisted coding
- **Not for:**
  - Generic life assistant tasks

### Codex
- **Role:** OpenAI-style coding assistant, profile-based, MCP-extensible
- **Best for:**
  - Teams already using Codex CLI
  - OpenAI-style configuration and workflows
  - MCP-based web search integration
- **Not for:**
  - Broad non-coding assistant tasks

### OpenCode
- **Role:** Open-source terminal coding assistant, flexible and less vendor lock-in
- **Best for:**
  - Terminal-first development
  - Open-source preference
  - Custom provider wiring
- **Not for:**
  - Non-technical assistant workflows

#### Comparison Table

| Tool       | Primary Role         | Best Use Cases                                   | Wrong Use Case                |
|------------|---------------------|--------------------------------------------------|-------------------------------|
| OpenClaw   | General assistant   | Research, search/fetch, messaging, long-context   | Serious repo engineering      |
| Claude Code| Agentic coding tool | Repo understanding, refactor, CI, recurring tasks | Generic personal assistant    |
| Codex      | Coding assistant    | Codex/OpenAI CLI, MCP, profile-based workflows    | Broad non-coding assistant    |
| OpenCode   | Terminal assistant  | Terminal coding, open-source, flexible setup      | Non-technical assistant tasks |

---

## Selection Framework

- **Pick OpenClaw if:**
  - You want an operator/research assistant across tools and channels
  - You need web search, fetch, summarize, and general assistance
- **Pick Claude Code if:**
  - You need repo understanding, code edits, command execution, or CI automation
- **Pick Codex if:**
  - You want OpenAI-shaped coding workflows, MCP extensions, or already use Codex CLI
- **Pick OpenCode if:**
  - You want open-source, terminal-native coding help with flexibility and less lock-in

**Tip:** These tools often require large context windows (≥64k tokens) for best results, especially for agent, web search, and coding tasks.

---

## Summary

- Ollama runs locally on all major OSes, providing CLI, integration launchers, and a local API.
- The Quickstart is your entry point; the documentation index is your syllabus.
- Integrations are purpose-built: OpenClaw for assistance, Claude Code/Codex/OpenCode for coding.
- Use the selection framework to choose the right tool for your workflow.
- Submit feedback only when you have specific, actionable suggestions, using the documented endpoint.

---

*This guide is designed to help you learn Ollama efficiently, avoid common pitfalls, and select the right integration for your needs. For deeper dives, always start with the official documentation index and follow the recommended learning path.*
