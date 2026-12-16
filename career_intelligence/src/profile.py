"""Build and maintain the canonical, reviewable Career Intelligence Profile.

The synthesis is a derived snapshot. The canonical profile is the durable
record: it adds stable record IDs and a human-review layer while retaining
source provenance and uncertainty. This module is deterministic and makes no
LLM calls.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SYNTHESIS = PROJECT_ROOT / "career_intelligence" / "data" / "career_intelligence_synthesis.json"
DEFAULT_OUTPUT = PROJECT_ROOT / "career_intelligence" / "data" / "career_intelligence_profile.json"


def _normalise(value: Any) -> str:
    text = str(value or "").strip().lower()
    text = re.sub(r"[^\w]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _stable_id(record_type: str, identity: Any) -> str:
    payload = json.dumps(
        [record_type, identity], sort_keys=True, ensure_ascii=False, default=str
    )
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()[:20]
    return f"{record_type}_{digest}"


def _review_from_previous(previous: dict[str, Any] | None) -> dict[str, Any]:
    if previous and isinstance(previous.get("review"), dict):
        return dict(previous["review"])
    return {
        "status": "unreviewed",
        "confirmed_statement": None,
        "notes": None,
        "reviewed_at": None,
    }


def _make_record(
    record_type: str,
    identity: Any,
    claim: Any,
    source: dict[str, Any] | None,
    previous_records: dict[str, dict[str, Any]],
    **attributes: Any,
) -> dict[str, Any]:
    record_id = _stable_id(record_type, identity)
    previous = previous_records.get(record_id)
    record = {
        "record_id": record_id,
        "record_type": record_type,
        "claim": claim,
        "sources": [source] if source else [],
        "record_status": "active",
        "review": _review_from_previous(previous),
        "investigation": (
            dict(previous.get("investigation", {}))
            if previous and isinstance(previous.get("investigation"), dict)
            else {}
        ),
    }
    record.update(attributes)
    return record


def _source(name: Any, filename: Any, source_type: str = "resume_analysis") -> dict[str, Any] | None:
    if not name and not filename:
        return None
    return {
        "source_type": source_type,
        "source_name": name or filename,
        "source_file": filename,
    }


def _prior_records(profile: dict[str, Any] | None) -> dict[str, dict[str, Any]]:
    result: dict[str, dict[str, Any]] = {}
    if not profile:
        return result
    for records in profile.get("records", {}).values():
        if not isinstance(records, list):
            continue
        for record in records:
            if isinstance(record, dict) and record.get("record_id"):
                result[record["record_id"]] = record
    return result


def build_profile(
    synthesis: dict[str, Any],
    existing_profile: dict[str, Any] | None = None,
    generated_at: str | None = None,
) -> dict[str, Any]:
    """Create a canonical profile, preserving prior human review metadata.

    Records missing from the newest synthesis are retained and marked
    'not_in_latest_synthesis'; they are never silently deleted.
    """
    previous = _prior_records(existing_profile)
    records: dict[str, list[dict[str, Any]]] = {
        "professional_identity": [],
        "roles": [],
        "capabilities": [],
        "accomplishments": [],
        "development_signals": [],
        "career_direction_signals": [],
        "preferences": [],
        "repeated_themes": [],
        "open_observations": [],
        "interview_observations": [],
        "interview_capability_hypotheses": [],
    }
    seen: set[str] = set()

    def add(bucket: str, record: dict[str, Any]) -> None:
        records[bucket].append(record)
        seen.add(record["record_id"])

    for field, bucket, kind in (
        ("professional_identity_signals", "professional_identity", "identity"),
        ("capabilities", "capabilities", "capability"),
        ("accomplishments", "accomplishments", "accomplishment"),
        ("development_signals", "development_signals", "development"),
        ("career_direction_signals", "career_direction_signals", "career_direction"),
        ("preference_signals", "preferences", "preference"),
        ("repeated_themes", "repeated_themes", "theme"),
        ("open_questions", "open_observations", "observation"),
    ):
        for item in synthesis.get(field, []) or []:
            if not isinstance(item, dict):
                continue
            claim = item.get("statement") or item.get("theme") or item.get("text")
            if not claim:
                continue
            source = _source(item.get("source"), item.get("analysis_file"))
            identity = [
                _normalise(item.get("category") or item.get("topic") or kind),
                _normalise(claim),
                (source or {}).get("source_file"),
                (source or {}).get("source_name"),
            ]
            record = _make_record(
                kind, identity, claim, source, previous,
                category=item.get("category") or item.get("topic"),
                evidence_status=item.get("status", "observed"),
                confidence=item.get("confidence"),
                relationship=item.get("relationship"),
                materiality=item.get("materiality"),
                jnf_relevance=item.get("jnf_relevance"),
                recommended_action=item.get("recommended_action"),
                uncertainty_type=item.get("uncertainty_type"),
                investigation_guidance=item.get("investigation_guidance"),
                source_details={
                    key: item.get(key)
                    for key in ("notes", "source_wordings", "source_count", "sources")
                    if key in item
                },
            )
            add(bucket, record)

    # A role is retained as a source-specific representation. Differences are
    # evidence to reconcile, not something synthesis should silently collapse.
    for employer in synthesis.get("roles", []) or []:
        if not isinstance(employer, dict):
            continue
        for role in employer.get("representations", []) or []:
            if not isinstance(role, dict):
                continue
            source = _source(role.get("source"), role.get("analysis_file"))
            identity = [
                _normalise(role.get("employer")),
                _normalise(role.get("title")),
                _normalise(role.get("start_date")),
                _normalise(role.get("end_date")),
                (source or {}).get("source_file"),
            ]
            claim = {
                key: role.get(key)
                for key in (
                    "employer", "title", "start_date", "end_date",
                    "responsibilities", "scope", "accomplishments",
                )
            }
            add("roles", _make_record(
                "role", identity, claim, source, previous,
                evidence_status="observed_in_source",
            ))

    for item in synthesis.get("interview_observations", []) or []:
        if not isinstance(item, dict):
            continue
        identity = [
            item.get("record_id"), item.get("observation_id"),
            _normalise(item.get("question")), _normalise(item.get("raw_answer")),
        ]
        source = _source(item.get("source"), item.get("record_file"), "user_interview")
        add("interview_observations", _make_record(
            "interview_observation", identity,
            {
                "question": item.get("question"),
                "raw_answer": item.get("raw_answer"),
                "structured_insights": item.get("structured_insights", []),
                "uncertainties_resolved_or_reduced": item.get("uncertainties_resolved_or_reduced", []),
                "uncertainties_remaining": item.get("uncertainties_remaining", []),
                "verification_note": item.get("verification_note"),
            },
            source, previous,
            evidence_status=item.get("source_status", "user_reported"),
        ))

    for item in synthesis.get("interview_capability_hypotheses", []) or []:
        if not isinstance(item, dict):
            continue
        claim = item.get("capability") or item.get("statement") or item
        identity = [item.get("record_id"), _normalise(claim), item.get("record_file")]
        source = _source(item.get("source"), item.get("record_file"), "user_interview")
        add("interview_capability_hypotheses", _make_record(
            "capability_hypothesis", identity, claim, source, previous,
            evidence_status=item.get("status", "inferred"),
            limitations=item.get("limitations", []),
        ))

    # Keep historical records available when source material changes or is
    # removed. A human can explicitly supersede/archive them in the profile.
    for record_id, old in previous.items():
        if record_id not in seen:
            retained = dict(old)
            retained["record_status"] = "not_in_latest_synthesis"
            bucket = {
                "identity": "professional_identity",
                "role": "roles",
                "capability": "capabilities",
                "accomplishment": "accomplishments",
                "development": "development_signals",
                "career_direction": "career_direction_signals",
                "preference": "preferences",
                "theme": "repeated_themes",
                "observation": "open_observations",
                "interview_observation": "interview_observations",
                "capability_hypothesis": "interview_capability_hypotheses",
            }.get(retained.get("record_type"), "open_observations")
            records[bucket].append(retained)

    return {
        "profile_type": "canonical_career_intelligence_profile",
        "schema_version": "1.0",
        "profile_status": "provisional",
        "generated_at": generated_at or datetime.now(timezone.utc).isoformat(),
        "source_synthesis_generated_at": synthesis.get("generated_at"),
        "source_synthesis_schema_version": synthesis.get("schema_version"),
        "source_count": synthesis.get("source_count", 0),
        "interview_record_count": synthesis.get("interview_record_count", 0),
        "records": records,
        "relationships": synthesis.get("capability_network", {}),
        "role_discrepancies": synthesis.get("role_discrepancies", []),
        "provenance_policy": [
            "Source claims are preserved as claims, not independently verified facts.",
            "Resume-derived claims and user-reported interview accounts remain distinct.",
            "Inferences and hypotheses must not be represented as confirmed experience.",
            "Conflicting source representations remain unresolved until reviewed.",
            "A record absent from a later synthesis is retained and marked, not deleted.",
            "Repeated claims across documents are not independent verification.",
        ],
        "limitations": synthesis.get("limitations", []),
    }


def load_json(path: str | Path) -> dict[str, Any]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Expected a JSON object in {path}")
    return data


def save_profile(profile: dict[str, Any], output_path: str | Path = DEFAULT_OUTPUT) -> Path:
    """Persist an edited canonical profile as UTF-8 JSON."""
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(profile, indent=2, ensure_ascii=False) + "\\n",
        encoding="utf-8",
    )
    return output


def write_profile(
    synthesis_path: str | Path = DEFAULT_SYNTHESIS,
    output_path: str | Path = DEFAULT_OUTPUT,
) -> dict[str, Any]:
    synthesis = load_json(synthesis_path)
    output = Path(output_path)
    existing = load_json(output) if output.exists() else None
    profile = build_profile(synthesis, existing)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(profile, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return profile


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Build or refresh the canonical Career Intelligence Profile."
    )
    parser.add_argument("--synthesis", default=str(DEFAULT_SYNTHESIS))
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT))
    args = parser.parse_args()
    profile = write_profile(args.synthesis, args.output)
    counts = {name: len(items) for name, items in profile["records"].items()}
    print("Canonical Career Intelligence Profile built.")
    print(f"Schema version: {profile['schema_version']}")
    print(f"Record counts: {counts}")
    print(f"Output: {args.output}")


if __name__ == "__main__":
    main()
