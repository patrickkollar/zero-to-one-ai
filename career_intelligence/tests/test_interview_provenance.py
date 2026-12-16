"""Tests for provenance handling in interview synthesis."""
import unittest

from career_intelligence.src.synthesize import (
    build_capability_network,
    build_interview_inventory,
)


class InterviewProvenanceTests(unittest.TestCase):
    def test_interview_accounts_default_to_user_reported_not_verified(self):
        records = [{
            "record_file": "interview.json",
            "record_path": "interview.json",
            "record": {
                "record_type": "career_interview_observation",
                "record_id": "interview-1",
                "source": {"source_name": "Prior interview"},
                "interview_observations": [{
                    "observation_id": "ib_interview_q1_ownership",
                    "question": "What did you own?",
                    "raw_answer": "I owned operational order execution.",
                }],
            },
        }]
        observations, _ = build_interview_inventory(records)
        self.assertEqual(observations[0]["source_status"], "user_reported_account")

    def test_capability_network_preserves_interview_source_status(self):
        observation = {
            "observation_id": "ib_interview_q1_ownership",
            "question": "What did you own?",
            "raw_answer": "I owned operational order execution.",
            "structured_insights": [],
            "source": "Prior interview",
            "source_type": "user_interview",
            "source_status": "user_reported_account_reconstructed_from_prior_conversation_summary",
            "record_file": "interview.json",
        }
        network = build_capability_network([], [], [observation])
        node = next(
            item for item in network["nodes"]
            if item["node_id"] == "interview_operational_revenue_accountability"
        )
        self.assertEqual(
            node["evidence_status"],
            "user_reported_account_reconstructed_from_prior_conversation_summary",
        )


if __name__ == "__main__":
    unittest.main()
