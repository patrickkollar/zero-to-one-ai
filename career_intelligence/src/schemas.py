"""
Core data models for the Career Intelligence Profile.

These models represent a provisional understanding of a person's
career based on source material and later user interviews.

Important:
- Extracted information is not automatically treated as truth.
- Every career signal should retain its source and status.
- Resume analysis is kept separate from the evolving Career
  Intelligence Profile.
- A capability's relationship to the person's experience is
  explicitly represented.
"""

from typing import Literal

from pydantic import BaseModel, Field


SourceType = Literal[
    "resume",
    "linkedin",
    "document",
    "user_interview",
    "user_confirmation",
    "ai_inference",
]


SignalStatus = Literal[
    "observed",
    "inferred",
    "confirmed",
    "evidence_backed",
]


CapabilityRelationship = Literal[
    "direct",
    "transferable",
    "adjacent",
    "unknown",
]


class SourceReference(BaseModel):
    """
    Where a piece of career information came from.
    """

    source_type: SourceType
    source_name: str
    location: str | None = None


class CareerSignal(BaseModel):
    """
    A single piece of information extracted or inferred
    about the person's career.
    """

    category: str
    statement: str

    status: SignalStatus = "observed"

    confidence: float = Field(
        default=0.0,
        ge=0.0,
        le=1.0,
    )

    sources: list[SourceReference] = Field(
        default_factory=list
    )

    notes: str | None = None


class CapabilitySignal(CareerSignal):
    """
    A career capability plus the system's current understanding
    of how that capability relates to the person's experience.
    """

    relationship: CapabilityRelationship = "unknown"


class Role(BaseModel):
    """
    A role identified from career source material.
    """

    employer: str
    title: str

    start_date: str | None = None
    end_date: str | None = None

    responsibilities: list[str] = Field(
        default_factory=list
    )

    scope: list[str] = Field(
        default_factory=list
    )

    accomplishments: list[str] = Field(
        default_factory=list
    )

    sources: list[SourceReference] = Field(
        default_factory=list
    )


class ResumeAnalysis(BaseModel):
    """
    Structured analysis of a single resume.

    This represents what the system found in one source.
    It is deliberately separate from the Career Intelligence
    Profile because multiple resumes may contain overlapping,
    evolving, or conflicting information.
    """

    source: SourceReference

    professional_identity_signals: list[CareerSignal] = Field(
        default_factory=list
    )

    roles: list[Role] = Field(
        default_factory=list
    )

    capability_signals: list[CapabilitySignal] = Field(
        default_factory=list
    )

    accomplishment_signals: list[CareerSignal] = Field(
        default_factory=list
    )

    development_signals: list[CareerSignal] = Field(
        default_factory=list
    )

    career_direction_signals: list[CareerSignal] = Field(
        default_factory=list
    )

    preference_signals: list[CareerSignal] = Field(
        default_factory=list
    )

    repeated_themes: list[str] = Field(
        default_factory=list
    )

    significant_claims: list[str] = Field(
        default_factory=list
    )

    unclear_or_underdeveloped_claims: list[str] = Field(
        default_factory=list
    )

    open_questions: list[str] = Field(
        default_factory=list
    )


class CareerIntelligenceProfile(BaseModel):
    """
    Provisional Career Intelligence Profile.

    This is the system's current understanding of the person.
    It should evolve as additional documents are analyzed and
    the user confirms or corrects the system's understanding.
    """

    professional_identity: list[CareerSignal] = Field(
        default_factory=list
    )

    roles: list[Role] = Field(
        default_factory=list
    )

    capabilities: list[CapabilitySignal] = Field(
        default_factory=list
    )

    accomplishments: list[CareerSignal] = Field(
        default_factory=list
    )

    development_areas: list[CareerSignal] = Field(
        default_factory=list
    )

    career_direction: list[CareerSignal] = Field(
        default_factory=list
    )

    preferences: list[CareerSignal] = Field(
        default_factory=list
    )

    open_questions: list[str] = Field(
        default_factory=list
    )
    