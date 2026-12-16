# Canonical Career Intelligence Profile

## Why there are two artifacts

Career Intelligence has two distinct layers:

1. **Synthesis** (career_intelligence_synthesis.json) is a deterministic, reproducible view of the available resume analyses and interview observations.
2. **Canonical profile** (career_intelligence_profile.json) is the durable, reviewable career record. It adds stable record IDs and a human review layer without rewriting source claims.

The synthesis is an input to the canonical profile; it is not itself the canonical record.

## Build or refresh

Run synthesis first:

```bash
python -m career_intelligence.src.synthesize
```

Then build the canonical profile:

```bash
python -m career_intelligence.src.profile
```

Optional paths:

```bash
python -m career_intelligence.src.profile \
  --synthesis path/to/synthesis.json \
  --output path/to/profile.json
```

The default output is under career_intelligence/data/, which is excluded from Git because it contains private career information.

## Record model

Each record has:

- record_id: deterministic ID derived from record type, claim identity, and source identity.
- record_type: identity, role, capability, accomplishment, preference, observation, interview account, or hypothesis.
- claim: the source-derived statement or structured role representation.
- sources: source name and source filename; local absolute paths are deliberately omitted.
- evidence_status: the nature of the source claim (for example, observed, user-reported, or inferred).
- review: human review state, confirmed wording, notes, and review date.
- record_status: active or absent from the latest synthesis.

## Review states

New records start as unreviewed. Suggested values are:

- unreviewed: not yet examined.
- confirmed: the person confirms the claim as accurately represented.
- corrected: the person supplied a corrected representation; retain the original claim and record the correction in review metadata.
- disputed: the person does not agree with the source claim.
- deferred: retained for later review.

A confirmed user statement is still not the same as independent documentary verification. Keep source type and review state separate.

## Refresh and preservation behavior

Refreshing the profile matches records by deterministic ID and carries forward their existing review metadata. Records no longer present in the latest synthesis are retained and marked not_in_latest_synthesis; they are not silently deleted.

The ID is intentionally exact and deterministic, not a semantic deduplication system. If claim wording or source identity changes, the refreshed profile may contain a new record while retaining the older one. Review the resulting records before treating them as duplicates or superseded.

## Evidence rules

- A resume claim remains a resume claim; extracting it does not verify it.
- User interview accounts remain user-reported accounts.
- AI-generated hypotheses remain in a separate record type and must not be promoted to confirmed capabilities automatically.
- Conflicting resume representations remain unresolved.
- Repetition across resumes is not independent proof.
- The capability network is preserved as a provisional relationship model, not proof of causation.

## Current boundary

This step establishes a canonical data artifact and preservation rules. It does not yet provide a profile editor, interview workflow UI, semantic deduplication, or Job Needle Finder integration. Those should build on the canonical record rather than bypass it.
