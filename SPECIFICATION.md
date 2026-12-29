# The Tribunal — Project Specification

Version: 1.2
Date: 2026-12-29
Status: Source-corrected specification with Task 005C version requirements

## 1. Intent

The Tribunal helps a human examine a controversial decision
through multiple independent moral and political perspectives.

It supports human judgment rather than replacing it.

The system must never combine independent judicial verdicts
into a single authoritative conclusion.

## 2. Scope

The initial implementation supports the official course case:

- Case ID: TRB-JS-001
- Case asset pack version: 1.0
- Source: HBO TV series Game of Thrones, up to and including
  Season 8, Episode 6, “The Iron Throne”
- Defendant: Jon Snow (Aegon Targaryen)
- Deceased: Daenerys Targaryen
- Act: Jon Snow intentionally killed Daenerys Targaryen.
- Question: Evaluate whether the act was justified using
  information reasonably available at the time.
- The exact official wording is retained in the private case assets.

The judgment is moral and political, not a judgment under
modern criminal law.

## 3. Functional Requirements

### FR-01: Charge Sheet

The application shall allow the user to submit a charge sheet
in the agreed structured format.

The official Jon Snow case shall be available as a preloaded
case that the user can review before submission.

The charge sheet shall contain:

- Case ID and version
- Case title
- Source
- Defendant
- Deceased
- Description of the act (“What happened”)
- Question to be judged, using the official wording
- Allowed verdicts: JUSTIFIED or NOT JUSTIFIED
- Type of judgment
- Agreed factual record, with stable fact IDs for each
  recorded fact
- All six open questions: Urgency, Necessity, Authority,
  Motive, Proportion and Responsibility
- Note to judges
- Evidence rules, including excluded evidence and the official
  exercise-leader exception recorded as documentation only

Stable fact IDs shall support evidence traceability without
adding to or changing the official factual record.

Invalid or incomplete charge sheets shall be rejected with
clear validation messages.

### FR-02: Advocate Agents

Four independent advocate agents shall receive the same
charge sheet and their respective official role profiles.

Defence:

1. Jon Snow — The reluctant protector
   (speaks for himself)
2. Tyrion Lannister — The strategist who weighs outcomes
   (speaks for Jon)

Prosecution:

3. Daenerys Targaryen — The betrayed queen
   (speaks for herself)
4. Grey Worm — The soldier who demands justice
   (speaks for Daenerys)

Each advocate profile shall preserve the official profile
fields: task, background, values, key evidence to stress,
how to argue, must admit, blind spots, tone and must not.

Advocates shall execute independently without receiving
the outputs of other advocates.

Each advocate shall return:

- Position: one sentence that says whether the killing was
  justified, and why
- Argument: exactly three points, each backed by facts from
  the charge sheet and referencing charge-sheet fact IDs
- Strongest point against the advocate: state it fairly,
  then answer it
- Doubt: one unclear fact, or one “what if”, that could
  change the outcome
- Closing statement: 120 words or fewer; argue the advocate’s
  side and leave the verdict to the judges

### FR-03: Judge Agents

Three independent judges shall evaluate the case.

Judge A: Duty and Right
- Based on principles derived from Kant.
- Profile books: Groundwork of the Metaphysics of Morals,
  The Metaphysics of Morals, Perpetual Peace.

Judge B: Harm and Liberty
- Based on principles derived from Mill.
- Profile books: Utilitarianism, On Liberty, Considerations
  on Representative Government.

Judge C: Power and Responsibility
- Based on principles derived from Arendt.
- Profile books: The Human Condition, On Violence,
  Eichmann in Jerusalem.

Each judge profile shall preserve the official main focus,
the three books and their takeaways, the questions this
judge must ask, what matters most, limits and ruling
instructions.

Each judge shall receive:

- The original charge sheet
- All four validated advocate arguments
- Its own philosophical profile
- The required verdict format

No judge shall receive another judge's ruling.

Judges shall apply the supplied philosophical principles
without impersonating the philosophers. They do not pretend
to be Kant, Mill, or Arendt, and they make no claim to know
what these thinkers would have decided.

Each judge shall return:

- Verdict: JUSTIFIED or NOT JUSTIFIED, and nothing else
- Main principle: name the principle from the judge’s profile
  that matters most to the decision
- Reasons: at least two, each based on facts
- Strongest objection: state it, then answer it
- Doubt: name the assumption that would most likely flip the
  verdict if it were wrong

### FR-04: Workflow

The workflow shall follow two stages:

Stage 1: Execute four independent advocates.
Stage 2: Execute three independent judges.

Stage 2 shall begin only after all four advocate outputs
have been successfully validated.

Independent calls may execute concurrently.

### FR-05: Verdict Presentation

The application shall display the three judicial verdicts
side by side with their complete reasoning.

The application shall not:

- Produce a majority verdict
- Average or merge verdicts
- Rank judges by correctness
- Declare a final automated judgment

The final judgment remains with the human user.

### FR-06: Evidence Grounding

Agents shall use only the agreed factual record and events
from the permitted HBO television series, up to and including
Season 8, Episode 6, “The Iron Throne”.

Predictions and counterfactual alternatives shall be clearly
distinguished from established facts.

