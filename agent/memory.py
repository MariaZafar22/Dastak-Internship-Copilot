"""Short-term memory: a sliding window over the recent conversation."""


class ConversationMemory:
    def __init__(self, window=10):
        self.window = window
        self.turns = []

    def add(self, role, content):
        self.turns.append({"role": role, "content": content})

    def recent(self):
        turns = self.turns[-self.window:]
        while turns and turns[0]["role"] != "user":  # always start on a user message
            turns = turns[1:]
        return [dict(t) for t in turns]

    def clear(self):
        self.turns = []
