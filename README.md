# Kimi on Lupine

[Kimi-Linear-48B-A3B-Instruct](https://huggingface.co/moonshotai/Kimi-Linear-48B-A3B-Instruct)
(Moonshot AI) served by vLLM as an OpenAI-compatible API on Lupine.

- Endpoint: `https://kimi-linear.numerata.lupine.page/v1`
- Model name: `kimi-linear`
- Auth: `Authorization: Bearer $VLLM_API_KEY` (key lives in `.env`, gitignored)

## Deploy / update

```bash
cp .env.example .env    # first time only: set VLLM_API_KEY (e.g. `openssl rand -hex 32`)
set -a; . ./.env; set +a
lupine deploy -f lupine.yaml --env VLLM_API_KEY="$VLLM_API_KEY" --dry-run   # plan
lupine deploy -f lupine.yaml --env VLLM_API_KEY="$VLLM_API_KEY"
```

Re-running `lupine deploy` is an idempotent upsert. Always pass `--env VLLM_API_KEY`,
or the key is removed from the deployment and the endpoint becomes unauthenticated.

## Use

```bash
curl https://kimi-linear.numerata.lupine.page/v1/chat/completions \
  -H "Authorization: Bearer $VLLM_API_KEY" -H 'Content-Type: application/json' \
  -d '{"model":"kimi-linear","messages":[{"role":"user","content":"Hello"}]}'
```

Any OpenAI SDK works with `base_url=https://kimi-linear.numerata.lupine.page/v1`.

## Manage

```bash
ID=106576fc-8fd2-4757-9499-c3669f7ba674   # `lupine deploy list`
lupine deploy status $ID
lupine deploy logs $ID -f
lupine deploy stop $ID     # release the GPU, keep the record
lupine deploy delete $ID
```

## Why this setup

- **Why not Kimi K2.x / K3 / K3.1 Pro?** They are ~1T–2.8T-parameter MoEs needing
  hundreds of GB to TBs of GPU memory. Lupine gives each replica exactly one GPU
  (max 96 GB), so they can't run. Kimi-Linear (Oct 2025) is the newest Kimi
  model that fits on one GPU.
- **FP8 checkpoint.** The official bf16 weights are 98 GB, too big for one GPU.
  `nm-testing/Kimi-Linear-48B-A3B-Instruct-FP8-DYNAMIC` (llm-compressor FP8, 50 GB)
  leaves room for KV cache on an 80 GB H100. Pinned to a commit.
- **Tokenizer from Moonshot.** The FP8 repo copied an older `tokenizer_config.json`
  that lacks the tool-call special tokens, so the tokenizer and chat template come
  from Moonshot's repo (pinned). vLLM implements the model natively, so the FP8
  repo's `modeling_kimi.py` is not used; its `configuration_kimi.py` is identical
  to Moonshot's.
- **`command` includes `vllm serve`.** In Kubernetes regions (us-east-3) Lupine's
  `command` replaces the image ENTRYPOINT. (Docker-backed regions treat it as CMD
  instead; don't move this spec to a Lambda region without adjusting.)
- **`warming: always`.** The H100 is held continuously (~$2.50/h). scale-to-zero was
  tried first but stalled generation (see Known issue).
- **Cold start.** A fresh replica downloads ~50 GB of weights. Lupine's startup probe
  allows ~10 min and the warming timeout is 20 min.

## Examples

- `examples/curl.sh`: list models, chat, streaming, tool calling, and an auth check (expects 401).
- `examples/chat.py` (`pip install openai`): basic chat, multi-turn, streaming with
  time-to-first-token, a full tool-calling round trip, JSON-schema output, and a ~40k-token
  needle-in-a-haystack long-context test.

```bash
set -a; . ./.env; set +a
./examples/curl.sh
python examples/chat.py
```

## Known issue: scale-to-zero (2026-12-09)

This was first deployed with `warming: scale-to-zero`. Generation then stalled for ~5
minutes at a time: the vLLM engine blocked mid-request while the replica still reported
`ready`. The suspected cause is Lupine parking the GPU after 1s without CUDA traffic, with
the ~72 GB checkpoint not completing before the gateway's 5-minute park timeout.
Switching to `warming: always` fixed it immediately (all examples pass: TTFT ~0.2s,
~180 tokens/s streaming, 40k-token prompt in 1.3s). Revisit scale-to-zero once parking
large-memory replicas is fixed.
