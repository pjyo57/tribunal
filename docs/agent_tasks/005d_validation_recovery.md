# Task 005D — Bounded validation recovery

## Observed live execution results

Version 1 completed successfully with all seven
participants using DeepSeek V4.1 Flash.

Version 2 encountered:
- Llama: position contained two sentences.
- Mistral: HTTP 429 after bounded retries.
- Qwen: closing contained 122 words instead of 120.
- Nemotron successfully replaced Grey Worm's model.

Latest failed run:
f51cf401-c70a-44d7-82ae-1d008ecb5462

## Requirements

1. Implement a maximum of two correction attempts
   per participant after output validation failure.

2. Use the same assigned model for every correction.
   Never substitute another model or mock response.

3. Provide sanitized validation feedback and request
   a complete corrected JSON response.

4. Apply the same recovery policy to both Tribunal
   versions and to advocates and judges.

5. Preserve strict existing validation requirements.
   Do not silently truncate or rewrite model outputs.

6. Strengthen common prompts:
   - Position: exactly one sentence.
   - Closing: target 80-100 words, maximum 120.
   - Distinguish facts, predictions and assumptions.
   - Do not introduce unsupported factual claims.

7. Preserve participant independence.
   Never expose another advocate's output to an advocate
   or another judge's ruling to a judge.

8. Keep all attempts within existing concurrency,
   provider retry and overall execution time limits.

9. Record correction counts, cumulative token usage,
   latency and cost where available.
   Do not report missing usage as zero.

10. If correction attempts are exhausted, preserve
    the explicit failure and existing stage barriers.

11. Add automated tests covering:
    - Two-sentence position recovery.
    - Overlength closing recovery.
    - Invalid JSON recovery.
    - Judge output recovery.
    - Exhausted correction attempts.
    - Same-model enforcement.
    - Independence and stage barriers.
    - Deadline enforcement.
    - Cumulative observability.

12. Update AGENTS.md, README, DESIGN, VERIFICATION
    and AUDIT_TRAIL documentation.

Do not access the real .env file or API credentials.
Do not make genuine external API calls.
Do not commit, push or deploy.
Keep private course assets untracked.
