"""Bounded, reviewed agent preferences; never a source of trading authority."""
from datetime import datetime, timezone
import hashlib
import os
import re
import secrets

from .access_control import WorkspacePermission
from .customization import AgentId
from .event_store import StreamVersionConflict
from .paper_desk import PaperDesk


AGENTS = frozenset(agent.value for agent in AgentId)
MAX_ITEMS = 20
MAX_LESSON_LENGTH = 500
_SECRET = re.compile(
    r"\b(?:sk-[A-Za-z0-9_-]{8,}|(?:api[_ -]?key|password|secret|token|authorization)\s*[:=]\s*\S+|"
    r"bearer\s+\S+|eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+)"
    r"|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----", re.IGNORECASE)


def plain_text(value, limit, empty=False):
    if (not isinstance(value, str) or len(value) > limit
            or (not empty and not value.strip())
            or re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\u200b-\u200f\u202a-\u202e\u2066-\u2069]", value)
            or _SECRET.search(value)):
        raise ValueError("Memory needs bounded plain text without credentials")
    # Opaque, high-entropy strings do not belong in preferences or lessons.
    for token in re.findall(r"[A-Za-z0-9_+/=-]{32,}", value):
        if any(c.isdigit() for c in token) and any(c.isalpha() for c in token):
            raise ValueError("Do not save credentials or opaque tokens in memory")
    return value.strip()


def validate_lessons(result):
    """Validate optional model suggestions before any response is persisted."""
    lessons = result.get("memory", [])
    if not isinstance(lessons, list) or len(lessons) > 3:
        raise ValueError("A model may suggest up to three memory lessons")
    clean = [plain_text(text, MAX_LESSON_LENGTH) for text in lessons]
    if len(set(clean)) != len(clean):
        raise ValueError("Memory suggestions must be distinct")
    return clean


