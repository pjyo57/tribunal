# Agent Task 004 — Frontend and Backend Hardening

## Intent

Deliver a functional, visually distinctive, responsive
Tribunal web application connected to the verified backend.

Resolve identified backend issues before live integration.

## Required Context

Read:

- AGENTS.md
- SPECIFICATION.md
- README.md
- docs/DESIGN.md
- docs/VERIFICATION.md
- docs/AUDIT_TRAIL.md
- docs/agent_tasks/003_backend_implementation.md
- Existing application files under app/
- Existing automated tests under tests/
- Structured private case assets

The verified backend baseline is commit 726fe55.

## Part A — Backend Hardening

### A1. Safe Asset Loading

- Validate case identifiers before constructing paths.
- Prevent directory traversal and unsafe path resolution.
- Ensure resolved paths remain inside the configured
  asset directory.
- Handle unsupported case IDs gracefully.
- Add regression tests for malicious and invalid IDs.

### A2. Execution Mode

- Remove hardcoded mock-mode metadata in orchestration.
- Derive execution mode from the configured client.
- Keep mock mode as the only supported mode for now.
- Reject unsupported execution modes explicitly.
- Never silently substitute mock mode for live mode.

### A3. Prompt Instruction Hierarchy

Clarify the distinction between:

- Trusted system and workflow instructions.
- Approved advocate or judge role instructions.
- Untrusted submitted charge-sheet content.
- Untrusted generated advocate arguments.

Approved role instructions must remain effective.

Submitted case content and generated arguments must
not override workflow rules.

### A4. Hindsight Protection

Inspect the private advocate and judge profiles for
information that became available after the decision.

Exclude such information from runtime evidence context
without modifying the original private source assets.

Preserve legitimate role instructions and pre-decision
background information.

Add regression tests for the runtime prompt.

Document that prompt restrictions cannot guarantee
perfect factual grounding in live model outputs.

### A5. Error Handling

- Ensure API errors do not expose internal paths,
  credentials, stack traces or authorization headers.
- Preserve useful sanitized failure messages.
- Add appropriate regression tests.

Do not change the official judge output format.

Judge semantic grounding evaluation remains a separate
live-integration concern.

## Part B — Frontend Foundation

Create:

- frontend/index.html
- frontend/styles.css
- frontend/app.js

Serve the frontend through the existing FastAPI application.

The root URL must display the Tribunal application.

Keep existing API endpoints and Swagger documentation
functional.

Use plain HTML, CSS and JavaScript.

Do not introduce a separate frontend framework,
build pipeline or unnecessary dependencies.

Do not rely on external CDNs or copyrighted artwork.

## Part C — Visual Design

Create an elegant judicial interface inspired by a
medieval tribunal, without copying an existing website.

Design direction:

- Dark charcoal background.
- Warm ivory text.
- Restrained antique-gold accents.
- Muted blue accents for defense.
- Muted red accents for prosecution.
- Serif headings and readable body typography.
- Subtle borders and generous spacing.
- Minimal, purposeful animation.
- Responsive desktop and mobile layouts.

Avoid:

- Generic chatbot layouts.
- Excessive gradients or glowing effects.
- Decorative elements that distract from reasoning.
- Excessive cards and unnecessary dashboard metrics.
- Large amounts of empty space.
- Copyrighted character portraits or franchise artwork.

Application title:

Tribunal

Subtitle:

One case. Seven perspectives. Your judgment.

## Part D — User Experience

### D1. Header

Display:

- Tribunal title and subtitle.
- Current execution mode.
- Case selection or current case identifier.
- Access to previous runs.

Mock mode must be clearly visible.

Do not imply that mock outputs are genuine AI judgments.

### D2. Charge Sheet

Load the official case from the backend.

Display:

- Case title and identifier.
- Defendant and deceased.
- Act under consideration.
- Central question.
- Agreed factual record.
- Open questions.
- Evidence restrictions.

Provide an intuitive way to expand or collapse
long sections.

Allow the user to review and edit the charge sheet
before submitting it.

Preserve the existing validated API schema.

Submit the actual edited charge sheet to the backend.

Do not silently replace edited content with the
original case.

Provide a reset-to-original action.

Display validation errors clearly.

### D3. Execution Controls

Provide a primary action:

Convene the Tribunal

During execution:

- Disable duplicate submissions.
- Show a clear loading state.
- Explain the advocate and judge stages.
- Keep the interface responsive.
- Handle request failures gracefully.

The existing backend returns a completed run response.

Do not fabricate individual agent progress, token
streaming or intermediate completion events.

### D4. Advocate Arguments

Display four advocate cards.

Group them by side:

Defense:
- Jon Snow
- Tyrion Lannister

Prosecution:
- Daenerys Targaryen
- Grey Worm

Each successful advocate must display:

