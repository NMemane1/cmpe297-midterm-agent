# CMPE-297 Midterm Project: Always-On Personal Agent Harness

**Author:** Nikita Memane
**Course:** CMPE-297 Special Topics in Data Mining, Fall 2026
**University:** San Jose State University

## Overview

A minimal always-on personal agent harness that demonstrates how the core pieces of a server-resident agent fit together: **inbox, timers, memory, permissions, and outbox**. Inspired by the [neural-agent](https://github.com/avbiswas/neural-agent) architecture.

## Architecture

```
User ──→ Channel ──→ 📥 Inbox ──→ Worker ──→ 🧠 Agent Brain ──→ 📤 Outbox ──→ User
                                     ↑
                              ⏰ Timers / Scheduler
                              🔐 Approvals / Permissions
                              🧠 Memory (SQLite)
```

### Core Components

| Component | Description |
|-----------|-------------|
| **Inbox** | SQLite-backed message queue. All incoming messages (from web, console, or timers) are queued here before processing. |
| **Worker** | Background loop that polls the inbox every 1s, runs the agent brain, and pushes responses to the outbox. |
| **Agent Brain** | Processes messages, executes commands (/remember, /recall, /approve), and generates responses. Pluggable: swap mock responses for a real LLM. |
| **Outbox** | Delivery queue. Responses are staged here and delivered to the appropriate channel. |
| **Timers** | Cron-style scheduler for recurring tasks: health checks, dream cycles (nightly memory maintenance), and user reminders. |
| **Approvals** | Permission gating system. Sensitive actions (git push, deploy, API calls) require explicit approve/deny before execution. |
| **Memory** | Persistent key-value store with categories. The agent can remember, recall, search, and forget facts across sessions. |

### Channels

| Channel | Description |
|---------|-------------|
| **Web** | Full dashboard UI at http://localhost:8080 with chat, inbox/outbox views, timer management, approval workflow, and memory browser. |
| **Console** | Interactive terminal CLI for direct agent interaction. |

## Quick Start

### Without Docker
```bash
pip install -r requirements.txt
python -m web.app
# Open http://localhost:8080
```

### With Docker
```bash
docker compose up -d
# Open http://localhost:8080
```

### Terminal Console
```bash
pip install -r requirements.txt
python -m channels.console
```

## Features

### Chat Interface
- Natural language conversation with the agent
- Built-in commands: `/help`, `/status`, `/remember`, `/recall`, `/forget`, `/search`, `/approve`, `/deny`

### Inbox/Outbox Pattern
- All messages flow through SQLite queues
- Worker processes messages asynchronously
- Full audit trail of all interactions

### Timer System
- Create recurring or one-shot timers
- Built-in timers: health check (every 30 min), dream cycle (nightly)
- Custom reminders with arbitrary scheduling

### Permission Gating
- Request approval for sensitive actions (git push, deploy, API calls, file writes, emails)
- Approve/deny via chat commands or web UI buttons
- Full audit log of all decisions

### Memory System
- Persistent key-value store with categories
- In-chat commands: `/remember key = value`, `/recall key`, `/forget key`, `/search query`
- Web UI for browsing and managing memories
- Dream cycle for nightly maintenance and cleanup

### Always-On Architecture
- Background worker loop runs continuously
- Timer-driven tasks execute without user interaction
- SQLite for durable state across restarts
- Docker deployment for production use

## Tech Stack

- **Backend:** Python 3.11, FastAPI, Uvicorn
- **Database:** SQLite with WAL mode
- **Frontend:** Inline HTML/CSS/JS (single-file dashboard)
- **Deployment:** Docker, Docker Compose
- **Architecture:** Inbox/Outbox pattern with background worker

## Project Structure

```
cmpe297-midterm-agent/
├── harness/              # Core harness engine
│   ├── db.py             # SQLite models: Inbox, Outbox, Timers, Approvals, Memory
│   ├── worker.py         # Background worker loop and timer processor
│   └── agent.py          # Agent brain (message processing, commands)
├── channels/             # I/O channels
│   └── console.py        # Terminal CLI channel
├── web/                  # Web dashboard
│   └── app.py            # FastAPI app with full dashboard UI
├── agent/                # Agent workspace
│   ├── CLAUDE.md         # Agent configuration and instructions
│   ├── memory/           # Persistent memory files
│   └── skills/           # Agent skill definitions
├── config/               # Configuration files
├── Dockerfile            # Container build
├── docker-compose.yml    # Production deployment
├── requirements.txt      # Python dependencies
└── README.md             # This file
```

## Video Walkthrough

🎬 **Demo Recording:** [Watch on Google Drive](https://drive.google.com/file/d/1VBXhekjzS6TETBJXkTmvZXvpT0KzeXtP/view?usp=sharing)

## References

- [avbiswas/neural-agent](https://github.com/avbiswas/neural-agent) — Reference architecture
- [Anthropic: Building Always-On Agents](https://docs.anthropic.com/en/docs/agents) — Design patterns
- [FastAPI Documentation](https://fastapi.tiangolo.com/)

---

*CMPE-297 Special Topics in Data Mining | Fall 2026 | San Jose State University*
