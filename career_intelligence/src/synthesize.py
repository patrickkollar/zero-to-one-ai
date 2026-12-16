"""Career Intelligence synthesis engine.

Combines source-level resume analyses into a provisional career profile.

Design principles:
- Preserve source observations and their provenance.
- Distinguish experience, capabilities, accomplishments and evidence.
- Do not resolve conflicting claims automatically.
- Distinguish unresolved information from information worth asking about.
- Treat materiality and JNF relevance as preliminary heuristics.
- Do not turn every observation into an interview question.

This module is deterministic and does not call an LLM.
"""

import argparse
import json
import re
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[2]

DEFAULT_INPUT_DIR = (
    PROJECT_ROOT / "career_intelligence" / "data" / "resume_analyses"
)

DEFAULT_OUTPUT = (
    PROJECT_ROOT
    / "career_intelligence"
    / "data"
    / "career_intelligence_synthesis.json"
)

DEFAULT_INTERVIEW_DIR = (
    PROJECT_ROOT
    / "career_intelligence"
    / "data"
    / "interview_observations"
)


# ---------------------------------------------------------------------
# Text and date normalization
# ---------------------------------------------------------------------

def normalize_text(value: str) -> str:
    """Normalize text for deterministic comparisons."""
    value = value.lower().strip()
    value = re.sub(r"[\u2010-\u2015]", "-", value)
    value = re.sub(r"[^\w\s$%+.-]", " ", value)
    return re.sub(r"\s+", " ", value)


def normalize_date(value: Any) -> str:
    """Normalize common date formats without inventing precision."""
    if value is None:
        return ""

    raw = str(value).strip()

    if not raw:
        return ""

    compact = re.sub(r"\s+", " ", raw.lower().replace(",", " ")).strip()

    if compact in {
        "present",
        "current",
        "currently",
        "ongoing",
        "to present",
        "present day",
    }:
        return "present"

    compact = re.sub(r"\.$", "", compact)

    months = {
        "jan": "01",
        "january": "01",
        "feb": "02",
        "february": "02",
        "mar": "03",
        "march": "03",
        "apr": "04",
        "april": "04",
        "may": "05",
        "jun": "06",
        "june": "06",
        "jul": "07",
        "july": "07",
        "aug": "08",
        "august": "08",
        "sep": "09",
        "sept": "09",
        "september": "09",
        "oct": "10",
        "october": "10",
        "nov": "11",
        "november": "11",
        "dec": "12",
        "december": "12",
    }

    match = re.fullmatch(r"([a-z]+)\s+(\d{4})", compact)

    if match and match.group(1) in months:
        return f"{match.group(2)}-{months[match.group(1)]}"

    match = re.fullmatch(r"(\d{1,2})[/-](\d{4})", compact)

    if match and 1 <= int(match.group(1)) <= 12:
        return f"{match.group(2)}-{int(match.group(1)):02d}"

    match = re.fullmatch(r"(\d{4})[/-](\d{1,2})", compact)

    if match and 1 <= int(match.group(2)) <= 12:
        return f"{match.group(1)}-{int(match.group(2)):02d}"

    if re.fullmatch(r"\d{4}", compact):
        return compact

    return normalize_text(raw)


# ---------------------------------------------------------------------
# Loading and source attribution
# ---------------------------------------------------------------------

def get_source_name(analysis: dict[str, Any]) -> str:
    """Return a human-readable source name."""
    source = analysis.get("source", {})

    return (
        source.get("source_name")
        or source.get("location")
        or "Unknown source"
    )


def load_analysis_files(
    input_dir: str | Path,
) -> list[dict[str, Any]]:
    """Load all resume-analysis JSON files from a directory."""
    input_dir = Path(input_dir)

    if not input_dir.exists():
        raise FileNotFoundError(
            f"Analysis directory not found: {input_dir}"
        )

    files = sorted(input_dir.glob("*.json"))

    if not files:
        raise FileNotFoundError(
            f"No JSON analysis files found in: {input_dir}"
        )

    analyses = []

    for path in files:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ValueError(
                f"Invalid JSON in {path}: {exc}"
            ) from exc

        if not isinstance(data, dict):
            raise ValueError(
                f"Expected a JSON object in {path}"
            )

        analyses.append(
            {
                "_analysis_file": path.name,
                "_analysis_path": str(path),
                "analysis": data,
            }
        )

    return analyses


