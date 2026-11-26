"""Chat with the agent in the terminal.
  python cli.py            # uses Gemini if a key is set, otherwise demo mode
  python cli.py --demo     # force offline demo mode
  python cli.py --steps    # also print the agent's steps
"""
import sys

from agent import config
from agent.brain import GeminiBrain, RuleBrain
from agent.core import Agent
from agent.db import Database
from agent.tools import ToolRegistry


def main():
    use_demo = "--demo" in sys.argv or not config.gemini_key()
    brain = RuleBrain() if use_demo else GeminiBrain()
    agent = Agent(brain, ToolRegistry(Database(config.DB_PATH)))
    print(f"Dastak agent ready ({brain.label}). Type 'exit' to quit.\n")
    while True:
        try:
            message = input("You> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if message.lower() in {"exit", "quit"}:
            break
        if not message:
            continue
        result = agent.run(message)
        if "--steps" in sys.argv:
            for step in result["steps"]:
                print(f"  [{step['stage']}] {step.get('detail') or step.get('name')}")
        print(f"\nAgent> {result['answer']}\n")


if __name__ == "__main__":
    main()
