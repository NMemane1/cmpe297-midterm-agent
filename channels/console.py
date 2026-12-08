"""Terminal console channel — interactive CLI for the agent."""
import sys
import time
from harness.db import init_db, Inbox, Outbox, Conversations
from harness.worker import start_worker_thread


def run_console():
    init_db()
    start_worker_thread()

    print("=" * 60)
    print("  Neural Agent — Terminal Console")
    print("  Type your message, or /help for commands, /quit to exit")
    print("=" * 60)
    print()

    while True:
        try:
            user_input = input("you > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye!")
            break

        if not user_input:
            continue

        if user_input == "/quit":
            print("Goodbye!")
            break

        Inbox.push("console", "user", user_input)
        Conversations.add("user", user_input, "console")

        time.sleep(0.5)

        outbox = Outbox.get_pending()
        if outbox:
            for msg in outbox:
                print(f"agent > {msg['content']}")
                Conversations.add("assistant", msg["content"], "console")
                Outbox.mark_delivered(msg["id"])
        else:
            recent = Outbox.all(1)
            if recent:
                print(f"agent > {recent[0]['content']}")


if __name__ == "__main__":
    run_console()
