"""Audited user-bounded research parameter changes, never account limits or orders."""
from datetime import datetime, timezone
import re
from .access_control import WorkspacePermission
from .customization import ParameterBoundary
from .event_store import StreamVersionConflict
from .paper_desk import DeskBlocked, PaperDesk
from .paper_research import PaperResearch, signal, rotation_signals
from .presets import RESEARCH_PARAMETER_LIMITS, research_parameters

class LocalAdaptation:
    def __init__(self, owner):
        self.owner, self.store = owner, owner.events
        self.policy_stream = f"adaptation-policy:{owner.workspace}"
        self.draft_stream = f"adaptation-drafts:{owner.workspace}"

    def policy(self):
        events = self.owner.audited_events(self.policy_stream)
        return {"version":events[-1].stream_version if events else 0,
                **(events[-1].payload if events else {"enabled":True,"automatic":True,"boundaries":{}})}

    def snapshot(self):
        items = {}
        for event in self.owner.audited_events(self.draft_stream):
            if event.event_type == "ADAPTATION_PROPOSED":
                items[event.payload["id"]] = {**event.payload,"status":"pending"}
            else:
                items[event.payload["id"]].update(status=event.payload["status"])
        return {"policy":self.policy(),"items":list(items.values())[-20:]}

    def configure(self, body):
        self.owner.require(WorkspacePermission.CONFIGURE)
        if not isinstance(body,dict) or set(body)!={"version","enabled","automatic","boundaries"}:
            raise ValueError("Expected adaptation policy")
        PaperDesk.version(body["version"])
        if type(body["enabled"]) is not bool or type(body["automatic"]) is not bool or not isinstance(body["boundaries"],dict):
            raise ValueError("Invalid adaptation policy")
        for strategy, parameters in body["boundaries"].items():
            if strategy not in RESEARCH_PARAMETER_LIMITS or not isinstance(parameters,dict):
                raise ValueError("Only research strategy parameters may adapt")
            for name, bounds in parameters.items():
                rule = RESEARCH_PARAMETER_LIMITS[strategy].get(name)
                if not rule or not isinstance(bounds,dict) or set(bounds)!={"minimum","maximum"}:
                    raise ValueError("Unknown adaptation boundary")
                minimum, maximum = bounds["minimum"], bounds["maximum"]
                allowed = ParameterBoundary(rule["minimum"],rule["maximum"],rule["step"])
                if not allowed.accepts(minimum) or not allowed.accepts(maximum) or minimum>maximum:
                    raise ValueError("Boundary exceeds supported limits or step")
        self.store.append(self.policy_stream,"ADAPTATION_POLICY_SAVED",
                          {k:v for k,v in body.items() if k!="version"},f"policy:{self.owner.workspace}:{body['version']}",expected_version=body["version"])

    def validate(self, draft):
        policy = self.policy()
        if not policy["enabled"] or draft["policyVersion"]!=policy["version"]:
            raise DeskBlocked("Adaptation disabled or its boundaries changed")
        research = PaperResearch(self.owner)
        if draft["versions"]!=research.versions() or datetime.fromisoformat(draft["expiresAt"])<=datetime.now(timezone.utc):
            raise DeskBlocked("Adaptation evidence changed or expired. Propose again from fresh research.")
        library = self.owner.library()
        strategy = draft["strategy"]
        if strategy not in library["selected"]:
            raise DeskBlocked("Only selected research strategies may adapt")
        changed = {s:dict(p) for s,p in library["parameters"].items()}
        for name,value in draft["changes"].items():
            bound = policy["boundaries"].get(strategy,{}).get(name)
            rule = RESEARCH_PARAMETER_LIMITS.get(strategy,{}).get(name)
            if not bound or not rule or not ParameterBoundary(bound["minimum"],bound["maximum"],rule["step"]).accepts(value):
                raise DeskBlocked("Change is outside your approved parameter boundaries")
            changed[strategy][name]=value
        if changed==library["parameters"]:
            raise ValueError("Propose at least one different parameter value")
        return research_parameters(changed)

    def propose(self, body):
        self.owner.require(WorkspacePermission.PROPOSE)
        if not isinstance(body,dict) or set(body)!={"id","runId","strategy","changes","reason"}:
            raise ValueError("Expected a bounded adaptation proposal")
        if (not isinstance(body["id"],str) or not re.fullmatch(r"[A-Za-z0-9-]{1,80}",body["id"])
                or not isinstance(body["changes"],dict) or not body["changes"]
                or not isinstance(body["reason"],str) or not 1<=len(body["reason"].strip())<=500):
            raise ValueError("Invalid adaptation identity or explanation")
        previous = self.store.find(f"adaptation:{self.owner.workspace}:{body['id']}")
        if previous:
            if previous.payload["request"]!=body:raise ValueError("Adaptation identity reused")
            return
        self.owner.audited_events(f"research:{self.owner.workspace}:runs")
        run = self.store.find(f"research-run:{self.owner.workspace}:{body['runId']}")
        if not run:raise DeskBlocked("Research evidence not found")
        draft = {**body,"request":body,"versions":{k:run.payload[k] for k in PaperResearch(self.owner).versions()},
                 "policyVersion":self.policy()["version"],"expiresAt":run.payload["expiresAt"],"actor":self.owner.actor.user_id}
        parameters = self.validate(draft)
        windows = PaperResearch(self.owner).analysis_windows(datetime.fromisoformat(run.payload["at"]))
        draft["timeframe"] = self.owner.library()["timeframe"]
        before = self.owner.library()["parameters"][body["strategy"]]
        after = parameters[body["strategy"]]
        evidence=[]
        old_rotation=rotation_signals(windows,before) if body["strategy"]=="rotation" else {}
        new_rotation=rotation_signals(windows,after) if body["strategy"]=="rotation" else {}
        for symbol,window in windows.items():
            old=old_rotation[symbol] if old_rotation else signal(body["strategy"],window["rows"],before)
            new=new_rotation[symbol] if new_rotation else signal(body["strategy"],window["rows"],after)
            evidence.append({"symbol":symbol,"historyId":window["id"],"timeframe":draft["timeframe"],"barCount":window["count"],"before":old[2],"after":new[2],"matchedBefore":old[0],"matchedAfter":new[0]})
        draft.update(before=before,after=after,evidence=evidence)
        self.store.append(self.draft_stream,"ADAPTATION_PROPOSED",draft,f"adaptation:{self.owner.workspace}:{body['id']}")
        if self.policy()["automatic"]:
            self.apply(draft)

    def apply(self,draft):
        self.owner.require(WorkspacePermission.CONFIGURE)
        parameters=self.validate(draft)
        library=self.owner.library()
        self.owner.save_library({"version":library["version"],"selected":library["selected"],"parameters":parameters})
        self.store.append(self.draft_stream,"ADAPTATION_DECIDED",{"id":draft["id"],"status":"applied","actor":self.owner.actor.user_id},f"adaptation-applied:{self.owner.workspace}:{draft['id']}")

    def decide(self,body):
        self.owner.require(WorkspacePermission.CONFIGURE)
        if not isinstance(body,dict) or set(body)!={"id","decision"} or body["decision"] not in ("apply","reject"):
            raise ValueError("Expected adaptation decision")
        draft=next((d for d in self.snapshot()["items"] if d["id"]==body["id"]),None)
        if not draft:raise ValueError("Adaptation not found")
        if draft["status"]!="pending":
            if draft["status"]==("applied" if body["decision"]=="apply" else "rejected"):return
            raise StreamVersionConflict("Adaptation already decided")
        if body["decision"]=="apply":self.apply(draft)
        else:self.store.append(self.draft_stream,"ADAPTATION_DECIDED",{"id":draft["id"],"status":"rejected","actor":self.owner.actor.user_id},f"adaptation-rejected:{self.owner.workspace}:{draft['id']}")
