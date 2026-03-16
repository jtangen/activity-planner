"""Pydantic models for all pipeline stages."""

from __future__ import annotations

from dataclasses import dataclass, field
from pydantic import BaseModel


# --- Phase 1: Content Analysis ---

class KeyConcept(BaseModel):
    name: str
    description: str
    reading_evidence: str
    misconceptions: list[str]
    intellectual_tensions: list[str]


class ReadingExample(BaseModel):
    concept: str
    example: str
    why_avoid: str


class ReadingAnalysis(BaseModel):
    title: str
    core_themes: list[str]
    key_concepts: list[KeyConcept]
    do_not_replicate: list[ReadingExample]
    discussion_provocations: list[str]
    content_summary: str


# --- Phase 2: Activity Proposals ---

class ActivityProposal(BaseModel):
    agent_name: str
    activity_title: str
    hook: str
    social_structure: str
    brief_description: str
    timing_sketch: str
    why_it_works: str
    reading_grounding: str
    cross_table: bool
    energy_level: str
    cognitive_mode: str


class AgentProposals(BaseModel):
    agent_name: str
    activity_1: ActivityProposal
    activity_2: ActivityProposal


# --- Phase 3: Cross-Critique ---

class CritiquePoint(BaseModel):
    target_activity: str
    dimension: str
    concern: str
    severity: str  # "minor", "moderate", "serious"
    suggestion: str


class AgentCritique(BaseModel):
    critic_agent: str
    ratings: dict[str, int]
    strengths: dict[str, list[str]]
    critiques: list[CritiquePoint]
    top_pick: str
    rationale: str


# --- Phase 4: Revision ---

class RevisedActivity(BaseModel):
    original_title: str
    revised_title: str
    changes_made: list[str]
    activity: ActivityProposal


class RevisionResult(BaseModel):
    revision: RevisedActivity


# --- Phase 5: Final Selection ---

class ActivityPair(BaseModel):
    activity_1_title: str
    activity_2_title: str
    pairing_rationale: str
    contrast: str
    coherence: str


# --- Phase 6: Run Sheet ---

class ActivityRunSheet(BaseModel):
    title: str
    hook: str
    social_structure: str
    duration_minutes: int
    timing_sketch: str
    screen_cues: str = ""
    key_concepts: list[str]
    contingency_notes: str


class RunSheet(BaseModel):
    week_title: str
    content_summary: str
    activity_1: ActivityRunSheet
    activity_2: ActivityRunSheet
    pairing_rationale: str
    contrast_note: str
    coherence_note: str


# --- Phase 7: Presentation Pages ---

class PresentationStage(BaseModel):
    label: str  # e.g. "THE SCENARIO", "YOUR TASK", "SHARE", "THE REVEAL"
    main_text: str  # Primary content — scenario, prompt, question (plain text, \n for breaks)
    instructions: str = ""  # What students do right now — plain, specific, no jargon
    layout: str = "center"  # "center" (default), "scenario" (left-aligned long text)
    image_prompt: str = ""  # Prompt for Gemini image gen (empty = no image)
    image_data: str = ""  # base64 JPEG data (populated after Gemini call)


class PresentationPage(BaseModel):
    activity_title: str
    needs_screen: bool
    stages: list[PresentationStage]


class PresentationResult(BaseModel):
    page: PresentationPage


# --- Pipeline Events ---

@dataclass
class PipelineEvent:
    event_type: str
    phase: int
    agent: str | None
    data: dict
    timestamp: float = 0.0
