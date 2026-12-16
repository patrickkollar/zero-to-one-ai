# CIP Interview Workflow

The interview workflow is evidence-first and deliberately incremental.

## Lifecycle

1. Build the synthesis from source resume analyses and existing interview records.
2. Build or refresh the canonical profile.
3. Review the source evidence for a selected open observation.
4. Mark the observation either `reviewed_resolved` or `reviewed_unresolved`.
5. Only unresolved observations enter the interview stage.
6. Capture one focused answer as a raw user-reported interview record.
7. Re-run synthesis and profile generation to incorporate the new record.

## API

- `build_review_queue(profile, limit=None)`: prioritizes material and job-relevant observations. Unreviewed items are returned as source-review tasks, not interview questions.
- `mark_evidence_review(profile, observation_id, status, notes=None)`: records whether existing evidence resolved the uncertainty.
- `create_interview_record(observation, answer)`: refuses to create an interview record unless the evidence review status is `reviewed_unresolved`.
- `save_interview_record(record, output_dir)`: writes a new JSON record compatible with the existing synthesis loader and refuses to overwrite different content.

## Important distinctions

The interview workflow stores the raw answer. It does not automatically convert the answer into confirmed capability claims. Structured insights and capability hypotheses remain empty until a separate synthesis step has enough evidence to support them.

The current deterministic question templates are starting prompts. They should be refined through real use, and a future LLM-assisted question composer should remain constrained to one question at a time and should cite the underlying observation.

## Run tests

```bash
python -m unittest discover -s career_intelligence/tests -v
```
