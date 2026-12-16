"""Streamlit interface for the evidence-first Career Intelligence workflow."""
from pathlib import Path

import streamlit as st

from career_intelligence.src.interview import (
    build_review_queue,
    create_interview_record,
    mark_evidence_review,
    mark_interview_captured,
    save_interview_record,
)
from career_intelligence.src.profile import DEFAULT_OUTPUT, load_json, save_profile

PROFILE_PATH = Path(DEFAULT_OUTPUT)
INTERVIEW_DIR = PROFILE_PATH.parent / "interview_observations"


st.set_page_config(page_title="Career Intelligence", page_icon="🧭", layout="centered")
st.title("Career Intelligence")
st.caption("Build a durable career record from evidence, one unresolved question at a time.")

if not PROFILE_PATH.exists():
    st.info(
        "No canonical profile exists yet. First analyze the source resumes, "
        "run the Career Intelligence synthesis, and build the canonical profile."
    )
    st.code(
        "python -m career_intelligence.src.synthesize\n"
        "python -m career_intelligence.src.profile",
        language="bash",
    )
    st.stop()

profile = load_json(PROFILE_PATH)
queue = build_review_queue(profile)

total_observations = len(profile.get("records", {}).get("open_observations", []))
st.metric("Open observations", len(queue))
st.caption(
    f"{total_observations} observations are retained in the profile. "
    "Only material or useful items enter this review workflow."
)

if not queue:
    st.success("No observations currently need review. The profile is up to date.")
    st.write("New resume evidence or interview records can create the next review cycle.")
    st.stop()

item = queue[0]
st.progress(1 / max(len(queue), 1), text=f"Next item · {len(queue)} in review queue")

st.subheader(item.get("topic") or "Career observation")
st.write(item.get("claim") or "No claim text available.")

if item.get("sources"):
    with st.expander("Source evidence"):
        for source in item["sources"]:
            st.write(
                f"**{source.get('source_name', 'Source')}**"
                + (f" · {source.get('source_file')}" if source.get("source_file") else "")
            )

st.caption(
    f"Materiality: {item.get('materiality', 'unclassified')}  ·  "
    f"Job Needle Finder relevance: {item.get('jnf_relevance', 'unknown')}"
)

observation = next(
    record for record in profile["records"]["open_observations"]
    if record["record_id"] == item["record_id"]
)

if item["stage"] == "source_review":
    st.info(
        "Evidence review comes first. Check the original resumes, interview notes, "
        "and other career records before asking for more information."
    )
    st.write(item["review_instruction"])
    left, right = st.columns(2)
    with left:
        if st.button("Evidence resolves this", type="secondary", use_container_width=True):
            mark_evidence_review(
                profile, item["record_id"], "reviewed_resolved",
                notes="Resolved through review of existing source evidence.",
            )
            save_profile(profile, PROFILE_PATH)
            st.rerun()
    with right:
        if st.button("Still unresolved — ask me", type="primary", use_container_width=True):
            mark_evidence_review(
                profile, item["record_id"], "reviewed_unresolved",
                notes="Existing evidence reviewed; uncertainty remains.",
            )
            save_profile(profile, PROFILE_PATH)
            st.rerun()

else:
    st.info("Existing evidence has been reviewed. This is the one focused question to resolve next.")
    st.subheader(item["question"])
    with st.form("cip_interview_answer"):
        answer = st.text_area(
            "Your answer",
            placeholder="Add the context that should become part of your career record...",
            height=180,
        )
        submitted = st.form_submit_button("Save answer", type="primary")
    if submitted:
        if not answer.strip():
            st.error("Add an answer before saving.")
        else:
            interview_record = create_interview_record(observation, answer)
            save_interview_record(interview_record, INTERVIEW_DIR)
            mark_interview_captured(
                profile,
                item["record_id"],
                interview_record["record_id"],
            )
            save_profile(profile, PROFILE_PATH)
            st.success(
                "Answer saved as a user-reported interview observation. "
                "It has not been promoted to a verified capability or accomplishment."
            )
            st.rerun()

with st.expander("How this workflow works"):
    st.markdown(
        """
        1. Review the existing source evidence.
        2. If the uncertainty is already resolved, close the item without an interview.
        3. If it remains unresolved, answer one focused question.
        4. The raw answer is saved separately as a user-reported interview record.
        5. Re-run synthesis and profile generation to incorporate it.

        The system preserves the answer as reported. It does not automatically
        convert an answer into a confirmed capability, accomplishment, or fact.
        """
    )
