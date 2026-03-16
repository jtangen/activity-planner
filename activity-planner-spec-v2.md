# Multi-Agent Activity Planner
## Build Specification for Claude Code

---

## What This Is

A system that takes a weekly course reading (PDF upload) and produces a detailed run sheet for two major in-class activities. Multiple AI agents analyze the reading from different perspectives, propose activities, challenge each other's proposals, and converge on an optimized plan.

You have significant creative latitude in how you architect this. What follows is the essential context you need to build something excellent.

---

## The Classroom

- ~150 undergraduate students seated at tables of 8, randomly assigned each week
- Flipped classroom: students complete readings and practice quizzes before class
- 1 instructor + teaching assistants (~1 per 30–40 students)
- The two activities are the centrepiece of each session, roughly 25–35 minutes each, separated by a 15-minute break
- Before the activities: a welcoming routine, provocative opening discussion questions, and an AI exploration showcase. After: brief quiz prep and a low-stakes weekly quiz.
- Low-tech environment: assume paper, whiteboards, markers, physical movement, and voices. Phone-based polling is fine. Don't design activities that require laptops or can be derailed by tech failure.

---

## What 20 Years of Experimentation Has Taught Me

These aren't theoretical preferences — they're hard-won insights from running hundreds of different activity designs with thousands of students. Treat these as the ground truth the system must honour:

**The activities that work best are highly social.** Students talking, debating, arguing, explaining to each other, solving problems together, moving between tables. The energy in the room should be audible. If an activity can be completed in silence, it's the wrong activity.

**Cross-table interaction is transformative.** When students carry ideas between tables — as envoys, in jigsaw expert groups, during gallery walks, in speed-dating rotations — the energy and learning both spike. At least one of the two activities should get students interacting beyond their own table.

**Activities must be irresistible, not just instructional.** The best activities are ones students *want* to do — where they forget they're in a classroom. Framing matters enormously. A debate about whether experts can be trusted is more compelling than "discuss the limitations of expertise." Same content, completely different buy-in.

**Variety prevents staleness.** The two activities within a session should feel different from each other (different structure, energy, cognitive mode). And activities should vary from week to week so students don't fall into routine.

**Structure enables participation, not compliance.** Assigning roles, structuring turn-taking, using think-write-pair-share progressions — these aren't bureaucratic overhead. They're how you ensure 80%+ of students actually speak, not just the confident few.

**The activity must work even if some students didn't do the reading.** Roughly 20% won't have. The design should create enough context and peer scaffolding that unprepared students can still engage meaningfully (and are motivated to prepare next time).

**Three minutes max for setup.** If it takes longer than three minutes to explain what students should do, the activity is too complicated. The best activities have simple rules and emergent complexity.

**Clear endpoints, not open-ended discussion.** "Discuss until I tell you to stop" produces diminishing returns. Activities need a destination — a product, a decision, a ranking, a verdict, a prediction to test.

---

## The Research Foundation

The system should be informed by — but not slavishly bound to — the following evidence base. Use this as deep background knowledge that shapes the agents' reasoning:

**Cognitive dimension:**
- Chi & Wylie's ICAP framework: Interactive and Constructive engagement dramatically outperform Active and Passive modes. Activities should push past "doing stuff" into genuine co-generation of ideas.
- Retrieval practice (Adesope et al., 2017: g = 0.61) — weave in moments where students recall from the reading without looking at it.
- Productive failure (Kapur; d = 0.36–0.58) — posing challenging problems before instruction can outperform direct instruction first.
- Desirable difficulties: interleaving, generation effects, varied practice conditions all enhance long-term retention even though they feel harder in the moment.
- Bloom's taxonomy / Fink's taxonomy of significant learning — activities should reach beyond recall and comprehension into application, analysis, evaluation, and creation.

