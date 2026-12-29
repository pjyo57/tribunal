# Task 006B — Final deployment configuration

Update render.yaml to preserve the verified live configuration.

TRIBUNAL_VERSION1_MODEL=deepseek/deepseek-v4.1-flash

TRIBUNAL_VERSION2_MODEL_JON_SNOW=deepseek/deepseek-v4.1-flash
TRIBUNAL_VERSION2_MODEL_TYRION_LANNISTER=qwen/qwen3.7-flash
TRIBUNAL_VERSION2_MODEL_DAENERYS_TARGARYEN=google/gemma-4-31b-it
TRIBUNAL_VERSION2_MODEL_GREY_WORM=nvidia/nemotron-3.5-lightning
TRIBUNAL_VERSION2_MODEL_JUDGE_A=openai/gpt-oss-20b
TRIBUNAL_VERSION2_MODEL_JUDGE_B=mistralai/mistral-small-3.2-24b-instruct
TRIBUNAL_VERSION2_MODEL_JUDGE_C=z-ai/glm-5.3-flash

TRIBUNAL_LLM_TIMEOUT=180
TRIBUNAL_LLM_MAX_RETRIES=1
TRIBUNAL_LLM_MAX_CONCURRENCY=1
TRIBUNAL_LLM_TOTAL_TIME_BUDGET=900
TRIBUNAL_LLM_MAX_COMPLETION_TOKENS=8192
TRIBUNAL_API_MAX_CONCURRENT_RUNS=1
TRIBUNAL_API_MAX_QUEUED_RUNS=0

Preserve existing secret declarations and provisioning.

Update deployment configuration tests and documentation.
Review provisioning for safe backup restoration on failure.

Do not modify the deliberation workflow.
Do not read .env, access credentials, upload assets,
make external API calls, deploy, commit or push.