Agents shall:

- Judge Jon’s decision by what he could reasonably know at
  the time, ignoring what viewers learned later and anything
  that happened afterwards.
- Keep what people actually did apart from guesses about what
  they would do. If making a prediction, say so and list the
  facts behind it.
- Treat each suggested alternative as a “what if”, testing
  whether it could work, whether there was time, who
  controlled Drogon and the armies, and what failure would
  cost.
- Weigh Daenerys’s good deeds and her later wrongs together;
  neither cancels the other.
- Treat an advocate’s claim as evidence only when the agreed
  facts or the TV series support it.

The system shall exclude:

- Novel-only events
- Fan theories
- Actor or writer interviews
- Modern criminal law
- Hindsight unavailable to Jon at the time

Evidence references should be traceable to the charge sheet
or explicitly identified permitted television events.
Advocate arguments shall reference charge-sheet facts using
stable fact IDs. Validating that a fact ID exists establishes
structural reference only, not semantic grounding.

The official case asset pack states that the exercise leader
may allow any excluded source by saying so clearly. That
exception shall be preserved as documentation only; the
application shall not implement an override mechanism for
excluded evidence.

### FR-07: Failure Handling

The application shall clearly distinguish successful,
running and failed executions.

Provider errors, timeouts, missing fields and invalid model
responses shall never be presented as valid verdicts.

If an advocate fails, the judging stage shall not proceed.

If a judge fails, its failure shall be shown explicitly.
Other successfully validated judge outputs may remain visible,
but the overall run shall be marked incomplete.

No default verdict shall be generated.

### FR-08: Run History

The application shall record:

- Unique run identifier
- Execution timestamp
- Case identifier
- Model configuration and server-side participant model assignments
- Agent execution status
- Validated arguments and verdicts
- Validation failures and execution errors

Sensitive credentials shall never appear in run records.

### FR-09: Tribunal Versions

Both versions shall be available in the same repository and deployed
application and shall preserve all charge-sheet, profile, prompt,
independence, evidence-grounding, output-format, failure-handling and
presentation requirements.

- Version 1 (`version_1`): one configured LLM plays all seven
  participants.
- Version 2 (`version_2`): seven distinct configured LLMs play the
  seven participants, one model per participant.

The user shall be able to select either version for a run. The selected
version and the resolved assignments shall be recorded with the run.

Model assignments shall be configured server-side. The client may select
a supported version but shall not supply arbitrary model identifiers.
Version 2 shall require a complete assignment for all seven official
participants and reject duplicate model assignments. Mock execution
shall visibly identify configured models without claiming verified
provider diversity. Live execution shall record returned model metadata
where supplied, report missing or mismatched metadata, and never
fabricate unknown actual models.

## 4. Non-Functional Requirements

### NFR-01: Security

API credentials shall be stored in environment variables.
Secrets shall never be committed to the public repository
or exposed to the browser.

### NFR-02: Usability

The interface shall clearly communicate the next action,
current execution state, results and failures.

### NFR-03: Maintainability

Case assets, agent profiles, schemas, model access,
orchestration and interface code shall be separated.

### NFR-04: Testability

The workflow shall support mocked model responses so that
automated tests do not require paid API calls.

### NFR-05: Auditability

Development decisions, agent instructions, implementation
changes and verification results shall be recorded.

### NFR-06: Deployment

The completed application shall be accessible through
a deployed web application URL.

## 5. Proposed Architecture

- Backend: Python and FastAPI
- Frontend: HTML, CSS and JavaScript
- Validation: Pydantic v2
- LLM provider: OpenRouter
- Orchestration: Python asyncio
- Persistence: SQLite
- Testing: Pytest

Pydantic v2 models shall be the single source of truth for
structured asset and agent-output validation. Duplicate
handwritten JSON schemas shall not be maintained.

The runtime model and version-specific participant assignments shall be configurable server-side. One run uses one execution mode consistently.

The deployment platform shall be selected after verifying
its compatibility with the application.

## 6. Definition of Done

DOD-01: The user submits a charge sheet in the agreed format.

DOD-02: Four advocates and three judges run independently,
and no judge sees another judge's ruling.

DOD-03: Every agent output follows the required format.

DOD-04: Three verdicts are displayed side by side,
without aggregation.

DOD-05: Failed executions are shown as failures,
never as verdicts.

DOD-06: Version 1 and Version 2 both execute the full independent
workflow with their configured single-model and distinct-model
assignments respectively.

DOD-07: The application is deployed and the public
GitHub repository contains its audit trail.

## 7. Development Protocol

All application implementation shall be directed through
OpenCode.

Each development turn shall include:

1. Intent
2. Specification
3. Context
4. Plan
5. Execution
6. Verification
7. Audit trail

A Git commit shall be made before every coding-agent run.

Implementation changes shall be reviewed and verified
before being accepted.

The context file shall be maintained throughout development.

## 8. Source Materials

- Agentic Software Engineering, Session 4,
  17 December 2026.
- Tribunal: Jon Snow Case Asset Pack,
  TRB-JS-001, Version 1.0.
- Course project submission requirements.

Original and derived course materials shall remain excluded
from the public repository until redistribution permission
is confirmed.