def load_interview_files(
    interview_dir: str | Path | None = DEFAULT_INTERVIEW_DIR,
) -> list[dict[str, Any]]:
    """Load structured interview records without changing source resume analyses."""
    if interview_dir is None:
        return []

    interview_dir = Path(interview_dir)
    if not interview_dir.exists():
        # Interview records are optional; a resume-only synthesis remains valid.
        return []

    records = []
    for path in sorted(interview_dir.glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid interview JSON in {path}: {exc}") from exc

        if not isinstance(data, dict):
            raise ValueError(f"Expected a JSON object in {path}")
        if data.get("record_type") != "career_interview_observation":
            # Avoid accidentally ingesting unrelated JSON files from this folder.
            continue

        records.append({
            "record_file": path.name,
            "record_path": str(path),
            "record": data,
        })
    return records


def build_interview_inventory(
    interview_records: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Flatten interview observations and capability hypotheses with provenance."""
    observations = []
    hypotheses = []

    for item in interview_records:
        record = item["record"]
        source = record.get("source", {})
        source_name = source.get("source_name", item["record_file"])

        for observation in record.get("interview_observations", []):
            if not isinstance(observation, dict):
                continue
            observations.append({
                "observation_id": observation.get("observation_id"),
                "question": observation.get("question"),
                "raw_answer": observation.get("raw_answer"),
                "structured_insights": observation.get("structured_insights", []),
                "uncertainties_resolved_or_reduced": observation.get(
                    "uncertainties_resolved_or_reduced", []
                ),
                "uncertainties_remaining": observation.get(
                    "uncertainties_remaining", []
                ),
                "source": source_name,
                "source_type": source.get("source_type", "user_interview"),
                "source_status": source.get("source_status", "user_reported_account"),
                "record_file": item["record_file"],
                "record_id": record.get("record_id"),
                "verification_note": source.get("verification_note"),
                "status": "preserved_user_interview_account",
            })

        cross_synthesis = record.get("cross_interview_synthesis", {})
        for hypothesis in cross_synthesis.get("candidate_capability_hypotheses", []):
            if not isinstance(hypothesis, dict):
                continue
            hypotheses.append({
                **hypothesis,
                "source": source_name,
                "record_file": item["record_file"],
                "record_id": record.get("record_id"),
                "status": hypothesis.get(
                    "status", "inferred_from_user_confirmed_observations"
                ),
            })

    return observations, hypotheses


def collect_signals(
    analyses: list[dict[str, Any]],
    field_name: str,
) -> list[dict[str, Any]]:
    """Collect source-attributed signals."""
    collected = []

    for item in analyses:
        analysis = item["analysis"]
        values = analysis.get(field_name, [])

        if not isinstance(values, list):
            continue

        for signal in values:
            if not isinstance(signal, dict):
                continue

            collected.append(
                {
                    "source_name": get_source_name(analysis),
                    "analysis_file": item["_analysis_file"],
                    "signal": signal,
                }
            )

    return collected


def collect_role_records(
    analyses: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Collect role representations without overwriting differences."""
    records = []

    for item in analyses:
        analysis = item["analysis"]
        roles = analysis.get("roles", [])

        if not isinstance(roles, list):
            continue

        for role in roles:
            if isinstance(role, dict):
                records.append(
                    {
                        "source_name": get_source_name(analysis),
                        "analysis_file": item["_analysis_file"],
                        "role": role,
                    }
                )

    return records


# ---------------------------------------------------------------------
# Source inventories
# ---------------------------------------------------------------------

def build_signal_inventory(
    analyses: list[dict[str, Any]],
    field_name: str,
) -> list[dict[str, Any]]:
    """Build a signal inventory while retaining its source."""
    results = []

    for item in collect_signals(analyses, field_name):
        signal = item["signal"]

        results.append(
            {
                "category": signal.get("category"),
                "statement": signal.get("statement"),
                "status": signal.get("status", "observed"),
                "confidence": signal.get("confidence", 0.0),
                "notes": signal.get("notes"),
                "source": item["source_name"],
                "analysis_file": item["analysis_file"],
            }
        )

    return results


def build_capability_inventory(
    analyses: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Build the capability inventory without inventing new capabilities."""
    results = []

    for item in collect_signals(analyses, "capability_signals"):
        signal = item["signal"]

        results.append(
            {
                "category": signal.get("category"),
                "statement": signal.get("statement"),
                "relationship": signal.get("relationship", "unknown"),
                "status": signal.get("status", "observed"),
                "confidence": signal.get("confidence", 0.0),
                "notes": signal.get("notes"),
                "source": item["source_name"],
                "analysis_file": item["analysis_file"],
            }
        )

    return results


def build_accomplishment_inventory(
    analyses: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Build the accomplishment inventory with source attribution."""
    results = []

    for item in collect_signals(analyses, "accomplishment_signals"):
        signal = item["signal"]

        results.append(
            {
                "category": signal.get("category"),
                "statement": signal.get("statement"),
                "status": signal.get("status", "observed"),
                "confidence": signal.get("confidence", 0.0),
                "notes": signal.get("notes"),
                "source": item["source_name"],
                "analysis_file": item["analysis_file"],
            }
        )

    return results


def build_theme_summary(
    analyses: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Group identical normalized theme wording across sources."""
    theme_sources: dict[str, set[str]] = defaultdict(set)
    theme_wording: dict[str, list[str]] = defaultdict(list)

    for item in analyses:
        source_name = get_source_name(item["analysis"])
        themes = item["analysis"].get("repeated_themes", [])

        if not isinstance(themes, list):
            continue

        for theme in themes:
            if not isinstance(theme, str) or not theme.strip():
                continue

            key = normalize_text(theme)

            if not key:
                continue

            theme_sources[key].add(source_name)

            if theme not in theme_wording[key]:
                theme_wording[key].append(theme)

    results = []

    for key, sources in theme_sources.items():
        results.append(
            {
                "theme": theme_wording[key][0],
                "source_wordings": theme_wording[key],
                "source_count": len(sources),
                "sources": sorted(sources),
                "status": (
                    "repeated_across_sources"
                    if len(sources) > 1
                    else "observed_in_one_source"
                ),
                "interpretation_note": (
                    "Identical normalized wording is grouped. Similar ideas "
                    "expressed differently are not yet semantically consolidated."
                ),
            }
        )

    return sorted(
        results,
        key=lambda item: (
            -item["source_count"],
            item["theme"].lower(),
        ),
    )


# ---------------------------------------------------------------------
# Role comparisons
# ---------------------------------------------------------------------

def compare_role_records(
    role_records: list[dict[str, Any]],
) -> dict[str, Any]:
    """Group roles by employer and flag unresolved differences."""
    employers: dict[str, list[dict[str, Any]]] = defaultdict(list)

    for record in role_records:
        employer = record["role"].get("employer")

        if isinstance(employer, str) and employer.strip():
            employers[normalize_text(employer)].append(record)

    discrepancies = []
    employer_summaries = []

    for employer_key, records in employers.items():
        employer_names = sorted(
            {
                record["role"].get("employer", "")
                for record in records
            }
        )

        representations = []

        for record in records:
            role = record["role"]

            representations.append(
                {
                    "source": record["source_name"],
                    "analysis_file": record["analysis_file"],
                    "employer": role.get("employer"),
                    "title": role.get("title"),
                    "start_date": role.get("start_date"),
                    "end_date": role.get("end_date"),
                    "responsibilities": role.get("responsibilities", []),
                    "scope": role.get("scope", []),
                    "accomplishments": role.get("accomplishments", []),
                }
            )

        employer_summaries.append(
            {
                "employer_key": employer_key,
                "employer_names": employer_names,
                "source_count": len(
                    {record["source_name"] for record in records}
                ),
                "representations": representations,
            }
        )

        for field in ("title", "start_date", "end_date"):
            values_by_source: dict[str, list[Any]] = defaultdict(list)
            normalized_values = set()

            for record in records:
                value = record["role"].get(field)

                if value is None or value == "":
                    continue

                source_name = record["source_name"]

                if value not in values_by_source[source_name]:
                    values_by_source[source_name].append(value)

                if field.endswith("date"):
                    normalized_values.add(normalize_date(value))
                else:
                    normalized_values.add(
                        normalize_text(str(value))
                    )

            if len(normalized_values) <= 1:
                continue

            discrepancies.append(
                {
                    "type": "role_attribute_difference",
                    "employer": employer_names[0],
                    "field": field,
                    "representations": [
                        {
                            "source": source,
                            "values": values,
                        }
                        for source, values in sorted(
                            values_by_source.items()
                        )
                    ],
                    "status": "unresolved",
                    "resolution": None,
                    "interview_question": (
                        f"The source documents represent your role at "
                        f"{employer_names[0]} differently for "
                        f"{field.replace('_', ' ')}. What is the correct "
                        "interpretation?"
                    ),
                }
            )

    return {
        "employers": employer_summaries,
        "discrepancies": discrepancies,
    }


# ---------------------------------------------------------------------
# Topic definitions and classification
# ---------------------------------------------------------------------

TOPIC_DEFINITIONS = {
    "career_history": {
        "label": "Career History",
        "summary": (
            "Resolve material differences in employment dates, role titles "
            "or career chronology."
        ),
        "focus": (
            "Establish an accurate employment record without automatically "
            "preferring one source."
        ),
    },
    "leadership_and_scope": {
        "label": "Leadership and Scope",
        "summary": (
            "Clarify organizational scale, reporting relationships, "
            "decision authority and accountability."
        ),
        "focus": (
            "Establish what the person directly owned, led, influenced "
            "or supported."
        ),
    },
    "business_impact": {
        "label": "Business Impact and Accomplishments",
        "summary": (
            "Clarify the business problem, baseline, timeframe, measurement "
            "method, outcome and personal contribution."
        ),
        "focus": (
            "Understand the result and the person's contribution to it."
        ),
    },
    "systems_and_technical_depth": {
        "label": "Systems and Technical Depth",
        "summary": (
            "Distinguish hands-on implementation from requirements, "
            "governance, vendor coordination and operational oversight."
        ),
        "focus": (
            "Establish the systems involved and the person's actual level "
            "of technical involvement."
        ),
    },
    "operations_and_process": {
        "label": "Operations and Process",
        "summary": (
            "Clarify the operating process or model changed, the person's "
            "role and how the change worked."
        ),
        "focus": (
            "Understand the before-and-after process and its operational value."
        ),
    },
    "career_direction": {
        "label": "Career Direction and Preferences",
        "summary": (
            "Clarify target responsibilities, work environment, interests "
            "and career boundaries."
        ),
        "focus": (
            "Understand what the person wants next and what constraints matter."
        ),
    },
    "education_and_credentials": {
        "label": "Education and Credentials",
        "summary": (
            "Clarify education, formal credentials and training when "
            "the information is relevant to the intended use."
        ),
        "focus": (
            "Distinguish formal credentials from practical experience."
        ),
    },
    "general_review": {
        "label": "General Review",
        "summary": (
            "Review an unresolved observation that does not yet fit "
            "a more specific topic."
        ),
        "focus": (
            "Determine whether the item matters before investing time in it."
        ),
    },
}


# Specific patterns are preferred to generic ones.
# A question's wording is evidence for classification, not proof of importance.

TOPIC_PATTERNS = {
    "career_history": [
        (
            r"\b(employment dates?|start date|end date|career history|"
            r"employment history|job title|title difference|title listed|"
            r"role title|employment overlap|date discrepancy|"
            r"present vs|position listed)\b",
            8,
        ),
        (
            r"\b(when did you leave|when did you start|"
            r"what was your official title)\b",
            5,
        ),
    ],
    "leadership_and_scope": [
        (
            r"\b(direct reports?|matrixed|reporting relationship|"
            r"team size|headcount|decision authority|decision rights|"
            r"formal authority|organizational scope|"
            r"personally accountable|accountability|"
            r"what did you own|what did ownership mean|"
            r"responsibility for the backlog|ownership of the backlog)\b",
            6,
        ),
        (
            r"\b(leadership|managed a team|led a team|organization of|"
            r"executive responsibility|people management)\b",
            3,
        ),
    ],
    "business_impact": [
        (
            r"\b(baseline|measurement method|measurement approach|"
            r"measured|timeframe|time period|attribut|causal|"
            r"revenue|cost savings|cost reduction|forecast accuracy|"
            r"csat|customer satisfaction|renewal rate|cycle time|"
            r"backlog|million|billion|financial impact|business impact|"
            r"business result|outcome|quantif|metric|accomplishment|"
            r"improvement|before and after|before/after)\b",
            5,
        ),
        (
            r"(\$[\d,.]+\s*(million|billion|m\b|b\b)?|\b\d+(?:\.\d+)?\s*%)",
            2,
        ),
    ],
    "systems_and_technical_depth": [
        (
            r"\b(technical involvement|hands-on|configuration|configured|"
            r"integration|integrations|platform|software|oracle|snowflake|"
            r"power bi|dashboard|data model|python|automation|"
            r"technical depth|technical level|system implementation|"
            r"architecture|sql|api|edi|technical implementation)\b",
            5,
        ),
        (
            r"\b(technology|system|analytics tool|built the dashboard|"
            r"implemented the platform)\b",
            2,
        ),
    ],
    "operations_and_process": [
        (
            r"\b(process design|process change|operating model|"
            r"quote-to-cash|q2c|order management|workflow|root cause|"
            r"exception management|standardization|lean|six sigma|"
            r"governance|transformation|operational efficiency|"
            r"process improvement|business process|process redesign|"
            r"how the process worked|operational ownership)\b",
            5,
        ),
        (
            r"\b(operations|operational|process|efficiency|workflow)\b",
            2,
        ),
    ],
    "career_direction": [
        (
            r"\b(career direction|career goal|future role|preferred role|"
            r"next role|career objective|motivation|industry preference|"
            r"what do you want next|work environment preference|"
            r"target role|career interest)\b",
            7,
        ),
    ],
    "education_and_credentials": [
        (
            r"\b(bachelor'?s degree|b\.?a\.?\b|b\.?s\.?\b|"
            r"master'?s degree|ph\.?d\.?\b|degree completion|"
            r"graduation date|university|college degree|"
            r"six sigma certification|lean certification|"
            r"certifications?\b|certified|credentials?\b|"
            r"formal training|license|licence|coursework)\b",
            8,
        ),
        (
            r"\b(education|educational background|academic qualification)\b",
            5,
        ),
    ],
}


def classify_open_item(
    text: str,
    item_type: str,
) -> tuple[str, dict[str, int]]:
    """Choose one primary topic while retaining scores for related dimensions."""
    normalized = normalize_text(text)

    scores = {
        topic: 0
        for topic in TOPIC_DEFINITIONS
        if topic != "general_review"
    }

    for topic, patterns in TOPIC_PATTERNS.items():
        for pattern, weight in patterns:
            if re.search(pattern, normalized, flags=re.IGNORECASE):
                scores[topic] += weight

    if item_type == "role_attribute_difference":
        scores["career_history"] += 12

    # When the unresolved issue is what "ownership" or "responsibility" meant,
    # classify the subject as leadership/scope even if the text also contains
    # large financial values or operational terms.
    accountability_uncertainty = re.search(
        r"\b(what .{0,35}(ownership|owned|responsibility|accountable)|"
        r"ownership .{0,35}(meant|entailed|involved)|"
        r"(operational management|p&l|reconciliation|escalation|"
        r"decision authority|actual accountability))\b",
        normalized,
    )
    if accountability_uncertainty and item_type != "role_attribute_difference":
        scores["leadership_and_scope"] += 10

    if re.search(
        r"\b(pricing policy|pricing strateg|decision rights|authored|"
        r"executed price changes|provided analysis only)\b",
        normalized,
    ):
        scores["leadership_and_scope"] += 6
        scores["business_impact"] += 3

    highest = max(scores.values(), default=0)

    if highest == 0:
        return "general_review", scores

    tie_break_order = [
        "career_history",
        "education_and_credentials",
        "leadership_and_scope",
        "business_impact",
        "systems_and_technical_depth",
        "operations_and_process",
        "career_direction",
    ]

    winner = next(
        topic
        for topic in tie_break_order
        if scores[topic] == highest
    )

    return winner, scores


def identify_related_dimensions(
    primary_topic: str,
    scores: dict[str, int],
    text: str,
) -> list[str]:
    """Return secondary dimensions that have meaningful evidence in the wording."""
    normalized = normalize_text(text)
    related = []

    # Keep secondary dimensions only when their scores indicate a real signal.
    for topic, score in scores.items():
        if topic == primary_topic or score < 5:
            continue
        related.append(topic)

    # Some observations genuinely span dimensions even when a broad keyword
    # score is weak. These are transparent rule-based additions.
    if re.search(r"\b(backlog|million|billion|revenue|financial|dollar)\b|\$\s*[\d,.]+\s*(?:m\b|b\b|million|billion)?|\b\d+(?:\.\d+)?\s*%", normalized):
        if primary_topic != "business_impact":
            related.append("business_impact")

    if re.search(r"\b(oracle|snowflake|power bi|dashboard|integration|automation|python|technical)\b", normalized):
        if primary_topic != "systems_and_technical_depth":
            related.append("systems_and_technical_depth")

    if re.search(r"\b(order management|quote-to-cash|q2c|workflow|process|operations)\b", normalized):
        if primary_topic != "operations_and_process":
            related.append("operations_and_process")

    # Stable order and no duplicates.
    return list(dict.fromkeys(related))


def identify_uncertainty_type(text: str, item_type: str) -> str:
    """Describe what is unknown, independently of the observation's topic."""
    normalized = normalize_text(text)

    if item_type == "role_attribute_difference":
        return "role_representation_discrepancy"
    if re.search(r"\b(ownership|owned|accountab|decision authority|responsibility|what .{0,30}meant|entailed|p&l|escalation|authored pricing policy|executed price changes|provided analysis only)\b", normalized):
        return "ownership_or_accountability"
    if re.search(r"\b(baseline|measurement method|measurement approach|timeframe|time period|attribut|causal|measured|percent|%|metric)\b", normalized):
        return "metric_definition_or_attribution"
    if re.search(r"\b(hands-on|technical involvement|technical depth|configuration|configured|integration|architecture|implemented|built)\b", normalized):
        return "personal_contribution_or_technical_depth"
    if re.search(r"\b(pricing policy|pricing strateg|decision rights|authored|executed price changes|provided analysis only)\b", normalized):
        return "decision_authority_or_contribution"
    if re.search(r"\b(direct reports?|team size|headcount|organization of|reporting relationship)\b", normalized):
        return "organizational_scope"
    if re.search(r"\b(degree|certification|certified|credential|license|licence|coursework|graduation)\b", normalized):
        return "credential_or_qualification"
    if re.search(r"\b(title|start date|end date|employment dates|career history|employment history)\b", normalized):
        return "career_history_detail"
    if re.search(r"\b(preferred|preference|career goal|next role|target role|work environment)\b", normalized):
        return "career_preference_or_boundary"
    if item_type == "underdeveloped_claim":
        return "claim_context_or_support"
    if item_type == "significant_claim":
        return "claim_context_or_support"
    return "unclear_or_unclassified"


def build_investigation_guidance(
    text: str,
    item_type: str,
    primary_topic: str,
    related_dimensions: list[str],
    materiality: str,
    jnf_relevance: str,
) -> dict[str, Any]:
    """Separate why an item matters from whether it should be investigated now."""
    uncertainty_type = identify_uncertainty_type(text, item_type)

    if item_type == "role_attribute_difference":
        evidence_review = (
            "Compare the source representations first; ask the user only if "
            "the discrepancy remains unresolved."
        )
    else:
        evidence_review = (
            "Check the source resumes and other existing career evidence before "
            "asking the user to repeat or reconstruct information."
        )

    if materiality == "material":
        why_it_matters = (
            "Resolving this could materially improve the accuracy or usefulness "
            "of the career record."
        )
    elif materiality == "useful":
        why_it_matters = (
            "Additional context may improve the record, but the current evidence "
            "does not establish that resolving it is necessary."
        )
    else:
        why_it_matters = (
            "No current material use has been established; retain it without "
            "requiring an answer."
        )

    if jnf_relevance in {"high", "potentially_high"}:
        jnf_trigger = (
            "Prioritize only when a target role makes this dimension relevant "
            "and the answer could change the match assessment."
        )
    elif jnf_relevance == "job_dependent":
        jnf_trigger = (
            "Investigate only when a specific target job makes this qualification "
            "or dimension consequential."
        )
    elif jnf_relevance in {"contextual", "indirect"}:
        jnf_trigger = (
            "Keep available for a relevant job match; do not require it for every run."
        )
    else:
        jnf_trigger = (
            "No specific JNF trigger is established yet; defer until a concrete use appears."
        )

    if materiality == "optional":
        next_step = "retain_without_question"
    elif item_type == "role_attribute_difference":
        next_step = "review_existing_evidence"
    elif materiality == "material" and jnf_relevance in {"high", "potentially_high"}:
        next_step = "consider_targeted_question_if_unresolved"
    elif materiality == "material":
        next_step = "resolve_only_when_decision_relevant"
    else:
        next_step = "defer_until_relevant"

    return {
        "uncertainty_type": uncertainty_type,
        "why_it_matters": why_it_matters,
        "evidence_review": evidence_review,
        "jnf_trigger": jnf_trigger,
        "next_step": next_step,
        "question_gate": (
            "Ask only if existing evidence does not answer it, the uncertainty "
            "matters to the current purpose and one concise question is likely "
            "to change or materially improve the result."
        ),
    }


# ---------------------------------------------------------------------
# Materiality, JNF relevance and recommended action
# ---------------------------------------------------------------------

def assess_materiality(
    text: str,
    item_type: str,
    topic: str,
) -> tuple[str, str]:
    """Estimate whether an observation is material, useful or optional.

    This is a deterministic heuristic, not a contextual judgment.
    """
    normalized = normalize_text(text)

    if item_type == "role_attribute_difference":
        return (
            "material",
            "Conflicting career-history representations affect record accuracy.",
        )

    if topic == "career_history":
        return (
            "material",
            "Employment chronology or role representation may affect the "
            "accuracy of the career record.",
        )

    if topic == "leadership_and_scope":
        if re.search(
            r"\b(backlog|direct reports?|decision authority|"
            r"accountability|ownership|million|billion|team size)\b",
            normalized,
        ):
            return (
                "material",
                "The answer may materially change the representation of "
                "leadership scope, accountability or operating responsibility.",
            )

        return (
            "useful",
            "More context could improve the description of leadership scope.",
        )

    if topic == "business_impact":
        if re.search(
            r"\b(baseline|measurement method|measurement approach|"
            r"attribut|million|billion|renewal rate|forecast accuracy|"
            r"csat|customer satisfaction|financial impact)\b",
            normalized,
        ):
            return (
                "material",
                "The answer may change how a significant business result "
                "is interpreted or supported.",
            )

        return (
            "useful",
            "Additional context could improve the explanation of an outcome.",
        )

    if topic == "systems_and_technical_depth":
        if re.search(
            r"\b(hands-on|technical depth|technical implementation|"
            r"architecture|configuration|integration)\b",
            normalized,
        ):
            return (
                "material",
                "The distinction between direct technical work and oversight "
                "could materially affect matching for some roles.",
            )

        return (
            "useful",
            "Additional technical context may be helpful for selected roles.",
        )

    if topic == "operations_and_process":
        if re.search(
            r"\b(ownership|process redesign|transformation|"
            r"operating model|root cause|decision authority)\b",
            normalized,
        ):
            return (
                "material",
                "The answer may clarify the person's contribution to an "
                "operational change or transformation.",
            )

        return (
            "useful",
            "More context may improve the description of process experience.",
        )

    if topic == "education_and_credentials":
        if re.search(
            r"\b(required certification|required credential|"
            r"degree requirement|degree completion|graduation date)\b",
            normalized,
        ):
            return (
                "useful",
                "The detail may matter for some opportunities, but its "
                "importance depends on job requirements.",
            )

        return (
            "optional",
            "The detail has no demonstrated material value until a relevant "
            "job requirement or other use case makes it important.",
        )

    if topic == "career_direction":
        return (
            "material",
            "Preferences and boundaries can materially affect whether a "
            "job is suitable for the person.",
        )

    return (
        "useful",
        "The value of this information is not yet clear and should be "
        "reassessed before asking the person.",
    )


def assess_jnf_relevance(
    topic: str,
    materiality: str,
    text: str,
) -> tuple[str, str]:
    """Estimate relevance to Job Needle Finder."""
    normalized = normalize_text(text)

    if topic == "career_history":
        return (
            "indirect",
            "Career-history accuracy supports reliable candidate matching, "
            "but may not independently determine fit.",
        )

    if topic == "career_direction":
        return (
            "high",
            "Preferences and constraints directly affect job suitability.",
        )

    if topic in {
        "leadership_and_scope",
        "business_impact",
        "systems_and_technical_depth",
        "operations_and_process",
    }:
        if materiality == "material":
            return (
                "potentially_high",
                "This information could affect matching for roles requiring "
                "the relevant scope, results or capabilities.",
            )

        return (
            "contextual",
            "This information may improve matching for some jobs but is "
            "unlikely to be universally necessary.",
        )

    if topic == "education_and_credentials":
        if re.search(
            r"\b(required|requirement|certification|credential|degree)\b",
            normalized,
        ):
            return (
                "job_dependent",
                "This becomes important when a specific job requires the "
                "credential or degree.",
            )

        return (
            "low_until_relevant",
            "Do not require this information for general matching unless "
            "a target job makes it relevant.",
        )

    return (
        "unknown",
        "JNF relevance is not established by the current heuristic.",
    )


def recommend_action(
    materiality: str,
    jnf_relevance: str,
    item_type: str,
) -> tuple[str, str]:
    """Recommend a next action without automatically demanding an answer."""
    if item_type == "role_attribute_difference":
        return (
            "review_existing_evidence",
            "Check source documents and ask the user only if the difference "
            "cannot be resolved from existing evidence.",
        )

    if materiality == "material" and jnf_relevance in {
        "high",
        "potentially_high",
    }:
        return (
            "candidate_for_targeted_interview",
            "Consider a concise question when the information would affect "
            "the career profile or an active job match.",
        )

    if materiality == "material":
        return (
            "resolve_when_useful",
            "Resolve through existing evidence or a short interview if "
            "the answer will materially improve the career record.",
        )

    if materiality == "useful":
        return (
            "defer_until_relevant",
            "Keep the observation available and ask only when the answer "
            "would improve a specific decision or application.",
        )

    return (
        "no_action_for_now",
        "Retain the source observation without requiring the user to answer.",
    )


# ---------------------------------------------------------------------
# Open observations
# ---------------------------------------------------------------------

def build_open_question_inventory(
    analyses: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Collect observations without treating each as a required question."""
    results = []

    fields = [
        ("significant_claims", "significant_claim"),
        ("unclear_or_underdeveloped_claims", "underdeveloped_claim"),
        ("open_questions", "resume_analysis_question"),
    ]

    for item in analyses:
        analysis = item["analysis"]
        source_name = get_source_name(analysis)

        for field_name, item_type in fields:
            values = analysis.get(field_name, [])

            if not isinstance(values, list):
                continue

            for value in values:
                if not isinstance(value, str) or not value.strip():
                    continue

                text = value.strip()

                topic, scores = classify_open_item(text, item_type)

                materiality, materiality_reason = assess_materiality(
                    text,
                    item_type,
                    topic,
                )

                jnf_relevance, jnf_reason = assess_jnf_relevance(
                    topic,
                    materiality,
                    text,
                )

                action, action_reason = recommend_action(
                    materiality,
                    jnf_relevance,
                    item_type,
                )

                results.append(
                    {
                        "type": item_type,
                        "text": text,
                        "source": source_name,
                        "analysis_file": item["_analysis_file"],
                        "status": "open",
                        "resolution": None,
                        "topic": topic,
                        "topic_label": TOPIC_DEFINITIONS[topic]["label"],
                        "topic_scores": {
                            key: score
                            for key, score in scores.items()
                            if score > 0
                        },
                        "related_dimensions": identify_related_dimensions(
                            topic, scores, text
                        ),
                        "uncertainty_type": identify_uncertainty_type(
                            text, item_type
                        ),
                        "investigation_guidance": build_investigation_guidance(
                            text,
                            item_type,
                            topic,
                            identify_related_dimensions(topic, scores, text),
                            materiality,
                            jnf_relevance,
                        ),
                        "materiality": materiality,
                        "materiality_reason": materiality_reason,
                        "jnf_relevance": jnf_relevance,
                        "jnf_relevance_reason": jnf_reason,
                        "recommended_action": action,
                        "recommended_action_reason": action_reason,
                        "assessment_method": (
                            "deterministic_heuristic_requires_review"
                        ),
                    }
                )

    return results


def build_topic_summaries(
    observations: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Group observations into investigative topics, not final questions."""
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)

    for observation in observations:
        grouped[
            observation.get("topic", "general_review")
        ].append(observation)

    summaries = []

    for topic, definition in TOPIC_DEFINITIONS.items():
        items = grouped.get(topic, [])

        if not items:
            continue

        materiality_counts = Counter(
            item.get("materiality", "useful")
            for item in items
        )

        action_counts = Counter(
            item.get("recommended_action", "defer_until_relevant")
            for item in items
        )

        summaries.append(
            {
                "topic": topic,
                "topic_label": definition["label"],
                "topic_summary": definition["summary"],
                "interview_focus": definition["focus"],
                "observation_count": len(items),
                "materiality_counts": {
                    "material": materiality_counts.get("material", 0),
                    "useful": materiality_counts.get("useful", 0),
                    "optional": materiality_counts.get("optional", 0),
                },
                "recommended_action_counts": dict(action_counts),
                "observations": items,
                "consolidation_note": (
                    "Observations are grouped by topic, not semantically "
                    "deduplicated. Multiple observations may describe one "
                    "underlying issue. Do not ask separate questions until "
                    "their distinct decision value has been assessed."
                ),
            }
        )

    return summaries


def build_interview_shortlist(
    observations: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Create a provisional shortlist of material interview topics.

    This is a shortlist of investigative objectives, not a list of
    mandatory questions. It groups observations by topic and explains
    why the topic may be worth investigating.
    """
    eligible = [
        item
        for item in observations
        if item.get("materiality") == "material"
        and item.get("recommended_action")
        in {
            "candidate_for_targeted_interview",
            "resolve_when_useful",
        }
    ]

    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)

    for item in eligible:
        grouped[item["topic"]].append(item)

    shortlist = []

    for topic, items in grouped.items():
        definition = TOPIC_DEFINITIONS[topic]

        sources = sorted(
            {
                item["source"]
                for item in items
                if item.get("source")
            }
        )

        shortlist.append(
            {
                "topic": topic,
                "topic_label": definition["label"],
                "investigative_objective": definition["focus"],
                "reason_to_investigate": definition["summary"],
                "observation_count": len(items),
                "sources": sources,
                "observations": items,
                "question_policy": (
                    "Ask only if the answer is not already available, "
                    "the uncertainty is material to the current purpose "
                    "and one concise question is likely to resolve it."
                ),
            }
        )

    return sorted(
        shortlist,
        key=lambda item: (
            -item["observation_count"],
            item["topic_label"],
        ),
    )



# ---------------------------------------------------------------------
# Evidence-linked capability network (initial pilot)
# ---------------------------------------------------------------------

def build_capability_network(
    capabilities: list[dict[str, Any]],
    accomplishments: list[dict[str, Any]],
    interview_observations: list[dict[str, Any]],
) -> dict[str, Any]:
    """Build a curated, deterministic evidence network for the forecasting pilot."""
    target_capability = next(
        (x for x in capabilities
         if normalize_text(x.get("category", "")) == "forecasting commercial planning"),
        None,
    )
    target_outcome = next(
        (x for x in accomplishments
         if normalize_text(x.get("category", "")) == "forecast accuracy"),
        None,
    )
    observations = {x.get("observation_id"): x for x in interview_observations}
    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []

    def node(node_id: str, node_type: str, label: str, **details: Any) -> None:
        nodes.append({"node_id": node_id, "node_type": node_type, "label": label, **details})

    def edge(source_id: str, target_id: str, relationship: str, basis: str,
             explanation: str, limitations: list[str] | None = None) -> None:
        edges.append({
            "source_id": source_id, "target_id": target_id,
            "relationship": relationship, "basis": basis,
            "explanation": explanation, "limitations": limitations or [],
        })

    cap = "capability_operational_forecasting_commercial_risk"
    node(
        cap, "capability", "Operational Forecasting and Commercial Risk Management",
        status="provisional_synthesis",
        description=(
            "Establishes more credible operational forecasts by investigating material "
            "delivery risks, validating supplier commitments, identifying cross-functional "
            "constraints and directing attention toward work with meaningful business impact."
        ),
        related_existing_capability=target_capability.get("category") if target_capability else None,
        synthesis_status="inferred_from_multiple_source_observations",
    )

    if target_capability:
        node(
            "resume_capability_forecasting_commercial_planning", "source_capability",
            target_capability.get("category", "Forecasting & commercial planning"),
            statement=target_capability.get("statement"), status=target_capability.get("status"),
            source=target_capability.get("source"), source_file=target_capability.get("analysis_file"),
            notes=target_capability.get("notes"),
        )
        edge(
            "resume_capability_forecasting_commercial_planning", cap,
            "contributes_to_synthesis", "resume_analysis",
            "The existing resume capability supplies the starting point for this broader provisional synthesis.",
            ["The resume analysis is not independent verification of the claim."],
        )

    if target_outcome:
        node(
            "resume_outcome_forecast_accuracy", "outcome_claim",
            target_outcome.get("category", "Forecast accuracy"),
            statement=target_outcome.get("statement"), status=target_outcome.get("status"),
            source=target_outcome.get("source"), source_file=target_outcome.get("analysis_file"),
            notes=target_outcome.get("notes"),
        )
        edge(
            "resume_outcome_forecast_accuracy", cap, "claimed_outcome_associated_with",
            "resume_claim",
            "The resume attributes forecast accuracy improving from approximately 70% to 90% across a $500M+ backlog.",
            [
                "The measurement method and period are not provided.",
                "This association does not establish which interventions caused the improvement.",
            ],
        )

    links = [
        ("ib_interview_q1_ownership", "interview_operational_revenue_accountability",
         "experience_context", "Operational accountability for order execution and revenue-recognition dependencies",
         "provides_context_for",
         "Clarifies the operating responsibility behind the forecast: delivery dependencies, escalations and cross-functional coordination.",
         ["Does not establish ownership of accounting policy or the accounting determination itself."]),
        ("ib_interview_q2_intervention_authority", "behavior_investigate_material_order_risks",
         "behavior", "Investigates material order risks before executive forecasting",
         "behavioral_evidence_for",
         "Describes investigating supplier constraints and validating operational realities before presenting a forecast.",
         ["The examples are user-reported and not independently verified by this record."]),
        ("ib_interview_q3_team_and_prioritization_model", "behavior_materiality_based_prioritization",
         "behavior", "Prioritizes attention using order value and business impact",
         "behavioral_evidence_for",
         "Describes focusing personal intervention on higher-value orders while delegating judgment and encouraging early escalation.",
         ["The user attributed the under-$500K forecast categorization to the CFO; this is not treated as a user-created policy."]),
        ("ib_interview_q4_operating_model_outcomes", "behavior_adaptive_operating_cadence",
         "behavior", "Adapts review cadence to support needs and business impact",
         "behavioral_evidence_for",
         "Describes replacing uniform weekly reviews with targeted attention for people and work that could affect monthly or fiscal-year outcomes.",
         ["The interview does not independently verify the resume's numerical forecast-accuracy claim."]),
    ]

    for obs_id, node_id, node_type, label, relationship, explanation, limits in links:
        obs = observations.get(obs_id)
        if not obs:
            continue
        insight_ids = [
            x.get("insight_id") for x in obs.get("structured_insights", [])
            if x.get("insight_id")
        ]
        node(
            node_id, node_type, label, observation_id=obs_id,
            source=obs.get("source"), source_file=obs.get("record_file"),
            source_status=obs.get("source_status"), insight_ids=insight_ids,
            evidence_status=obs.get("source_status", "user_reported_account"),
        )
        edge(node_id, cap, relationship, "user_interview_account", explanation, limits)

    inference = "inference_operational_actions_support_forecast_quality"
    node(
        inference, "inference",
        "Operational investigation and risk-based prioritization may support forecast quality",
        status="inferred", confidence=None,
        explanation=(
            "The interview describes investigation, prioritization and a more targeted cadence; "
            "the resume separately reports improved forecast accuracy."
        ),
    )
    edge(
        inference, cap, "provisional_explanatory_relationship", "cross_source_synthesis",
        "These behaviors are plausible contributors to forecast quality, but their individual causal contribution has not been established.",
        [
            "Do not present this inference as a verified causal finding.",
            "The 70% to 90% figures come from the resume analysis, not an independently measured interview result.",
        ],
    )

    return {
        "network_version": "0.1",
        "status": "pilot",
        "method": "curated_deterministic_relationships",
        "purpose": (
            "Demonstrate explicit links between a synthesized capability, source claims, "
            "user-reported behaviors, outcomes and unresolved limitations."
        ),
        "nodes": nodes,
        "edges": edges,
        "limitations": [
            "This is a single-capability pilot, not a complete career graph.",
            "Relationships are curated rules, not automatically discovered semantic links.",
            "User-confirmed interview accounts are not independently verified evidence.",
            "Resume claims and interview accounts remain different source types.",
            "A relationship between an action and an outcome does not by itself establish causation.",
        ],
    }


# ---------------------------------------------------------------------
# Synthesis entry point
# ---------------------------------------------------------------------

def synthesize(
    input_dir: str | Path = DEFAULT_INPUT_DIR,
    interview_dir: str | Path | None = DEFAULT_INTERVIEW_DIR,
) -> dict[str, Any]:
    """Build a provisional synthesis from resume analyses and optional interviews."""
    analyses = load_analysis_files(input_dir)
    interview_records = load_interview_files(interview_dir)
    interview_observations, interview_capability_hypotheses = (
        build_interview_inventory(interview_records)
    )

    role_comparison = compare_role_records(
        collect_role_records(analyses)
    )

    observations = build_open_question_inventory(analyses)

    # Preserve role discrepancies as explicit unresolved observations.
    for discrepancy in role_comparison["discrepancies"]:
        text = discrepancy["interview_question"]

        topic, scores = classify_open_item(
            text,
            "role_attribute_difference",
        )

        materiality, materiality_reason = assess_materiality(
            text,
            "role_attribute_difference",
            topic,
        )

        jnf_relevance, jnf_reason = assess_jnf_relevance(
            topic,
            materiality,
            text,
        )

        action, action_reason = recommend_action(
            materiality,
            jnf_relevance,
            "role_attribute_difference",
        )

        observations.append(
            {
                "type": "role_attribute_difference",
                "text": text,
                "source": discrepancy["employer"],
                "analysis_file": None,
                "status": "open",
                "resolution": None,
                "topic": "career_history",
                "topic_label": TOPIC_DEFINITIONS["career_history"]["label"],
                "topic_scores": scores,
                "related_dimensions": identify_related_dimensions(
                    "career_history", scores, text
                ),
                "uncertainty_type": identify_uncertainty_type(
                    text, "role_attribute_difference"
                ),
                "investigation_guidance": build_investigation_guidance(
                    text,
                    "role_attribute_difference",
                    "career_history",
                    identify_related_dimensions("career_history", scores, text),
                    materiality,
                    jnf_relevance,
                ),
                "materiality": materiality,
                "materiality_reason": materiality_reason,
                "jnf_relevance": jnf_relevance,
                "jnf_relevance_reason": jnf_reason,
                "recommended_action": action,
                "recommended_action_reason": action_reason,
                "assessment_method": "role_discrepancy_rule",
            }
        )

    topic_summaries = build_topic_summaries(observations)
    interview_shortlist = build_interview_shortlist(observations)

    materiality_counts = Counter(
        item["materiality"] for item in observations
    )

    action_counts = Counter(
        item["recommended_action"] for item in observations
    )

    return {
        "profile_type": "provisional",
        "schema_version": "1.5",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "synthesis_method": "deterministic",
        "source_count": len(analyses),
        "interview_record_count": len(interview_records),
        "interview_observation_count": len(interview_observations),
        "interview_insight_count": sum(
            len(observation.get("structured_insights", []))
            for observation in interview_observations
        ),
        "interview_sources": [
            {
                "record_file": item["record_file"],
                "record_id": item["record"].get("record_id"),
                "source_name": item["record"].get("source", {}).get(
                    "source_name", item["record_file"]
                ),
                "record_path": item["record_path"],
            }
            for item in interview_records
        ],
        "interview_observations": interview_observations,
        "interview_capability_hypotheses": interview_capability_hypotheses,
        "capability_network": build_capability_network(
            build_capability_inventory(analyses),
            build_accomplishment_inventory(analyses),
            interview_observations,
        ),
        "sources": [
            {
                "analysis_file": item["_analysis_file"],
                "source_name": get_source_name(item["analysis"]),
                "analysis_path": item["_analysis_path"],
            }
            for item in analyses
        ],
        "professional_identity_signals": build_signal_inventory(
            analyses,
            "professional_identity_signals",
        ),
        "roles": role_comparison["employers"],
        "role_discrepancies": role_comparison["discrepancies"],
        "capabilities": build_capability_inventory(analyses),
        "accomplishments": build_accomplishment_inventory(analyses),
        "development_signals": build_signal_inventory(
            analyses,
            "development_signals",
        ),
        "career_direction_signals": build_signal_inventory(
            analyses,
            "career_direction_signals",
        ),
        "preference_signals": build_signal_inventory(
            analyses,
            "preference_signals",
        ),
        "repeated_themes": build_theme_summary(analyses),
        "open_questions": observations,
        "open_question_topics": topic_summaries,
        "interview_shortlist": interview_shortlist,
        "observation_materiality_counts": {
            "material": materiality_counts.get("material", 0),
            "useful": materiality_counts.get("useful", 0),
            "optional": materiality_counts.get("optional", 0),
        },
        "recommended_action_counts": dict(action_counts),
        "design_principles": [
            (
                "An unresolved observation is not automatically a question "
                "the user must answer."
            ),
            (
                "Prefer reviewing existing evidence before asking the user "
                "to repeat information already available."
            ),
            (
                "Ask only when the answer has plausible decision value "
                "for the career record or a current job match."
            ),
            (
                "Group related observations before designing an interview "
                "question; do not assume keyword overlap proves equivalence."
            ),
            (
                "The user may decline or be unable to answer. Preserve "
                "uncertainty instead of inventing a resolution."
            ),
        ],
        "limitations": [
            (
                "This synthesis summarizes extracted resume analyses. "
                "It does not independently verify the original claims."
            ),
            "Repeated claims are not independent proof of accuracy.",
            "Differences are flagged rather than arbitrarily resolved.",
            (
                "Date normalization improves comparison but does not establish "
                "which representation is correct."
            ),
            (
                "Primary topic, related dimensions and uncertainty type are "
                "assigned with deterministic heuristics. They preserve multiple "
                "possible dimensions but do not constitute semantic understanding."
            ),
            (
                "Investigation guidance is conditional. It does not mean an "
                "observation must be asked about; use existing evidence and the "
                "current decision context first."
            ),
            (
                "The interview shortlist contains investigative objectives, "
                "not mandatory questions or a fully consolidated interview."
            ),
            (
                "Job relevance can change with the specific role being assessed."
            ),
            (
                "Similar themes with different wording are not yet "
                "semantically consolidated."
            ),
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Synthesize Career Intelligence from saved resume analyses."
        )
    )

    parser.add_argument(
        "--input-dir",
        default=str(DEFAULT_INPUT_DIR),
        help="Directory containing resume analysis JSON files.",
    )

    parser.add_argument(
        "--output",
        default=str(DEFAULT_OUTPUT),
        help="Path where the synthesis JSON will be written.",
    )
    parser.add_argument(
        "--interview-dir",
        default=str(DEFAULT_INTERVIEW_DIR),
        help="Directory containing structured interview observation JSON files.",
    )

    args = parser.parse_args()

    result = synthesize(args.input_dir, args.interview_dir)

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    output_path.write_text(
        json.dumps(result, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    print("Career Intelligence synthesis completed.")
    print(f"Schema version: {result['schema_version']}")
    print(f"Source analyses: {result['source_count']}")
    print(f"Interview records: {result['interview_record_count']}")
    print(f"Interview observations: {result['interview_observation_count']}")
    print(f"Interview insights: {result['interview_insight_count']}")
    print(f"Interview capability hypotheses: {len(result['interview_capability_hypotheses'])}")
    print(f"Capability network nodes: {len(result['capability_network']['nodes'])}")
    print(f"Capability network edges: {len(result['capability_network']['edges'])}")
    print(f"Roles/employer groups: {len(result['roles'])}")
    print(f"Capabilities: {len(result['capabilities'])}")
    print(f"Accomplishments: {len(result['accomplishments'])}")
    print(f"Repeated themes: {len(result['repeated_themes'])}")
    print(f"Role discrepancies: {len(result['role_discrepancies'])}")
    print(f"Open observations: {len(result['open_questions'])}")
    print(f"Question topics: {len(result['open_question_topics'])}")
    print(
        "Materiality counts: "
        f"{result['observation_materiality_counts']}"
    )
    print(
        "Recommended actions: "
        f"{result['recommended_action_counts']}"
    )
    print(
        "Interview shortlist topics: "
        f"{len(result['interview_shortlist'])}"
    )
    print(f"Output: {output_path}")


if __name__ == "__main__":
    main()