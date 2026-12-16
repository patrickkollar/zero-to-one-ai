"""Tests for canonical CIP construction and preservation rules."""
import unittest

from career_intelligence.src.profile import build_profile


class CanonicalProfileTests(unittest.TestCase):
    def setUp(self):
        self.synthesis = {
            "schema_version": "1.5",
            "generated_at": "2026-12-16T12:00:00+00:00",
            "source_count": 1,
            "interview_record_count": 0,
            "professional_identity_signals": [{
                "category": "operating_leadership",
                "statement": "Builds scalable operating models",
                "status": "observed",
                "confidence": 0.8,
                "source": "Resume A",
                "analysis_file": "resume_a.json",
            }],
            "capabilities": [], "accomplishments": [],
            "development_signals": [], "career_direction_signals": [],
            "preference_signals": [], "repeated_themes": [],
            "open_questions": [], "roles": [],
            "interview_observations": [],
            "interview_capability_hypotheses": [],
            "capability_network": {"nodes": [], "edges": []},
            "role_discrepancies": [], "limitations": [],
        }

    def test_builds_stable_ids_and_unreviewed_records(self):
        first = build_profile(self.synthesis, generated_at="2026-12-16T12:01:00Z")
        second = build_profile(self.synthesis, generated_at="2026-12-16T12:02:00Z")
        a = first["records"]["professional_identity"][0]
        b = second["records"]["professional_identity"][0]
        self.assertEqual(a["record_id"], b["record_id"])
        self.assertEqual(a["review"]["status"], "unreviewed")
        self.assertEqual(a["record_status"], "active")

    def test_preserves_human_review_when_refreshed(self):
        first = build_profile(self.synthesis)
        record = first["records"]["professional_identity"][0]
        record["review"] = {
            "status": "confirmed",
            "confirmed_statement": "Builds and improves scalable operating models",
            "notes": "Confirmed in interview",
            "reviewed_at": "2026-12-16",
        }
        refreshed = build_profile(self.synthesis, first)
        updated = refreshed["records"]["professional_identity"][0]
        self.assertEqual(updated["review"]["status"], "confirmed")
        self.assertEqual(updated["review"]["confirmed_statement"],
                         "Builds and improves scalable operating models")

    def test_preserves_evidence_review_state_when_refreshed(self):
        first = build_profile(self.synthesis)
        record = first["records"]["professional_identity"][0]
        record["investigation"] = {
            "evidence_review_status": "reviewed_unresolved",
            "evidence_review_notes": "Checked source documents",
            "evidence_reviewed_at": "2026-12-16",
        }
        refreshed = build_profile(self.synthesis, first)
        updated = refreshed["records"]["professional_identity"][0]
        self.assertEqual(
            updated["investigation"]["evidence_review_status"],
            "reviewed_unresolved",
        )
        self.assertEqual(
            updated["investigation"]["evidence_review_notes"],
            "Checked source documents",
        )

    def test_retains_removed_source_record_instead_of_deleting(self):
        first = build_profile(self.synthesis)
        refreshed = build_profile({**self.synthesis, "professional_identity_signals": []}, first)
        old = refreshed["records"]["professional_identity"][0]
        self.assertEqual(old["record_status"], "not_in_latest_synthesis")

    def test_does_not_claim_resume_observation_is_verified(self):
        profile = build_profile(self.synthesis)
        record = profile["records"]["professional_identity"][0]
        self.assertEqual(record["evidence_status"], "observed")
        self.assertEqual(profile["profile_status"], "provisional")
        self.assertTrue(any("not independently verified" in x
                            for x in profile["provenance_policy"]))


if __name__ == "__main__":
    unittest.main()
