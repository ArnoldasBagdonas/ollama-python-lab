
# OpenClaw Ubuntu VM Lab Guide

This guide provides a step-by-step lab for exploring OpenClaw as an assistant on a fresh Ubuntu VirtualBox VM. It focuses on getting OpenClaw running, using it as an assistant, and understanding its strengths.

---

## What You Are Building

OpenClaw’s onboarding flow sets up a Gateway, config/auth, workspace defaults, and lets you chat through the dashboard—no need to configure Telegram/Slack/etc. on day one. On Linux, the Gateway is supported, and Node.js is recommended over Bun. OpenClaw also recommends a large context window (Ollama: at least 64k tokens for agent workloads).

---

## Before You Start: VM Requirements

- **Give the VM as much RAM as possible**
- **Provide ample disk space**
- **Do not expect high performance from a tiny VM**
- **If local models are slow, treat this as a lab, not production**

OpenClaw and Ollama agent workflows are resource-hungry. Large-context workloads need at least 64k tokens.

---

## Step-by-Step Setup

### Step 1: Update Ubuntu

```bash
sudo apt update && sudo apt upgrade -y
sudo apt install -y curl git build-essential ca-certificates curl git
```

### Step 2: Install Ollama

```bash
curl -fsSL https://ollama.com/install.sh | sh
ollama --version
```

### Step 3: Start Ollama

```bash
ollama serve
```

If Ollama is already running as a service, this may not be necessary. To confirm Ollama works, in another terminal run:

```bash
ollama run gemma3
```

You are testing your local model runtime. If this fails, OpenClaw will not work.

### Step 4: Install Node.js (Recommended for Gateway)

```bash
curl -fsSL https://deb.nodesource.com/setup_24.x | sudo -E bash -
sudo apt install -y nodejs
node -v
npm -v
```

### Step 5: Install OpenClaw

```bash
curl -fsSL https://openclaw.ai/install.sh | bash
openclaw --version
```

### Step 6: Run Onboarding

```bash
openclaw onboard
```

**Wizard answers for first lab:**

- Gateway mode: local
- Channel setup: skip
- Telegram/Slack/WhatsApp: skip
- Remote deployment: no
- Dashboard/local access: yes

Local onboarding writes `gateway.mode="local"` into config.

### Step 7: Open Dashboard & Chat

```bash
openclaw dashboard
```

This opens the Control UI in your browser for chat without extra setup.

---

## Using OpenClaw as an Assistant

OpenClaw is best for assistant-style tasks, not coding-agent tasks. Start with these prompts:

### Example 1: Personal Briefing

**Prompt:**

> Give me a structured daily briefing template I can use each morning. Include priorities, calendar review, risks, follow-ups, and one reflection question.

**Teaches:** Structured assistant, formatting, workflow design.

### Example 2: Research Assistant

**Prompt:**

> I want you to act as a research assistant. When I give you a topic, return:
> 1. a short overview,
> 2. key questions,
> 3. what I should verify,
> 4. possible blind spots,
> 5. a next-step checklist.
> Start with: local AI assistants for personal knowledge management

**Teaches:** Decomposition, research framing, assistant-style output.

### Example 3: Workspace/Process Helper

**Prompt:**

> Help me design a weekly review process for a solo technical consultant. Keep it lightweight, practical, and repeatable in under 30 minutes.

**Teaches:** Process design, practical operational assistance.

### Example 4: Decision Support

**Prompt:**

> Compare three ways to use a local AI assistant in daily work:
> - personal notes summarization
> - research triage
> - message drafting
> For each, tell me effort, benefit, and common failure modes.

**Teaches:** Decision framing, tradeoff analysis.

---

## Exploring Tool-Oriented Assistant Use

OpenClaw supports plugins like web search and fetch, and its browser docs describe an isolated browser surface for agent automation and verification.

### Example 5: Search-and-Summarize Workflow

**Prompt:**

> Research the topic: open-source personal assistants for local use.
> Return:
> - 5 categories of tools
> - pros and cons of each category
> - what a beginner should try first
> - where evaluations usually go wrong

### Example 6: Verification-First Assistant

**Prompt:**

> When answering me, separate:
> - facts
> - assumptions
> - open questions
> - recommended next checks
> Use that format for: setting up a useful local AI workflow on Ubuntu

---

## Where OpenClaw Stores Its Local Setup

OpenClaw stores state outside the repo:

- `~/.openclaw/workspace`
- `~/.openclaw/openclaw.json`

Inspect with:

```bash
ls -la ~/.openclaw
ls -la ~/.openclaw/workspace
cat ~/.openclaw/openclaw.json
```

---

## Reconfiguring Without Reinstalling

You can reconfigure with:

```bash
openclaw configure
openclaw agents add <name>
```

Do not add agents until your baseline flow works.

---

## Common Failure Points in a VM

1. **Local model too weak/slow** (large context is resource-hungry)
2. **Gateway/runtime issues** (Node recommended, Bun not recommended)
3. **Config damage from manual edits** (missing `gateway.mode`)
4. **Search/browser expectations** (needs proper tool config)
5. **Tiny disk allocation** (models require real storage)

---

## Day 1 Exploration Plan

**Session A: Prove the stack starts**

```bash
ollama --version
openclaw --version
ollama serve
ollama run gemma3
openclaw onboard
openclaw dashboard
```

**Session B: Use as an assistant**

Try these prompts:

- Build me a weekly planning template for a one-person software business.
- Act as a research assistant. Give me a framework for evaluating local AI tools.
- Help me turn a vague idea into a concrete project plan with risks, milestones, and assumptions.

**Session C: Inspect state**

```bash
cat ~/.openclaw/openclaw.json
ls -la ~/.openclaw/workspace
```

This gives you install confidence, first assistant experience, and config awareness. That is enough for day 1.

---

## What OpenClaw Is Good For

- Structured thinking
- Research planning
- Information triage
- Recurring personal workflows
- Assistant behavior across channels (later)
- Controlled browser/search-assisted tasks (when configured)

**Do not evaluate it as a coding agent replacement.**

---

## Documentation Feedback

If you encounter incorrect, outdated, or confusing documentation, submit feedback only when it is specific and actionable, using the documented POST endpoint for the current page path.

---

## Copy-Paste Setup Block

Use this block in your Ubuntu VM:

```bash
sudo apt update && sudo apt upgrade -y
sudo apt install -y curl git build-essential ca-certificates

curl -fsSL https://ollama.com/install.sh | sh
ollama --version

curl -fsSL https://deb.nodesource.com/setup_24.x | sudo -E bash -
sudo apt install -y nodejs
node -v
npm -v

curl -fsSL https://openclaw.ai/install.sh | bash
openclaw --version
```

Then start the lab:

```bash
ollama serve

# In another terminal:
ollama run gemma3
openclaw onboard
openclaw dashboard
```

---

## Recommendation

**Do not configure Telegram, Slack, or browser automation yet.**

First, prove that:

- Ollama runs
- OpenClaw installs
- Onboarding completes
- Dashboard chat works
- You get useful assistant-style outputs

After that, expand.