- Position.
- Exactly three argument points.
- Referenced fact IDs.
- Strongest opposing point.
- Response to that point.
- Doubt.
- Closing statement.

Make lengthy reasoning expandable.

Use accessible controls and clear labels.

Failed agents must display an explicit failure state.

Do not fabricate missing arguments.

### D5. Evidence Traceability

Make fact references interactive.

Selecting a fact ID must reveal the corresponding
fact from the submitted charge-sheet snapshot.

Use the facts associated with the selected run,
not a potentially modified current charge sheet.

Render user and model-generated content safely.

Do not insert untrusted strings using innerHTML.

### D6. Independent Judges

Display three independent judge panels:

Judge A — Duty & Right (Kant)
Judge B — Harm & Liberty (Mill)
Judge C — Power & Responsibility (Arendt)

On desktop, display the three panels side by side.

On smaller screens, stack them responsively.

Each successful judge panel must display:

- Verdict.
- Main principle.
- Fact-based reasons.
- Strongest objection.
- Response to the objection.
- Doubt that could change the verdict.

Display failed judges as failures, not verdicts.

Do not aggregate, count, rank, vote on or merge
the judicial verdicts.

Do not display a majority verdict or recommend
which judge the user should follow.

Give all three judges equal visual prominence.

### D7. Human Judgment

End the results with:

The final judgment is yours.

Explain that the three judges apply different
philosophical frameworks.

The application must not issue a collective verdict.

A human reflection field may be provided, but it must
not influence or rerun the agents automatically.

If reflection is not persisted, label it accordingly.

### D8. Run History

Use the existing run-history endpoints.

Allow users to:

- View previous runs.
- Identify execution mode and run status.
- Open an individual run.
- Review its original charge-sheet snapshot.
- Inspect its arguments, verdicts and failures.

Do not expose internal database details.

### D9. Failure States

Handle:

- Backend unavailable.
- Missing case assets.
- Invalid charge sheet.
- Network or request failure.
- Failed advocate stage.
- Incomplete judge stage.
- Empty run history.

Preserve successful partial results.

Show that judges were not executed when the advocate
validation barrier failed.

Provide useful recovery instructions.

## Part E — Accessibility and Security

- Use semantic HTML.
- Provide keyboard-accessible controls.
- Provide visible focus indicators.
- Use sufficient text contrast.
- Do not rely on color alone to communicate verdicts.
- Respect reduced-motion preferences.
- Avoid horizontal overflow on mobile.
- Render all untrusted content safely.
- Keep API credentials entirely server-side.
- Do not expose private source files through static routes.
- Serve only the intended frontend directory.

## Part F — Verification

Run all existing automated tests.

Add tests for:

- Safe case identifiers and path resolution.
- Correct execution-mode metadata.
- Prompt instruction hierarchy.
- Removal of identified hindsight information.
- Sanitized error responses.
- Root frontend route.
- CSS and JavaScript static routes.
- Continued availability of API endpoints.
- Private source assets not accessible through HTTP.

Perform a local end-to-end smoke test.

Verify:

1. Application loads at the root URL.
2. Charge sheet loads correctly.
3. A mock run completes successfully.
4. Four advocates are returned.
5. Three separate judges are returned.
6. Run history retrieves the completed run.
7. Existing API functionality remains intact.

If browser automation is available, test:

- Actual frontend interactions.
- Charge-sheet editing and reset.
- Submission and loading states.
- Fact-reference interaction.
- Run-history navigation.
- Desktop and mobile layouts.
- Failure-state rendering.

Do not claim browser or visual verification unless
it was actually performed.

If browser testing is unavailable, provide a manual
verification checklist for the developer.

## Part G — Documentation

Update:

- README.md
- AGENTS.md
- docs/DESIGN.md
- docs/VERIFICATION.md
- docs/AUDIT_TRAIL.md

Document:

- User flow.
- Information hierarchy.
- Design decisions.
- Interaction and feedback.
- Backend corrections.
- Actual tests and results.
- Pre-run Git commit.
- Remaining limitations.
- Manual browser verification steps.

## Constraints

- Do not change the seven-agent architecture.
- Do not add verdict aggregation.
- Do not weaken existing tests.
- Do not modify original course documents.
- Do not publish private course assets.
- Do not expose credentials.
- Do not make live LLM calls.
- Do not deploy.
- Do not commit or push.
- Do not fabricate verification results.

## Definition of Done

- Functional frontend served by FastAPI.
- Complete mock Tribunal workflow accessible through UI.
- Editable and reviewable charge sheet.
- Four advocate panels.
- Three independent judge panels.
- Evidence-reference interaction.
- Run history.
- Clear loading and failure states.
- Responsive and accessible design.
- Backend hardening completed.
- Existing and new automated tests pass.
- Documentation and audit trail updated.

Stop after implementation and verification.

Wait for human review before committing.
