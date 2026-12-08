"""Mock AI agent brain — simulates Claude-like responses for the harness."""
import random
import json
from datetime import datetime
from harness.db import Memory, Approvals


GREETINGS = [
    "Hello! I'm your personal agent. How can I help you today?",
    "Hi there! I'm ready to assist. What would you like me to do?",
    "Hey! Your always-on agent here. What's on your mind?",
]

TASK_RESPONSES = {
    "weather": "Based on my latest data, it's currently around 65°F and partly cloudy in San Jose. Perfect weather for a walk!",
    "time": f"The current time is {datetime.now().strftime('%I:%M %p on %A, %B %d, %Y')}.",
    "joke": "Why do programmers prefer dark mode? Because light attracts bugs! 🐛",
    "motivate": "Remember: every expert was once a beginner. Keep pushing forward — you're doing great!",
    "status": "All systems operational. Inbox is clear, timers are running, memory is healthy.",
}


def process_message(content):
    """Process an incoming message and return a response with optional side effects."""
    lower = content.lower().strip()

    if lower.startswith("/remember "):
        parts = content[10:].split("=", 1)
        if len(parts) == 2:
            key, value = parts[0].strip(), parts[1].strip()
            Memory.set(key, value, category="user")
            return f"Got it! I'll remember that {key} = {value}."
        return "Usage: /remember key = value"

    if lower.startswith("/recall "):
        key = content[8:].strip()
        mem = Memory.get(key)
        if mem:
            return f"I remember: {key} = {mem['value']} (saved {mem['updated_at']})"
        return f"I don't have anything stored for '{key}'."

    if lower.startswith("/forget "):
        key = content[8:].strip()
        Memory.delete(key)
        return f"I've forgotten everything about '{key}'."

    if lower.startswith("/search "):
        query = content[8:].strip()
        results = Memory.search(query)
        if results:
            lines = [f"  • {r['key']} = {r['value']}" for r in results]
            return f"Found {len(results)} memories:\n" + "\n".join(lines)
        return f"No memories matching '{query}'."

    if lower.startswith("/approve "):
        try:
            aid = int(content[9:].strip())
            Approvals.decide(aid, "approved")
            return f"Approval #{aid} has been approved. ✅"
        except ValueError:
            return "Usage: /approve <id>"

    if lower.startswith("/deny "):
        try:
            aid = int(content[6:].strip())
            Approvals.decide(aid, "denied")
            return f"Approval #{aid} has been denied. ❌"
        except ValueError:
            return "Usage: /deny <id>"

    if lower in ("hi", "hello", "hey", "sup"):
        return random.choice(GREETINGS)

    if lower == "/help":
        return """Available commands:
• /remember key = value — Save something to memory
• /recall key — Retrieve a memory
• /forget key — Delete a memory
• /search query — Search memories
• /approve <id> — Approve a pending action
• /deny <id> — Deny a pending action
• /status — Check system status
• /help — Show this help message

Or just chat naturally and I'll respond!"""

    if lower == "/status":
        return TASK_RESPONSES["status"]

    for keyword, response in TASK_RESPONSES.items():
        if keyword in lower:
            return response

    responses = [
        f"Interesting! You said: '{content}'. Let me think about that...\n\nAs your always-on agent, I can help with tasks, remember things for you, and manage your schedule. Try /help for commands.",
        f"I understand you're asking about '{content}'. While I'm running in demo mode with mock responses, the harness architecture (inbox → worker → agent → outbox) is fully functional!",
        f"Thanks for the message! In production, this would be processed by Claude or another LLM. The key insight is that the harness manages the lifecycle: inbox queuing, permission checks, memory access, and outbox delivery.",
        f"Got it! Your message '{content}' has been processed through the full pipeline: inbox → worker → agent brain → outbox. That's the always-on harness pattern in action!",
    ]
    return random.choice(responses)


def dream_cycle():
    """Nightly maintenance: review memories, generate insights, clean up."""
    memories = Memory.all()
    if not memories:
        return "Dream cycle complete. No memories to review."

    Memory.set(
        "_last_dream",
        datetime.utcnow().isoformat(),
        category="system",
    )
    Memory.set(
        "_memory_count",
        str(len(memories)),
        category="system",
    )

    return f"Dream cycle complete. Reviewed {len(memories)} memories. System healthy."
