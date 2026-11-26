"""The agent's tools: database actions, date helper, GitHub API, email drafts, preferences.

Every call goes through ToolRegistry.call(), which enforces an allowlist, validates
arguments and never lets an exception escape to the model.
"""
import json
import re
from datetime import date
from urllib import error, request

from .db import DuplicateError, Database, STATUSES, clean_text

REPO_RE = re.compile(r"^[A-Za-z0-9_.-]{1,100}/[A-Za-z0-9_.-]{1,100}$")
PREF_KEY_RE = re.compile(r"^[a-z_]{1,30}$")

TOOL_SPECS = [
    {
        "name": "get_current_date",
        "description": "Get today's date and weekday. Call this before converting words like today, tomorrow or next Friday into a date.",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "name": "add_application",
        "description": "Save a new internship or job application to the database.",
        "parameters": {
            "type": "object",
            "properties": {
                "company": {"type": "string", "description": "Company name"},
                "role": {"type": "string", "description": "Role or position title"},
                "deadline": {"type": "string", "description": "Deadline as YYYY-MM-DD"},
                "status": {"type": "string", "enum": STATUSES, "description": "Current status, default Planned"},
                "notes": {"type": "string", "description": "Optional short note"},
            },
            "required": ["company", "role"],
        },
    },
    {
        "name": "list_applications",
        "description": "List saved applications, optionally filtered by status.",
        "parameters": {
            "type": "object",
            "properties": {"status": {"type": "string", "enum": STATUSES}},
        },
    },
    {
        "name": "update_status",
        "description": "Change the status of one saved application.",
        "parameters": {
            "type": "object",
            "properties": {
                "company": {"type": "string"},
                "new_status": {"type": "string", "enum": STATUSES},
                "role": {"type": "string", "description": "Only needed if the company has several roles"},
            },
            "required": ["company", "new_status"],
        },
    },
    {
        "name": "upcoming_deadlines",
        "description": "Show applications with deadlines in the next N days, plus overdue ones that are still only Planned.",
        "parameters": {
            "type": "object",
            "properties": {"days": {"type": "integer", "description": "Look-ahead window in days, default 7"}},
        },
    },
    {
        "name": "pipeline_summary",
        "description": "Count applications per status and show the next deadline.",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "name": "delete_application",
        "description": "Delete an application. Two-step: the first call only asks for confirmation. Call it again with confirm=true only after the user explicitly confirms in a later message.",
        "parameters": {
            "type": "object",
            "properties": {
                "company": {"type": "string"},
                "confirm": {"type": "boolean"},
                "role": {"type": "string"},
            },
            "required": ["company"],
        },
    },
    {
        "name": "draft_followup_email",
        "description": "Write a follow-up email DRAFT for a saved application. It never sends anything.",
        "parameters": {
            "type": "object",
            "properties": {
                "company": {"type": "string"},
                "role": {"type": "string"},
                "tone": {"type": "string", "enum": ["polite", "enthusiastic"]},
            },
            "required": ["company"],
        },
    },
    {
        "name": "check_github_repo",
        "description": "Look up a public GitHub repository (stars, forks, language, last update) using the GitHub API.",
        "parameters": {
            "type": "object",
            "properties": {"repo": {"type": "string", "description": "owner/name, for example MariaZafar22/NoteWise-Study-Companion"}},
            "required": ["repo"],
        },
    },
    {
        "name": "remember_preference",
        "description": "Save a lasting fact about the user (for example name or target_role) so it is remembered in future sessions.",
        "parameters": {
            "type": "object",
            "properties": {
                "key": {"type": "string", "description": "lowercase_with_underscores, e.g. name, target_role"},
                "value": {"type": "string"},
            },
            "required": ["key", "value"],
        },
    },
    {
        "name": "recall_preferences",
        "description": "Return everything saved with remember_preference.",
        "parameters": {"type": "object", "properties": {}},
    },
]


def fail(message, **extra):
    return {"ok": False, "error": message, **extra}


