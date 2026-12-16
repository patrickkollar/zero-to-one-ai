"""Evidence-first, one-question-at-a-time CIP interview workflow.

This module prepares a review queue from canonical profile observations.
It never turns an observation into an interview question until the user has
reviewed existing evidence and marked the item unresolved.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


QUESTION_TEMPLATES = {
    "role_representation_discrepancy": "Which of the source representations is accurate, and what should the career record say?",
    "ownership_or_accountability": "What did you personally own or have authority to decide?",
    "metric_definition_or_attribution": "How was this result measured?",
    "personal_contribution_or_technical_depth": "Which parts did you personally implement or configure, rather than oversee or coordinate?",
    "decision_authority_or_contribution": "What decisions were yours to make, and which were made by another function?",
    "organizational_scope": "What was the actual team and organizational scope you were accountable for?",
    "credential_or_qualification": "What is the exact credential or qualification, and when was it completed?",
    "career_history_detail": "Which employment dates or title should the canonical record use?",
    "career_preference_or_boundary": "Is this a preference or a firm boundary for your next role?",
    "claim_context_or_support": "What is the most important context needed to represent this claim accurately?",
    "unclear_or_unclassified": "What is the most important missing context needed to represent this accurately?",
}


def _priority(record: dict[str, Any]) -> tuple[int, int, str]:
    materiality = record.get("materiality")
    jnf = record.get("jnf_relevance")
    materiality_score = {"material": 3, "useful": 2, "optional": 0}.get(materiality, 1)
    jnf_score = {"high": 3, "potentially_high": 2, "job_dependent": 1}.get(jnf, 0)
    return (-materiality_score, -jnf_score, str(record.get("record_id", "")))


def build_review_queue(profile: dict[str, Any], limit: int | None = None) -> list[dict[str, Any]]:
    """Return actionable observations in evidence-review-first order."""
    candidates = []
    for record in profile.get("records", {}).get("open_observations", []):
        if not isinstance(record, dict) or record.get("record_status") != "active":
            continue
        if record.get("review", {}).get("status") in {"confirmed", "deferred"}:
            continue
        if record.get("materiality") == "optional":
            continue
        if record.get("recommended_action") == "no_action_for_now":
            continue

        investigation = record.get("investigation", {})
        evidence_status = investigation.get("evidence_review_status", "not_reviewed")
        if evidence_status in {"reviewed_resolved", "interview_captured"}:
            continue

        uncertainty = record.get("uncertainty_type", "unclear_or_unclassified")
        candidates.append({
            "record_id": record["record_id"],
            "claim": record.get("claim"),
            "topic": record.get("category"),
            "materiality": record.get("materiality"),
            "jnf_relevance": record.get("jnf_relevance"),
            "sources": record.get("sources", []),
            "stage": "interview" if evidence_status == "reviewed_unresolved" else "source_review",
            "evidence_review_status": evidence_status,
            "review_instruction": (
                "Compare the cited source material and any existing career records. "
                "Do not ask the person yet."
                if evidence_status == "not_reviewed"
                else "Existing evidence has been reviewed and the uncertainty remains. "
                     "Ask one focused question."
            ),
            "question": QUESTION_TEMPLATES.get(uncertainty) if evidence_status == "reviewed_unresolved" else None,
            "uncertainty_type": uncertainty,
        })

    candidates.sort(key=_priority)
    return candidates[:limit] if limit is not None else candidates


def mark_evidence_review(
    profile: dict[str, Any],
    observation_id: str,
    status: str,
    notes: str | None = None,
    reviewed_at: str | None = None,
) -> dict[str, Any]:
    """Update the evidence-review gate for one observation in-place."""
    if status not in {"reviewed_unresolved", "reviewed_resolved"}:
        raise ValueError("status must be reviewed_unresolved or reviewed_resolved")
    for record in profile.get("records", {}).get("open_observations", []):
        if record.get("record_id") == observation_id:
            record["investigation"] = {
                "evidence_review_status": status,
                "evidence_review_notes": notes,
                "evidence_reviewed_at": reviewed_at or datetime.now(timezone.utc).isoformat(),
            }
            return record
    raise KeyError(f"Observation not found: {observation_id}")


def mark_interview_captured(
    profile: dict[str, Any],
    observation_id: str,
    interview_record_id: str,
    captured_at: str | None = None,
) -> dict[str, Any]:
    """Mark an observation as captured so it is not repeatedly prompted."""
    for record in profile.get("records", {}).get("open_observations", []):
        if record.get("record_id") == observation_id:
            investigation = dict(record.get("investigation", {}))
            if investigation.get("evidence_review_status") != "reviewed_unresolved":
                raise ValueError("Observation must be reviewed and unresolved before capture")
            investigation.update({
                "evidence_review_status": "interview_captured",
                "interview_record_id": interview_record_id,
                "interview_captured_at": captured_at or datetime.now(timezone.utc).isoformat(),
            })
            record["investigation"] = investigation
            return record
    raise KeyError(f"Observation not found: {observation_id}")


def create_interview_record(
    observation: dict[str, Any],
    answer: str,
    source_name: str = "CIP interview",
    captured_at: str | None = None,
) -> dict[str, Any]:
    """Create a raw interview observation compatible with synthesize.py."""
    answer = answer.strip()
    if not answer:
        raise ValueError("answer must not be empty")
    investigation = observation.get("investigation", {})
    if investigation.get("evidence_review_status") != "reviewed_unresolved":
        raise ValueError("Review existing evidence and mark the observation unresolved before interviewing")

    observation_id = observation.get("record_id")
    if not observation_id:
        raise ValueError("observation must have a stable record_id")
    question = QUESTION_TEMPLATES.get(
        observation.get("uncertainty_type", "unclear_or_unclassified"),
        QUESTION_TEMPLATES["unclear_or_unclassified"],
    )
    captured_at = captured_at or datetime.now(timezone.utc).isoformat()
    digest = hashlib.sha256(
        f"{observation_id}|{question}|{answer}|{captured_at}".encode("utf-8")
    ).hexdigest()[:20]
    return {
        "record_type": "career_interview_observation",
        "record_id": f"cip_interview_{digest}",
        "captured_at": captured_at,
        "source": {
            "source_type": "user_interview",
            "source_name": source_name,
            "source_status": "user_reported_account",
            "verification_note": "Raw user-reported answer; not independently verified.",
        },
        "interview_observations": [{
            "observation_id": observation_id,
            "question": question,
            "raw_answer": answer,
            "structured_insights": [],
            "uncertainties_resolved_or_reduced": [],
            "uncertainties_remaining": [],
        }],
        "cross_interview_synthesis": {
            "candidate_capability_hypotheses": [],
        },
    }


def save_interview_record(
    record: dict[str, Any],
    output_dir: str | Path,
) -> Path:
    """Persist a raw interview record without overwriting an existing record."""
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    path = output / f"{record['record_id']}.json"
    if path.exists():
        existing = json.loads(path.read_text(encoding="utf-8"))
        if existing != record:
            raise FileExistsError(f"Refusing to overwrite different interview record: {path}")
        return path
    path.write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path