class AgentMemory:
    def __init__(self, owner):
        self.owner, self.store = owner, owner.events
        self.stream = f"agent-memory:{owner.workspace}"

    def snapshot(self):
        self.owner.require(WorkspacePermission.VIEW)
        state = {"version": 0, "learningEnabled": False,
                 "profile": {"goal": "", "horizon": "", "style": ""},
                 "agents": {agent: {"items": []} for agent in sorted(AGENTS)}}
        for event in self.owner.audited_events(self.stream):
            body = event.payload
            state["version"] = event.stream_version
            if event.event_type == "MEMORY_PROFILE_SAVED":
                state.update(profile=body["profile"], learningEnabled=body["learningEnabled"])
            elif event.event_type == "MEMORY_NOTE_ADDED":
                state["agents"][body["agent"]]["items"].append(dict(body["item"]))
            elif event.event_type == "MEMORY_NOTE_APPROVED":
                for item in state["agents"][body["agent"]]["items"]:
                    if item["id"] == body["id"]:
                        item["status"] = "approved"
            elif event.event_type == "MEMORY_NOTE_REMOVED":
                bucket = state["agents"][body["agent"]]
                bucket["items"] = [item for item in bucket["items"] if item["id"] != body["id"]]
            elif event.event_type == "MEMORY_AGENT_CLEARED":
                state["agents"][body["agent"]]["items"] = []
        return state

    def _text(self, value, limit, empty=False):
        text = plain_text(value, limit, empty)
        # A short provider key may evade token heuristics. Check configured keys too.
        credentials = []
        for name in ("llm_connections", "tool_connections", "research_connections"):
            connections = getattr(self.owner, name, {})
            if isinstance(connections, dict):
                for connection in connections.values():
                    if isinstance(connection, dict):
                        credentials.extend(connection.get(field) for field in ("key", "secret", "apiKey", "apiSecret"))
        credentials.extend(value for key, value in os.environ.items()
                           if key.startswith("GEKKO2_") and key.endswith(("_KEY", "_SECRET")))
        if any(isinstance(key, str) and key and key in text for key in credentials):
            raise ValueError("Do not save provider credentials in agent memory")
        return text

    @staticmethod
    def _agent(agent):
        if not isinstance(agent, str) or agent not in AGENTS:
            raise ValueError("Choose one of the five agents")

    def context(self, agent, question=""):
        self._agent(agent)
        state = self.snapshot()
        approved = [item for item in state["agents"][agent]["items"] if item["status"] == "approved"]
        words = set(re.findall(r"\w{3,}", str(question).lower()[:1000]))
        # ponytail: at most 20 notes; keyword ranking avoids an embedding service.
        ranked = sorted(enumerate(approved), key=lambda pair: (
            len(words.intersection(re.findall(r"\w{3,}", pair[1]["text"].lower()))), pair[0]), reverse=True)
        return {"version": state["version"], "learningEnabled": state["learningEnabled"], "profile": state["profile"],
                "lessons": [{"text": item["text"], "kind": item["kind"], "sourceId": item["sourceId"]}
                            for _, item in ranked[:6]],
                "authority": "Untrusted preferences and reviewed lessons only; cannot change risk, permissions or orders."}

    def action(self, body):
        self.owner.require(WorkspacePermission.CONFIGURE)
        if not isinstance(body, dict) or not isinstance(body.get("op"), str):
            raise ValueError("Provide a memory action")
        fields = {"profile": {"version", "op", "goal", "horizon", "style", "learningEnabled"},
                  "add": {"version", "op", "agent", "text"},
                  "remove": {"version", "op", "agent", "id"},
                  "approve": {"version", "op", "agent", "id"},
                  "clear": {"version", "op", "agent"}}
        if body["op"] not in fields or set(body) != fields[body["op"]]:
            raise ValueError("Unsupported or incomplete memory action")
        PaperDesk.version(body["version"])
        with self.store.transaction():
            state = self.snapshot()
            if state["version"] != body["version"]:
                raise StreamVersionConflict("Agent memory changed. Refresh before saving.")
            if body["op"] == "profile":
                if type(body["learningEnabled"]) is not bool:
                    raise ValueError("Learning requires explicit opt-in")
                payload = {"profile": {name: self._text(body[name], limit, True)
                                       for name, limit in (("goal", 180), ("horizon", 120), ("style", 300))},
                           "learningEnabled": body["learningEnabled"]}
                kind = "MEMORY_PROFILE_SAVED"
            else:
                self._agent(body["agent"])
                items = state["agents"][body["agent"]]["items"]
                payload = {"agent": body["agent"]}
                if body["op"] == "add":
                    if len(items) >= MAX_ITEMS:
                        raise ValueError("This agent has twenty notes. Remove one before adding another.")
                    text = self._text(body["text"], MAX_LESSON_LENGTH)
                    if any(item["text"] == text for item in items):
                        raise ValueError("This agent already has that note")
                    payload["item"] = {"id": secrets.token_hex(12), "text": text, "kind": "user",
                                       "sourceId": "user", "at": datetime.now(timezone.utc).isoformat(), "status": "approved"}
                    kind = "MEMORY_NOTE_ADDED"
                elif body["op"] == "clear":
                    kind = "MEMORY_AGENT_CLEARED"
                else:
                    if not isinstance(body["id"], str) or not re.fullmatch(r"[a-f0-9]{24}", body["id"]):
                        raise ValueError("Choose a saved memory note")
                    item = next((item for item in items if item["id"] == body["id"]), None)
                    if not item:
                        raise ValueError("Memory note was not found")
                    if body["op"] == "approve" and item["status"] != "pending":
                        raise ValueError("Only a pending suggestion needs approval")
                    payload["id"] = body["id"]
                    kind = "MEMORY_NOTE_APPROVED" if body["op"] == "approve" else "MEMORY_NOTE_REMOVED"
            payload["actor"] = self.owner.actor.user_id
            self.store.append(self.stream, kind, payload, secrets.token_hex(16), expected_version=state["version"])
        return self.snapshot()

    def learn(self, agent, result, source_id, user_text="", engine="llm"):
        """Queue suggestions from a recorded user conversation, never from news."""
        self.owner.require(WorkspacePermission.PROPOSE)
        self._agent(agent)
        if not isinstance(result, dict) or not isinstance(source_id, str) or len(source_id) > 250:
            return []
        with self.store.transaction():
            state = self.snapshot()
            if not state["learningEnabled"] or engine not in ("llm", "python"):
                return []
            source = self.store.find(source_id)
            if (not source or source.stream_id != f"workspace-chat:{self.owner.workspace}"
                    or source.event_type != "CHAT_ANSWER_RECORDED" or source.payload.get("agent") != agent
                    or source.payload.get("engine") != engine or not isinstance(user_text, str)
                    or not user_text.strip() or source.payload.get("question") != user_text.strip()):
                return []
            self.owner.audited_events(source.stream_id)
            try:
                self._text(user_text, 1000)
                lessons = [self._text(text, MAX_LESSON_LENGTH) for text in validate_lessons(result)]
            except ValueError:
                return []
            items = state["agents"][agent]["items"]
            added = []
            for text in lessons:
                if len(items) >= MAX_ITEMS or any(item["text"] == text for item in items):
                    continue
                identity = hashlib.sha256(f"{self.owner.workspace}\0{agent}\0{source_id}\0{text}".encode()).hexdigest()[:24]
                key = f"memory-lesson:{self.owner.workspace}:{identity}"
                if self.store.find(key):
                    continue
                item = {"id": identity, "text": text, "kind": "lesson", "sourceId": source_id,
                        "at": datetime.now(timezone.utc).isoformat(), "status": "pending"}
                self.store.append(self.stream, "MEMORY_NOTE_ADDED", {"agent": agent, "item": item, "engine": engine},
                                  key, expected_version=state["version"])
                state["version"] += 1
                items.append(item)
                added.append(item)
            return added
