"""Seven-phase multi-agent pipeline orchestrator."""

from __future__ import annotations

import json
import queue
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

from actplan.agents import (
    AGENTS,
    build_critique_prompt,
    build_presentation_prompt,
    build_proposal_prompt,
    build_revision_prompt,
    build_runsheet_prompt,
    build_selection_prompt,
    SHARED_CONTEXT,
)
from actplan.image_gen import generate_images_for_stages
from actplan.llm import claude_cli_structured
from actplan.models import (
    ActivityPair,
    AgentCritique,
    AgentProposals,
    PipelineEvent,
    PresentationPage,
    PresentationResult,
    PresentationStage,
    ReadingAnalysis,
    RevisionResult,
    RunSheet,
)


def _emit(q: queue.Queue, event_type: str, phase: int, agent: str | None, data: dict):
    q.put(PipelineEvent(
        event_type=event_type,
        phase=phase,
        agent=agent,
        data=data,
        timestamp=time.time(),
    ))


def run_pipeline(
    reading_text: str,
    event_queue: queue.Queue,
    *,
    past_weeks: str | None = None,
    priority_dimension: str | None = None,
):
    """Run the full 6-phase pipeline, emitting events to the queue."""
    start_time = time.time()

    try:
        # === Phase 1: Content Analysis ===
        _emit(event_queue, "phase_start", 1, None, {
            "phase": 1,
            "name": "Content Analysis",
            "description": "Analyzing the reading to identify key concepts, misconceptions, and tensions...",
        })

        analysis = claude_cli_structured(
            f"Analyze this reading for use in designing in-class activities.\n\n"
            f"Students have ALREADY READ this chapter before class and will be quizzed on it. "
            f"Activities must target the same underlying concepts but through NOVEL scenarios — "
            f"not the examples students already encountered in the reading.\n\n"
            f"You MUST extract a 'do_not_replicate' list: every specific example, experiment, "
            f"illustration, named study, thought experiment, or scenario used in the chapter. "
            f"For each, note which concept it illustrates and why activities should avoid reusing it "
            f"(because students already know it — the goal is transfer to new contexts).\n\n"
            f"THE READING:\n{reading_text}",
            ReadingAnalysis,
            system_prompt=(
                "You are an expert at analyzing academic readings to identify the concepts, "
                "misconceptions, intellectual tensions, and discussion-worthy provocations that "
                "would make the best foundation for interactive classroom activities. "
                "You are especially careful to catalog the specific examples and experiments "
                "the reading uses, so that activities can target the same concepts through "
                "fresh scenarios that test whether students can transfer their understanding."
            ),
        )
        analysis_json = analysis.model_dump_json(indent=2)

        _emit(event_queue, "analysis_complete", 1, None, {
            "phase": 1,
            "title": analysis.title,
            "core_themes": analysis.core_themes,
            "num_concepts": len(analysis.key_concepts),
            "concepts": [c.name for c in analysis.key_concepts],
            "do_not_replicate": [
                {"concept": e.concept, "example": e.example}
                for e in analysis.do_not_replicate
            ],
            "provocations": analysis.discussion_provocations[:3],
        })

        # === Phase 2: Independent Proposals ===
        _emit(event_queue, "phase_start", 2, None, {
            "phase": 2,
            "name": "Independent Proposals",
            "description": "Each agent is independently designing two activities...",
        })

        all_proposals: list[AgentProposals] = []

        def _propose(agent):
            _emit(event_queue, "agent_start", 2, agent.name, {
                "phase": 2, "agent": agent.name, "icon": agent.icon, "color": agent.color,
            })
            prompt = build_proposal_prompt(agent, analysis_json, past_weeks)

            # Augment prompt if this agent's dimension is prioritised
            augment = ""
            if priority_dimension and priority_dimension != "balanced" and agent.dimension == priority_dimension:
                augment = (
                    "\n\nIMPORTANT: Your perspective has been given extra weight this week. "
                    "Be especially thorough and ambitious in your proposals."
                )

            result = claude_cli_structured(
                prompt + augment,
                AgentProposals,
                system_prompt=agent.system_prompt,
            )
            return agent, result

        with ThreadPoolExecutor(max_workers=5) as executor:
            futures = {executor.submit(_propose, agent): agent for agent in AGENTS}
            for future in as_completed(futures):
                agent, proposals = future.result()
                all_proposals.append(proposals)
                _emit(event_queue, "agent_proposal", 2, agent.name, {
                    "phase": 2,
                    "agent": agent.name,
                    "icon": agent.icon,
                    "color": agent.color,
                    "proposals": [
                        {
                            "title": proposals.activity_1.activity_title,
                            "brief": proposals.activity_1.brief_description,
                            "cross_table": proposals.activity_1.cross_table,
                            "energy": proposals.activity_1.energy_level,
                            "cognitive_mode": proposals.activity_1.cognitive_mode,
                            "hook": proposals.activity_1.hook,
                        },
                        {
                            "title": proposals.activity_2.activity_title,
                            "brief": proposals.activity_2.brief_description,
                            "cross_table": proposals.activity_2.cross_table,
                            "energy": proposals.activity_2.energy_level,
                            "cognitive_mode": proposals.activity_2.cognitive_mode,
                            "hook": proposals.activity_2.hook,
                        },
                    ],
                })

        # Flatten all proposals for critique
        flat_proposals = []
        for ap in all_proposals:
            flat_proposals.append(ap.activity_1)
            flat_proposals.append(ap.activity_2)
        all_proposals_json = json.dumps(
            [p.model_dump() for p in flat_proposals], indent=2
        )

        # === Phase 3: Cross-Critique ===
        _emit(event_queue, "phase_start", 3, None, {
            "phase": 3,
            "name": "Cross-Critique",
            "description": "Agents are challenging each other's proposals...",
        })

        all_critiques: list[AgentCritique] = []
        # Track cumulative ratings for scoreboard
        cumulative_ratings: dict[str, list[int]] = {}

        def _critique(agent):
            _emit(event_queue, "agent_start", 3, agent.name, {
                "phase": 3, "agent": agent.name, "icon": agent.icon, "color": agent.color,
            })
            # Each agent critiques proposals from OTHER agents only
            other_proposals = [
                p for p in flat_proposals if p.agent_name != agent.name
            ]
            prompt = build_critique_prompt(
                agent,
                json.dumps([p.model_dump() for p in other_proposals], indent=2),
            )
            result = claude_cli_structured(
                prompt,
                AgentCritique,
                system_prompt=agent.system_prompt,
            )
            return agent, result

        with ThreadPoolExecutor(max_workers=5) as executor:
            futures = {executor.submit(_critique, agent): agent for agent in AGENTS}
            for future in as_completed(futures):
                agent, critique = future.result()
                all_critiques.append(critique)

                # Update cumulative ratings
                for title, rating in critique.ratings.items():
                    cumulative_ratings.setdefault(title, []).append(rating)

                # Build key concerns with severity
                key_concerns = [
                    {"text": c.concern, "severity": c.severity, "target": c.target_activity}
                    for c in critique.critiques
                    if c.severity in ("serious", "moderate")
                ][:5]  # Top 5 concerns

                _emit(event_queue, "agent_critique", 3, agent.name, {
                    "phase": 3,
                    "agent": agent.name,
                    "icon": agent.icon,
                    "color": agent.color,
                    "ratings": critique.ratings,
                    "top_pick": critique.top_pick,
                    "rationale": critique.rationale,
                    "key_concerns": key_concerns,
                    "strengths": critique.strengths,
                })

                # Emit scoreboard update
                rankings = []
                for title, ratings in cumulative_ratings.items():
                    mean = sum(ratings) / len(ratings)
                    rankings.append({
                        "title": title,
                        "mean_rating": round(mean, 1),
                        "num_critics": len(ratings),
                    })
                rankings.sort(key=lambda r: r["mean_rating"], reverse=True)
                if rankings:
                    rankings[0]["leader"] = True
                _emit(event_queue, "scoreboard_update", 3, None, {
                    "rankings": rankings,
                })

        # === Phase 4: Revision ===
        _emit(event_queue, "phase_start", 4, None, {
            "phase": 4,
            "name": "Revision",
            "description": "Top candidates are being revised based on critiques...",
        })

        # Select top 4 by mean rating
        activity_scores = []
        for title, ratings in cumulative_ratings.items():
            mean = sum(ratings) / len(ratings)
            # Apply priority weighting if set
            if priority_dimension and priority_dimension != "balanced":
                for c in all_critiques:
                    if c.critic_agent == next(
                        (a.name for a in AGENTS if a.dimension == priority_dimension), None
                    ):
                        if title in c.ratings:
                            # Add 0.5x extra weight for the prioritised agent
                            mean = (mean * len(ratings) + c.ratings[title] * 0.5) / (len(ratings) + 0.5)
            activity_scores.append((title, mean))
        activity_scores.sort(key=lambda x: x[1], reverse=True)
        top_titles = [t for t, _ in activity_scores[:4]]

        top_proposals = [p for p in flat_proposals if p.activity_title in top_titles]

        # Collect critiques for each top proposal
        revised_activities = []

        def _revise(proposal):
            relevant_critiques = []
            for c in all_critiques:
                relevant = [cp for cp in c.critiques if cp.target_activity == proposal.activity_title]
                if relevant or proposal.activity_title in c.ratings:
                    relevant_critiques.append({
                        "critic": c.critic_agent,
                        "rating": c.ratings.get(proposal.activity_title),
                        "critiques": [cp.model_dump() for cp in relevant],
                    })

            result = claude_cli_structured(
                build_revision_prompt(
                    proposal.model_dump_json(indent=2),
                    json.dumps(relevant_critiques, indent=2),
                    past_weeks,
                ),
                RevisionResult,
            )
            return result.revision

        with ThreadPoolExecutor(max_workers=4) as executor:
            futures = {executor.submit(_revise, p): p for p in top_proposals}
            for future in as_completed(futures):
                proposal = futures[future]
                revision = future.result()
                revised_activities.append(revision)

                _emit(event_queue, "agent_revision", 4, None, {
                    "phase": 4,
                    "original_title": revision.original_title,
                    "revised_title": revision.revised_title,
                    "changes": revision.changes_made,
                })

        # === Phase 5: Final Selection ===
        _emit(event_queue, "phase_start", 5, None, {
            "phase": 5,
            "name": "Final Selection",
            "description": "Choosing the best complementary pair of activities...",
        })

        revised_json = json.dumps([r.model_dump() for r in revised_activities], indent=2)
        critiques_json = json.dumps([c.model_dump() for c in all_critiques], indent=2)

        pair = claude_cli_structured(
            build_selection_prompt(revised_json, analysis_json, critiques_json, priority_dimension),
            ActivityPair,
        )

        _emit(event_queue, "selection", 5, None, {
            "phase": 5,
            "activity_1": pair.activity_1_title,
            "activity_2": pair.activity_2_title,
            "rationale": pair.pairing_rationale,
            "contrast": pair.contrast,
            "coherence": pair.coherence,
        })

        # === Phase 6: Run Sheet Generation ===
        _emit(event_queue, "phase_start", 6, None, {
            "phase": 6,
            "name": "Run Sheet",
            "description": "Generating the detailed run sheet...",
        })

        # Find the selected activities
        selected = [
            r for r in revised_activities
            if r.revised_title in (pair.activity_1_title, pair.activity_2_title)
            or r.original_title in (pair.activity_1_title, pair.activity_2_title)
        ]
        # If matching by title failed, just use the first two revised
        if len(selected) < 2:
            selected = revised_activities[:2]

        selected_json = json.dumps([s.model_dump() for s in selected], indent=2)

        runsheet = claude_cli_structured(
            build_runsheet_prompt(pair.model_dump_json(indent=2), selected_json, analysis_json),
            RunSheet,
        )

        elapsed = time.time() - start_time

        # Build debate log for embedding in the run sheet
        debate_log = {
            "analysis": analysis.model_dump(),
            "proposals": [p.model_dump() for p in flat_proposals],
            "critiques": [c.model_dump() for c in all_critiques],
            "cumulative_ratings": {
                title: {"mean": round(sum(r) / len(r), 1), "ratings": r}
                for title, r in cumulative_ratings.items()
            },
            "revisions": [r.model_dump() for r in revised_activities],
            "selection": pair.model_dump(),
            "elapsed_seconds": round(elapsed),
        }

        _emit(event_queue, "runsheet_ready", 6, None, {
            "phase": 6,
            "elapsed_seconds": round(elapsed),
        })

        # === Phase 7: Presentation Pages ===
        _emit(event_queue, "phase_start", 7, None, {
            "phase": 7,
            "name": "Presentation Pages",
            "description": "Generating student-facing projection pages (if needed)...",
        })

        presentations: dict[int, PresentationPage] = {}

        def _gen_presentation(act, act_num):
            act_json = act.model_dump_json(indent=2)
            result = claude_cli_structured(
                build_presentation_prompt(act_json, analysis_json),
                PresentationResult,
                system_prompt=(
                    "You design interactive activity controllers for projection in a "
                    "150-person lecture hall. Each page walks through an activity stage by "
                    "stage — showing the scenario, instructions, relevant reading concepts, "
                    "and countdown timers. You write concise, high-impact text readable from "
                    "the back of a large room. You break activities into logical stages that "
                    "map to the activity's timing flow."
                ),
            )
            page = result.page

            # Generate images for stages that have image_prompt
            if page.needs_screen and page.stages:
                stage_dicts = [s.model_dump() for s in page.stages]
                stage_dicts = generate_images_for_stages(stage_dicts)
                page = PresentationPage(
                    activity_title=page.activity_title,
                    needs_screen=page.needs_screen,
                    stages=[PresentationStage(**sd) for sd in stage_dicts],
                )

            return act_num, page

        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = [
                executor.submit(_gen_presentation, runsheet.activity_1, 1),
                executor.submit(_gen_presentation, runsheet.activity_2, 2),
            ]
            for future in as_completed(futures):
                act_num, page = future.result()
                if page.needs_screen and page.stages:
                    presentations[act_num] = page
                    _emit(event_queue, "presentation_ready", 7, None, {
                        "phase": 7,
                        "activity_num": act_num,
                        "activity_title": page.activity_title,
                        "num_stages": len(page.stages),
                        "stage_labels": [s.label for s in page.stages],
                    })
                else:
                    _emit(event_queue, "presentation_skipped", 7, None, {
                        "phase": 7,
                        "activity_num": act_num,
                        "activity_title": page.activity_title,
                    })

        elapsed = time.time() - start_time

        _emit(event_queue, "done", 7, None, {
            "elapsed_seconds": round(elapsed),
            "runsheet": runsheet.model_dump(),
            "has_presentations": bool(presentations),
        })

        return runsheet, debate_log, presentations

    except Exception as e:
        _emit(event_queue, "error", 0, None, {
            "error": str(e),
        })
        raise