**Social dimension:**
- Peer Instruction (Mazur): peer discussion improves understanding even when no student initially knows the correct answer (Smith et al., 2009). The social process of articulating and defending ideas is itself the learning mechanism.
- Optimal group size for most tasks is 3–4; tables of 8 work best as two sub-groups that converge for synthesis.
- Structured Academic Controversy (Johnson & Johnson): d = 0.68 for achievement, d = 0.91 for perspective-taking.
- Equity requires deliberate structural intervention (Cohen & Lotan's Complex Instruction). Without explicit role assignment, turn-taking structures, and multiple-abilities framing, high-status students dominate and the participation gap widens.
- SCALE-UP model: tables of ~9 with sub-teams of 3, producing DFW rates 1/3 of traditional classes.
- POGIL: rotating roles (facilitator, recorder, presenter, reflector) with 38% failure reduction.

**Engagement dimension:**
- Self-Determination Theory (Deci & Ryan): autonomy, competence, and relatedness drive intrinsic motivation. Relatedness is the strongest predictor in classroom settings (Wang et al., 2019).
- Flow conditions (Csikszentmihalyi): clear goals, immediate feedback, challenge-skill balance.
- The perception paradox (Deslauriers et al., 2019): students learn more during active learning but perceive they learn less. Effortful processing feels like failure but produces deeper understanding.
- Psychological safety as precondition: belonging interventions can halve achievement gaps over multiple years (Walton & Cohen, 2011).
- Theobald et al. (2020): high-intensity active learning (>2/3 of class time genuinely active) delivers a 76% reduction in achievement gaps.

**Timing and facilitation:**
- Modality shifts (individual → pair → table → whole class; reading → discussing → writing → presenting) serve as attention refreshers. The "10-minute attention span" is mostly myth, but activity variety sustains engagement.
- Physical instructor/TA circulation is the single most important facilitation behaviour (Tharayil et al., 2018).
- Formative assessment integrated throughout (Black & Wiliam: d = 0.40–0.70).
- Pre-class preparation compliance is ~20–30% without accountability; pre-class quizzes are essential.

---

## What the System Should Do

### Input
- A PDF of the week's reading (required)
- Optionally: week number/topic, previous activity log, instructor notes, course learning objectives

### Process
Build a multi-agent system where agents with different specialisations (content, social dynamics, learning science, engagement, integration — or whatever agent architecture you determine works best) independently analyse the reading, propose activities, critique each other's proposals, and negotiate toward the best possible plan.

The key insight is that **the critique and negotiation phases matter more than the initial proposals.** A mediocre activity that survives rigorous cross-examination from multiple perspectives is better than a brilliant-sounding activity that nobody stress-tested. Design the agent interactions to maximise the quality of this adversarial refinement.

### Output
A detailed, practical run sheet for two in-class activities that a teaching assistant could pick up 10 minutes before class and execute without additional briefing. It should include:

- A brief content summary highlighting the key concepts, misconceptions, and intellectual tensions from the reading
- For each activity: a compelling title, a hook/framing for how to introduce it, the social structure, a minute-by-minute breakdown, TA notes, and contingency plans (running short, running long, energy dropping, a table getting stuck)
- A coherence check: how the two activities connect to each other and collectively cover the week's most important ideas
- What makes these two activities different from each other (structure, energy, cognitive demand)

---

## Quality Signals

You'll know the system is working well when:

- The run sheet describes activities that are genuinely social and would produce a loud, engaged room
- At least one activity involves cross-table interaction
- The activities are clearly grounded in the specific reading (not generic "discuss the topic" prompts)
- A TA could run them cold from the run sheet
- The two activities feel different from each other
- You read the activity description and think "I'd want to do this" — not "I'd comply with this"
- The agent debate actually improved the final design (you can see where critiques led to meaningful changes)

---

## Go Build It

You have the classroom context, the instructor's principles, the research base, and the output requirements. Design the agent architecture, the interaction protocol, the prompts, and the output format in whatever way you think will produce the best results. Surprise me.
