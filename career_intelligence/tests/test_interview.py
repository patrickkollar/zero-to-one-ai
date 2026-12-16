"""Tests for the evidence-first CIP interview workflow."""
import tempfile
import unittest
from pathlib import Path

from career_intelligence.src.interview import (
    build_review_queue,
    create_interview_record,
    mark_evidence_review,
    save_interview_record,
)


class InterviewWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.profile = {
            "records": {
                "open_observations": [{
                    "record_id": "observation_123",
                    "record_type": "observation",
                    "record_status": "active",
                    "claim": "Clarify ownership of a material order backlog.",
                    "category": "leadership_and_scope",
                    "materiality": "material",
                    "jnf_relevance": "potentially_high",
                    "recommended_action": "candidate_for_targeted_interview",
                    "uncertainty_type": "ownership_or_accountability",
                    "sources": [{"source_name": "Resume A"}],
                    "review": {"status": "unreviewed"},
                }]
            }
        }

    def test_queue_starts_with_source_review_not_an_interview(self):
        queue = build_review_queue(self.profile)
        self.assertEqual(len(queue), 1)
        self.assertEqual(queue[0]["stage"], "source_review")
        self.assertIsNone(queue[0]["question"])

    def test_interview_requires_evidence_review_gate(self):
        queue_item = build_review_queue(self.profile)[0]
        with self.assertRaises(ValueError):
            create_interview_record(
                {"record_id": queue_item["record_id"], "uncertainty_type": queue_item["uncertainty_type"]},
                "I owned the operating process.",
            )

    def test_reviewed_unresolved_item_produces_one_focused_question(self):
        mark_evidence_review(
            self.profile, "observation_123", "reviewed_unresolved",
            notes="Reviewed source resumes; scope remains unclear.",
            reviewed_at="2026-12-16T12:00:00Z",
        )
        queue = build_review_queue(self.profile)
        self.assertEqual(queue[0]["stage"], "interview")
        self.assertEqual(
            queue[0]["question"],
            "What did you personally own or have authority to decide?",
        )
        record = create_interview_record(
            self.profile["records"]["open_observations"][0],
            "I owned order execution and escalations, but not accounting policy.",
            captured_at="2026-12-16T12:05:00Z",
        )
        self.assertEqual(record["record_type"], "career_interview_observation")
        self.assertEqual(record["interview_observations"][0]["observation_id"], "observation_123")
        self.assertEqual(record["interview_observations"][0]["structured_insights"], [])

    def test_captured_observation_leaves_queue(self):
        mark_evidence_review(self.profile, "observation_123", "reviewed_unresolved")
        record = create_interview_record(
            self.profile["records"]["open_observations"][0],
            "I owned order execution.",
            captured_at="2026-12-16T12:05:00Z",
        )
        from career_intelligence.src.interview import mark_interview_captured
        mark_interview_captured(
            self.profile, "observation_123", record["record_id"],
            captured_at="2026-12-16T12:06:00Z",
        )
        self.assertEqual(build_review_queue(self.profile), [])

    def test_resolved_observation_leaves_queue(self):
        mark_evidence_review(self.profile, "observation_123", "reviewed_resolved")
        self.assertEqual(build_review_queue(self.profile), [])

    def test_save_is_idempotent_and_refuses_overwrite(self):
        mark_evidence_review(self.profile, "observation_123", "reviewed_unresolved")
        record = create_interview_record(
            self.profile["records"]["open_observations"][0],
            "I owned the operating process.",
            captured_at="2026-12-16T12:05:00Z",
        )
        with tempfile.TemporaryDirectory() as directory:
            path = save_interview_record(record, directory)
            self.assertTrue(path.exists())
            self.assertEqual(save_interview_record(record, directory), path)


if __name__ == "__main__":
    unittest.main()