def default_http_get(url, timeout=8):
    req = request.Request(
        url, headers={"User-Agent": "dastak-agent", "Accept": "application/vnd.github+json"}
    )
    with request.urlopen(req, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


class ToolRegistry:
    def __init__(self, db: Database, today_fn=date.today, http_get=default_http_get):
        self.db = db
        self.today_fn = today_fn
        self.http_get = http_get
        self.specs = TOOL_SPECS
        self.turn = 0
        self.pending_delete = None  # {"id": int, "turn": int}
        self._schemas = {s["name"]: s["parameters"] for s in TOOL_SPECS}
        self._tools = {s["name"]: getattr(self, s["name"]) for s in TOOL_SPECS}

    # ---------- agent-facing helpers ----------
    def new_turn(self):
        """Called once per user message. Used to enforce human confirmation."""
        self.turn += 1

    def preferences_text(self):
        prefs = self.db.prefs()
        return ", ".join(f"{k}={v}" for k, v in prefs.items())

    def call(self, name, args):
        if name not in self._tools:
            return fail(f"Unknown tool '{name}'. Available: {', '.join(self._tools)}")
        schema = self._schemas[name]
        props = schema.get("properties", {})
        args = dict(args or {})
        unexpected = sorted(set(args) - set(props))
        if unexpected:
            return fail(f"Unexpected argument(s) for {name}: {', '.join(unexpected)}")
        missing = [r for r in schema.get("required", []) if args.get(r) in (None, "")]
        if missing:
            return fail(f"Missing required argument(s) for {name}: {', '.join(missing)}")
        try:
            for key, value in list(args.items()):
                kind = props[key]["type"]
                if kind == "integer":
                    args[key] = int(value)
                elif kind == "boolean":
                    args[key] = value if isinstance(value, bool) else str(value).lower() == "true"
            return self._tools[name](**args)
        except (ValueError, TypeError) as exc:
            return fail(str(exc))
        except Exception as exc:  # never leak a stack trace to the model
            return fail(f"{name} failed ({type(exc).__name__})")

    # ---------- tools ----------
    def get_current_date(self):
        today = self.today_fn()
        return {"ok": True, "date": today.isoformat(), "weekday": today.strftime("%A")}

    def add_application(self, company, role, deadline=None, status=None, notes=""):
        try:
            row = self.db.add(company, role, deadline, status, notes)
        except DuplicateError as exc:
            return fail(str(exc))
        return {"ok": True, "application": row}

    def list_applications(self, status=None):
        rows = self.db.list(status)
        return {"ok": True, "count": len(rows), "applications": rows[:50], "truncated": len(rows) > 50}

    def _single(self, company, role=None):
        matches = self.db.find(company, role)
        if not matches:
            return None, fail(f"No application found for '{company}'")
        if len(matches) > 1:
            roles = ", ".join(f"{m['role']} at {m['company']}" for m in matches)
            return None, fail(f"More than one match: {roles}. Ask the user which role they mean.")
        return matches[0], None

    def update_status(self, company, new_status, role=None):
        match, problem = self._single(company, role)
        if problem:
            return problem
        return {"ok": True, "application": self.db.update_status(match["id"], new_status)}

    def upcoming_deadlines(self, days=7):
        days = max(1, min(int(days), 90))
        upcoming, overdue = self.db.upcoming(self.today_fn(), days)
        return {"ok": True, "days": days, "upcoming": upcoming, "overdue": overdue}

    def pipeline_summary(self):
        counts = self.db.counts()
        today = self.today_fn()
        upcoming, _ = self.db.upcoming(today, 365)
        nxt = upcoming[0] if upcoming else None
        return {"ok": True, "total": sum(counts.values()), "counts": counts, "next_deadline": nxt}

    def delete_application(self, company, confirm=False, role=None):
        match, problem = self._single(company, role)
        if problem:
            return problem
        label = f"{match['role']} at {match['company']}"
        pending = self.pending_delete
        # Human-in-the-loop: confirmation only counts if it comes in a LATER user turn.
        if confirm and pending and pending["id"] == match["id"] and pending["turn"] < self.turn:
            self.db.delete(match["id"])
            self.pending_delete = None
            return {"ok": True, "deleted": label}
        self.pending_delete = {"id": match["id"], "turn": self.turn}
        return {
            "ok": False,
            "needs_confirmation": True,
            "target": label,
            "message": f"This will permanently delete {label}. Ask the user to confirm in their next message.",
        }

    def draft_followup_email(self, company, role=None, tone="polite"):
        match, problem = self._single(company, role)
        if problem:
            return problem
        name = self.db.prefs().get("name", "[Your Name]")
        warm = tone == "enthusiastic"
        if match["status"] == "Interview":
            subject = f"Thank you - {match['role']} interview"
            opening = "Thank you for taking the time to speak with me about the " + match["role"] + " position."
        else:
            subject = f"Following up on my {match['role']} application"
            opening = "I hope you are well. I recently applied for the " + match["role"] + " position and wanted to follow up."
        closing = (
            "I am very excited about this opportunity and would love to hear about the next steps."
            if warm
            else "I would appreciate any update you can share on the next steps."
        )
        body = f"Dear {match['company']} Hiring Team,\n\n{opening}\n\n{closing}\n\nKind regards,\n{name}"
        return {"ok": True, "subject": subject, "body": body, "sent": False, "note": "Draft only. Nothing was sent."}

    def check_github_repo(self, repo):
        repo = clean_text(repo, "repo", 201)
        if not REPO_RE.match(repo):
            return fail("repo must look like owner/name, for example MariaZafar22/NoteWise-Study-Companion")
        try:
            data = self.http_get(f"https://api.github.com/repos/{repo}")
        except error.HTTPError as exc:
            if exc.code == 404:
                return fail(f"Repository '{repo}' was not found (or is private)")
            if exc.code in (403, 429):
                return fail("GitHub rate limit reached. Try again in a few minutes.")
            return fail(f"GitHub returned an error ({exc.code})")
        except (error.URLError, TimeoutError, OSError):
            return fail("Could not reach GitHub. Check the internet connection.")
        return {
            "ok": True,
            "repo": data.get("full_name", repo),
            "description": (data.get("description") or "")[:200],
            "stars": data.get("stargazers_count", 0),
            "forks": data.get("forks_count", 0),
            "language": data.get("language"),
            "last_updated": data.get("pushed_at") or data.get("updated_at"),
            "url": data.get("html_url"),
        }

    def remember_preference(self, key, value):
        key = clean_text(key, "key", 30).lower()
        if not PREF_KEY_RE.match(key):
            return fail("key must use lowercase letters and underscores only")
        self.db.set_pref(key, clean_text(value, "value", 200))
        return {"ok": True, "saved": {key: value}}

    def recall_preferences(self):
        return {"ok": True, "preferences": self.db.prefs()}
