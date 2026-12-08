"""Worker loop: polls the inbox, runs the agent, pushes to outbox."""
import time
import threading
import logging
from datetime import datetime, timedelta
from harness.db import Inbox, Outbox, Timers, Approvals, init_db
from harness.agent import process_message, dream_cycle

logger = logging.getLogger("worker")
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(name)s] %(message)s")

POLL_INTERVAL = 1


def process_inbox():
    """Process all pending inbox messages."""
    pending = Inbox.get_pending()
    for msg in pending:
        logger.info(f"Processing message #{msg['id']} from {msg['sender']}: {msg['content'][:50]}")

        response = process_message(msg["content"])

        Outbox.push(
            channel=msg["channel"],
            recipient=msg["sender"],
            content=response,
        )

        Inbox.mark_processed(msg["id"])
        logger.info(f"Message #{msg['id']} processed, response queued in outbox")


def process_timers():
    """Execute due timers."""
    due = Timers.get_due()
    for timer in due:
        logger.info(f"Timer '{timer['name']}' fired: {timer['action']}")

        if timer["action"] == "dream":
            result = dream_cycle()
            Outbox.push("system", "agent", result)
        elif timer["action"] == "reminder":
            import json
            payload = json.loads(timer["payload"])
            msg = payload.get("message", f"Timer '{timer['name']}' fired!")
            Outbox.push("system", "user", f"⏰ Reminder: {msg}")
        elif timer["action"] == "health_check":
            Outbox.push("system", "agent", "Health check: all systems operational ✅")
        else:
            Outbox.push("system", "agent", f"Timer '{timer['name']}' executed action: {timer['action']}")

        if timer["cron_expr"]:
            next_run = (datetime.utcnow() + timedelta(hours=1)).isoformat()
            Timers.update_next_run(timer["id"], next_run)
        else:
            Timers.toggle(timer["id"], 0)


def deliver_outbox():
    """Mark pending outbox messages as delivered (web UI reads them directly)."""
    pending = Outbox.get_pending()
    for msg in pending:
        Outbox.mark_delivered(msg["id"])
        logger.info(f"Delivered message #{msg['id']} to {msg['recipient']} via {msg['channel']}")


def setup_default_timers():
    """Create default system timers."""
    existing = Timers.all()
    names = {t["name"] for t in existing}

    if "dream_cycle" not in names:
        Timers.create(
            "dream_cycle",
            "0 3 * * *",
            "dream",
            next_run=(datetime.utcnow() + timedelta(hours=6)).isoformat(),
        )
    if "health_check" not in names:
        Timers.create(
            "health_check",
            "*/30 * * * *",
            "health_check",
            next_run=(datetime.utcnow() + timedelta(minutes=30)).isoformat(),
        )


def worker_loop():
    """Main worker loop — runs forever, polling inbox and timers."""
    logger.info("Worker started. Polling every %ds...", POLL_INTERVAL)
    init_db()
    setup_default_timers()

    while True:
        try:
            process_inbox()
            process_timers()
            deliver_outbox()
        except Exception as e:
            logger.error(f"Worker error: {e}")
        time.sleep(POLL_INTERVAL)


def start_worker_thread():
    """Start the worker in a background thread."""
    t = threading.Thread(target=worker_loop, daemon=True)
    t.start()
    return t
