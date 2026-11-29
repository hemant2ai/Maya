"""Public square feed, rumor cascade tracking & machine-enforced Delta institutions."""

from __future__ import annotations

from typing import Any


class SocialSquareAndInstitutions:
    """Manages threaded posts, network-gated visibility, proposals & enforced rules."""

    def __init__(self) -> None:
        self.posts: list[dict[str, Any]] = []
        self.post_counter = 0
        self.proposals: list[dict[str, Any]] = []
        self.proposal_counter = 0
        self.institutions: list[dict[str, Any]] = []
        self.active_rules: dict[str, dict[str, Any]] = {}
        self.coalitions: dict[str, set[str]] = {"pro_guild": set(), "skeptics_bloc": set()}

    def publish_post(
        self,
        *,
        tick: int,
        author: str,
        settlement: str,
        topic: str,
        text: str,
        evidence_ids: list[str],
        parent_post_id: str | None = None,
        root_post_id: str | None = None,
        is_rumor: bool = False,
        external_revelation: bool = False,
    ) -> dict[str, Any]:
        self.post_counter += 1
        pid = f"post-{self.post_counter:05d}"
        r_id = root_post_id or pid
        post = {
            "post_id": pid,
            "tick": tick,
            "author": author,
            "settlement": settlement,
            "topic": topic,
            "text": text,
            "evidence_ids": list(evidence_ids),
            "parent_post_id": parent_post_id,
            "root_post_id": r_id,
            "is_rumor": is_rumor,
            "external_revelation": external_revelation,
            "reached_agents": {author},
            "votes": {},
        }
        self.posts.append(post)
        return post

    def visible_posts_for_agent(self, agent: dict[str, Any], tick: int, limit: int = 5) -> list[dict[str, Any]]:
        """Visibility depends on settlement locality + network ties + recency."""
        aid = agent["agent_id"]
        ties = set(agent.get("social_ties") or [])
        local_city = agent["settlement"]
        candidates = []
        for p in reversed(self.posts):
            if tick - p["tick"] > 36:
                continue
            if p["author"] == aid:
                continue
            same_city = p["settlement"] == local_city
            is_tie = p["author"] in ties
            if same_city or is_tie or (tick - p["tick"] <= 3):
                p["reached_agents"].add(aid)
                candidates.append(p)
            if len(candidates) >= limit:
                break
        return candidates

    def propose_institution(
        self,
        *,
        tick: int,
        proposer: str,
        name: str,
        rule_id: str,
        rule_spec: dict[str, Any],
    ) -> dict[str, Any]:
        self.proposal_counter += 1
        prop = {
            "proposal_id": f"prop-{self.proposal_counter:04d}",
            "tick": tick,
            "proposer": proposer,
            "name": name,
            "rule_id": rule_id,
            "rule_spec": rule_spec,
            "votes_yes": {proposer},
            "votes_no": set(),
            "status": "OPEN",
        }
        self.proposals.append(prop)
        return prop

    def vote_proposal(self, prop_id: str, agent_id: str, support: bool, *, tick: int, min_votes: int = 5) -> dict[str, Any] | None:
        prop = next((x for x in self.proposals if x["proposal_id"] == prop_id), None)
        if not prop or prop["status"] != "OPEN":
            return None
        if support:
            prop["votes_yes"].add(agent_id)
            prop["votes_no"].discard(agent_id)
        else:
            prop["votes_no"].add(agent_id)
            prop["votes_yes"].discard(agent_id)

        if len(prop["votes_yes"]) >= min_votes and len(prop["votes_yes"]) > len(prop["votes_no"]):
            prop["status"] = "ENACTED"
            inst = {
                "name": prop["name"],
                "founded_tick": tick,
                "rule_id": prop["rule_id"],
                "rule_spec": prop["rule_spec"],
                "members": sorted(prop["votes_yes"]),
            }
            self.institutions.append(inst)
            self.active_rules[prop["rule_id"]] = prop["rule_spec"]
            self.coalitions["pro_guild"].update(prop["votes_yes"])
            self.coalitions["skeptics_bloc"].update(prop["votes_no"])
            return inst
        return None

    def enforce_rules_on_post(self, post: dict[str, Any], agent: dict[str, Any]) -> dict[str, Any] | None:
        """World-enforced rules (fines deducted directly from agent resources, not merely prompted)."""
        rule = self.active_rules.get("require_sample_on_water_claim")
        if not rule:
            return None
        txt = post["text"].lower()
        claims_water = any(k in txt for k in ("salin", "salt", "well", "water"))
        has_sample = any(str(e).startswith("obs-") for e in post.get("evidence_ids") or [])
        tagged_rumor = bool(post.get("is_rumor"))
        if claims_water and not has_sample and not tagged_rumor:
            fine = float(rule.get("fine_credit", 2.0))
            agent["resources"]["credit"] = round(max(0.0, agent["resources"]["credit"] - fine), 2)
            agent["violations"] = int(agent.get("violations") or 0) + 1
            return {"rule_id": "require_sample_on_water_claim", "agent": agent["agent_id"], "fine_credit": fine, "post_id": post["post_id"]}
        return None

    def cascade_sizes(self) -> list[int]:
        roots: dict[str, set[str]] = {}
        for p in self.posts:
            if p.get("external_revelation"):
                continue
            r = p["root_post_id"]
            roots.setdefault(r, set()).update(p["reached_agents"])
        return sorted((len(v) for v in roots.values()), reverse=True)

    def max_lineage_depth(self) -> int:
        depth_by_id: dict[str, int] = {}
        for p in self.posts:
            pid = p["post_id"]
            par = p.get("parent_post_id")
            depth_by_id[pid] = (depth_by_id.get(par, 1) + 1) if par else 1
        return max(depth_by_id.values(), default=0)
