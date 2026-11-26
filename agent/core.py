"""The agent loop:  Understand task -> Decide action -> Use tool -> Process result -> Respond."""
import json

from . import config
from .memory import ConversationMemory

MAX_CALLS_PER_STEP = 3


class Agent:
    def __init__(self, brain, registry, memory=None, max_steps=None):
        self.brain = brain
        self.registry = registry
        self.memory = memory or ConversationMemory(config.MEMORY_WINDOW)
        self.max_steps = max_steps or config.MAX_STEPS

    def run(self, user_message):
        self.registry.new_turn()
        steps = [{"stage": "Understand", "detail": user_message}]
        history = self.memory.recent() + [{"role": "user", "content": user_message}]
        executed = {}
        answer = None

        for _ in range(self.max_steps):
            try:
                decision = self.brain.decide(history, self.registry.specs, self.registry.preferences_text())
            except Exception as exc:
                steps.append({"stage": "Error", "detail": f"{type(exc).__name__}: model call failed"})
                answer = ("⚠️ The AI model is unavailable right now "
                          f"({type(exc).__name__}). Check your API key and connection, or switch to demo mode.")
                break

            if decision.kind == "final":
                answer = decision.text
                steps.append({"stage": "Respond", "detail": answer})
                break

            calls = decision.calls[:MAX_CALLS_PER_STEP]
            history.append({"role": "tool_calls", "calls": calls, "raw": decision.raw if len(calls) == len(decision.calls) else None})
            results = []
            for call in calls:
                name, args = call["name"], call.get("args", {})
                steps.append({"stage": "Decide", "detail": f"{name}({json.dumps(args, ensure_ascii=False)})"})
                key = name + json.dumps(args, sort_keys=True, default=str)
                if key in executed:
                    result = {"ok": False, "error": "Duplicate call blocked. Reuse the earlier result."}
                else:
                    result = self.registry.call(name, args)
                    executed[key] = result
                steps.append({"stage": "Tool", "name": name, "result": result})
                results.append({"name": name, "result": result})
            history.append({"role": "tool_results", "results": results})

        if answer is None:
            answer = (f"⚠️ I stopped after {self.max_steps} steps without finishing. "
                      "Please try a simpler or more specific request.")
            steps.append({"stage": "Stopped", "detail": "step limit reached"})

        self.memory.add("user", user_message)
        self.memory.add("assistant", answer)
        return {"answer": answer, "steps": steps}
