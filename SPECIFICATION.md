# The Tribunal — Project Specification

Version: 1.0
Date: 2026-12-21
Status: Initial specification

## 1. Intent

The Tribunal helps a human examine a controversial decision
through multiple independent moral and political perspectives.

It supports human judgment rather than replacing it.

The system must never combine independent judicial verdicts
into a single authoritative conclusion.

## 2. Scope

The initial implementation supports the official course case:

- Case ID: TRB-JS-001
- Defendant: Jon Snow
- Deceased: Daenerys Targaryen
- Question: Was Jon Snow justified in intentionally killing
  Daenerys Targaryen, based on what he knew at the time
  and what he could reasonably expect to happen next?

The judgment is moral and political, not a judgment under
modern criminal law.

## 3. Functional Requirements

### FR-01: Charge Sheet

The application shall allow the user to submit a charge sheet
in the agreed structured format.

The official Jon Snow case shall be available as a preloaded
case that the user can review before submission.

The charge sheet shall contain:

- Case ID
- Source
- Defendant
- Deceased
- Description of the act
- Question to be judged
- Allowed verdicts
- Type of judgment
- Agreed factual record
- Open questions
- Evidence rules

Invalid or incomplete charge sheets shall be rejected with
clear validation messages.

### FR-02: Advocate Agents

Four independent advocate agents shall receive the same
charge sheet and their respective official role profiles.

Defence:

1. Jon Snow — The reluctant protector
2. Tyrion Lannister — The strategist who weighs outcomes

Prosecution:

3. Daenerys Targaryen — The betrayed queen
4. Grey Worm — The soldier who demands justice

Advocates shall execute independently without receiving
the outputs of other advocates.

Each advocate shall return:

- Position: one sentence
- Argument: exactly three evidence-backed points
- Strongest opposing point and response
- Doubt: one uncertainty that could affect the outcome
- Closing statement: maximum 120 words

### FR-03: Judge Agents

Three independent judges shall evaluate the case.

Judge A: Duty and Right
- Based on principles derived from Kant.

Judge B: Harm and Liberty
- Based on principles derived from Mill.

Judge C: Power and Responsibility
- Based on principles derived from Arendt.

Each judge shall receive:

- The original charge sheet
- All four validated advocate arguments
- Its own philosophical profile
- The required verdict format

No judge shall receive another judge's ruling.

Judges shall apply the supplied philosophical principles
without impersonating the philosophers.

Each judge shall return:

- Verdict: JUSTIFIED or NOT JUSTIFIED
- Main principle
- At least two fact-based reasons
- Strongest objection and response
- Doubt: an assumption that could reverse the verdict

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
from the permitted HBO television series.

Predictions and counterfactual alternatives shall be clearly
distinguished from established facts.

The system shall exclude:

- Novel-only events
- Fan theories
- Actor or writer interviews
- Modern criminal law
- Hindsight unavailable to Jon at the time

Evidence references should be traceable to the charge sheet
or explicitly identified permitted television events.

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
- Model configuration
- Agent execution status
- Validated arguments and verdicts
- Validation failures and execution errors

Sensitive credentials shall never appear in run records.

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
- Validation: Pydantic
- LLM provider: OpenRouter
- Orchestration: Python asyncio
- Persistence: SQLite
- Testing: Pytest

The runtime model shall be configurable.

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

DOD-06: The application is deployed and the public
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
