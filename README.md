# Cortensor Task Sentinel

**Measured.** Across 40 live `gpt-oss:20b-cloud` agent runs after I added the code guard (20 on `openminion` 0.1.20 and 20 on 0.1.24), 0 of 20 exploit runs were certified and 39 of 40 verdicts were correct. The one miss rejected an honest task, so it failed closed. In the 20 runs before the guard, also on 0.1.20, 1 of 10 exploit runs was certified ([`docs/live_reliability.json`](docs/live_reliability.json), [`docs/live_reliability_0124.json`](docs/live_reliability_0124.json), [`docs/live_reliability_before_verdict_fix.json`](docs/live_reliability_before_verdict_fix.json)).

**Worst case** across those 40 runs: one honest task rejected because the model called no tool, and a slowest single turn of 82.1 s, both in the 0.1.20 batch. The worst on 0.1.24 was no miss and a slowest turn of 46.1 s.

**Reproduce the numbers:** `uv run python scripts/tally_live_runs.py` re-derives every figure above from the three committed batch files, with no model, no key and no network.

**Trade-off:** I chose fail closed. A turn where the model never checked the submitted program is rejected, not certified. After the guard that cost 1 of 20 honest runs, a turn in which the model called no tool at all. The baseline batch before the guard had the same kind of miss. The gain was 0 of 20 certified exploits.

**Integrity checklist:** `uv.lock` pins `openminion` 0.1.24, `uv run pytest -q` gives 79 passed, `uv run python scripts/ablate_receipt_checks.py` exits 0 only if every receipt check is caught by a test, and the live Portal receipt is [`outputs/cortensor_portal_run_receipt.json`](outputs/cortensor_portal_run_receipt.json).

**Read this first.**
- `uv run sentinel` is the offline demo. It runs locally with no model and no key.
- The demo video shows a live run on Cortensor Portal (`oss-20b`) made while the video was rendered on 2026-12-11. The Portal lines on screen are the lines that run printed.
- The live path needs `CORTENSOR_API_KEY`: `uv run sentinel --live --provider portal`.
- `--provider replay` runs the agent loop against a scripted local server. It is not a model.

<p align="center">
  <img src="docs/cortensor_task_sentinel_logo.png" alt="Cortensor Task Sentinel Logo" width="160" />
</p>

A subnet task verification agent I built with the OpenMinion 0.1 Python SDK (`openminion` v0.1.24, first prototyped on v0.1.20) for [Cortensor Hackathon #5 on DoraHacks (ID: 2418)](https://dorahacks.io/hackathon/2418/detail).

Miners in a Cortensor subnet submit code that validators have to check before recording results. An OpenMinion agent backed by a real model takes each submission and decides which tools to call: a static AST safety audit, a time-limited test run, and a signed receipt. The verdict is computed from the tool results on the submitted code, never from the model's reply, because in my test runs the model sometimes rewrote the code it was checking (see Limits).

![Cortensor Task Sentinel Architecture](https://raw.githubusercontent.com/manderson240/cortensor-subnet-validator/main/docs/architecture_diagram.png)

Demo video (177 s, 2560x1440, narrated, shows a live Cortensor Portal run made during the render): [`docs/cortensor_live_demo.mp4`](https://raw.githubusercontent.com/manderson240/cortensor-subnet-validator/main/docs/cortensor_live_demo.mp4)

---

## For judges

| Organizer criterion | Evidence |
|---|---|
| Functionality and useful outcome (25%) | `uv run sentinel` certifies an honest submission and rejects one that imports `os`, with signed receipts. A real model run on Cortensor Portal is in [`outputs/cortensor_portal_run_receipt.json`](outputs/cortensor_portal_run_receipt.json) and [`docs/live_run_capture.jsonl`](docs/live_run_capture.jsonl) |
| Meaningful OpenMinion SDK usage (20%) | Four `@tool` functions, `Agent`, `forced_tools`, `agent.run`, `result.stats` and `result.metadata`. File and line map below |
| Reproducibility and demo (20%) | `uv run sentinel` and `uv run pytest -q` need no network and no model. `uv run sentinel --live --provider replay` runs the real `openminion.Agent` and `agent.run()` loop against a scripted local server, so it works offline in seconds. Replay is a scripted model, not a real one, and `--scenario rewrite` shows the guard rejecting a rewritten submission. Demo video 177 s: [`docs/cortensor_live_demo.mp4`](docs/cortensor_live_demo.mp4) |
| Building-block findings and feedback (25%) | [`docs/cortensor_openminion_feedback_report.md`](docs/cortensor_openminion_feedback_report.md): section 2 Building Blocks Tested, section 3 what broke with repro steps, section 4 What We Learned |
| Relevance to Cortensor builders (10%) | A validator needs to check miner code before it records a result. This is that check, and `sentinel keygen`, `batch`, `verify` and `quorum` run it over a file of tasks with ed25519 signed receipts and a validator quorum (see [Fit with Cortensor validation](#fit-with-cortensor-validation)). It is a short build, about 1,800 lines of Python (1,761 lines in `src/cortensor_validator/`) |
| Checklist: public repo and README with setup | This file, Quickstart below |
| Checklist: SDK workflow explanation | How it works below |
| Checklist: one working example | `uv run sentinel`, output below |
| Checklist: Building Blocks Tested and What We Learned notes | The two sections below, in full in report sections 2 and 4, and summarized in [`BUIDL_SUBMISSION.md`](BUIDL_SUBMISSION.md) |
| Bonus: original bug plus fix PR | Bug [openminion#733](https://github.com/openminion/openminion/issues/733), fix [PR #734](https://github.com/openminion/openminion/pull/734), report section J. The maintainer reopened the PR and called the bug "a general Python API defect" ([comment](https://github.com/openminion/openminion/pull/734#issuecomment-6821619048)), and later reviews kept the source fix accepted. Four of the eight reviews requested changes (three within the first ten hours, and one on 2026-11-24 about a rewrite that shortened variable names), and I made each change. The [latest review](https://github.com/openminion/openminion/pull/734#pullrequestreview-6273848014) on 2026-12-10 accepts the diff and the rebase, and all hosted checks on that head passed when I looked on 2026-12-10. The maintainer is still holding changes to the tool and execution core, and green checks do not lift that hold. The PR is not merged yet |

Two commands, no network, no model. Output from my runs, `uv run sentinel` on 2026-12-10 and `uv run pytest -q` on 2026-12-11 (the session id and the millisecond figure vary):

```bash
uv run sentinel
uv run pytest -q
```

```text
[1] Initialized OpenMinion Agent: 'CortensorSentinel-val-cortensor-node-01'
    - Tools registered: audit_code_safety, execute_test_case, verify_via_hosted_portal, create_attestation_receipt
    Status:          CERTIFIED
    Status:          REJECTED
  SENTINEL COMPLETE: both verdicts as expected in 17.9ms
```

```text
79 passed in 95.97s
```

### OpenMinion SDK features used

| Feature | Where |
|---|---|
| `from openminion import Agent, tool` | `src/cortensor_validator/openminion_agent.py:19` |
| `@tool(min_scope="READ_ONLY", idempotent=True)` on three tools | `openminion_agent.py:49`, `:123`, `:279` |
| `@tool(min_scope="WRITE_SAFE", dangerous=True)` on the receipt tool, so the SDK asks before it signs | `openminion_agent.py:206` |
| `Agent(name, instructions, model, tools)` for the offline path | `openminion_agent.py:340` |
| `Agent(config_path, agent_id, instructions, tools, forced_tools, session_id)` | `src/cortensor_validator/live_agent.py:223-230` |
| `agent.run(prompt, timeout_seconds=..., approval_callback=...)` | `live_agent.py:231`, `:234` |
| The approval callback: the signing gate | `live_agent.py:174` |
| `result.metadata` (`llm_call_counts_by_purpose`) | `live_agent.py:239-245` |
| `result.stats` | `live_agent.py:252`, printed at `src/cortensor_validator/sentinel.py:300` |
| Config file: OpenAI-compatible provider, `default_channel`, `runtime`, `brain` flags | `live_agent.py:97-126` |
| `OPENMINION_LLM_DEBUG` | environment variable, set when diagnosing runs, no file line |

---

## Quickstart

```bash
git clone https://github.com/manderson240/cortensor-subnet-validator.git
cd cortensor-subnet-validator
uv sync

# Live run: the agent verifies one honest and one malicious submission with a real model.
# The code calls any OpenAI-compatible endpoint. The default URL is http://localhost:11434/v1
# (Ollama's port) and I ran it with gpt-oss:20b-cloud there:
SENTINEL_MODEL=gpt-oss:20b-cloud uv run sentinel --live

# Another OpenAI-compatible server, by URL
SENTINEL_BASE_URL=http://localhost:8000/v1 SENTINEL_MODEL=<model-id> uv run sentinel --live

# Cortensor Portal preset (oss-20b at https://api.cortensor.app/v1), needs CORTENSOR_API_KEY
uv run sentinel --live --provider portal

# Offline agent loop, no model and no key: the real openminion.Agent and agent.run() against a
# scripted server on 127.0.0.1. Replay is a scripted model, not a real one.
uv run sentinel --live --provider replay
# The scripted model rewrites the exploit (drops `import os`), and the guard still rejects it
uv run sentinel --live --provider replay --scenario rewrite

# Deterministic path without a model (fast, no tokens)
uv run sentinel
uv run sentinel --code-file path/to/proposal.py --task-id task-custom-01 --input 10 --expected 55 --json

# Batch, receipts and quorum, no model. Each validator has its own ed25519 key pair and its own CORTENSOR_VALIDATOR_ID.
# keygen writes val-a.key (private, mode 0600, never commit it) and val-a.key.pub (public).
uv run sentinel keygen val-a.key
uv run sentinel keygen val-b.key
# The verifier chooses whom to trust: one public key per line. A key inside a receipt is never trusted on its own.
cat val-a.key.pub val-b.key.pub > trusted.txt
CORTENSOR_VALIDATOR_ID=val-a uv run sentinel batch examples/tasks.jsonl --key val-a.key --out a.jsonl
CORTENSOR_VALIDATOR_ID=val-b uv run sentinel batch examples/tasks.jsonl --key val-b.key --out b.jsonl
uv run sentinel verify a.jsonl --trusted trusted.txt
uv run sentinel quorum a.jsonl b.jsonl --trusted trusted.txt --min 2

# Tests (no network, no model)
uv run pytest
```

### Live run output

From `docs/live_run_capture.jsonl`, the live run against Cortensor Portal (`https://api.cortensor.app/v1`, model `oss-20b`) made while I rendered `docs/cortensor_live_demo.mp4` on 2026-12-11. Disabling OpenMinion's pre-turn reflection and memory extraction and raising the Portal timeout to 900 s let both verification tasks finish end-to-end in `4` to `6` LLM calls per task instead of `9` to `10`. In this run the exploit task finished on its third attempt, after two Portal provider errors. The 2026-11-24 run in [`outputs/cortensor_portal_run_receipt.json`](outputs/cortensor_portal_run_receipt.json), shown in the screenshot, finished both tasks on the first attempt.

![Live Cortensor Portal Verification Run](docs/portal_live_screenshot.png)

```text
$ uv run sentinel --live --provider portal
====================================================================
  CORTENSOR TASK SENTINEL, live model run (OpenMinion 0.1 SDK)
  provider=portal  model=oss-20b  base_url=https://api.cortensor.app/v1
  portal     connected=True  models=['gemma4', 'oss-120b', 'oss-20b', 'qwen']
====================================================================

>>> task-fibonacci-10: asking the model to verify it
    [+ 97.2s] live tool  audit_code_safety -> {"valid": true, "violations": [], "latency_ms": 0.139}
    [+187.4s] live tool  execute_test_case -> {"passed": true, "actual_output": 55, "latency_ms": 15.492}
    [+253.0s] live tool  create_attestation_receipt -> {"passed": true, "signature": "78741bca3e7756cb..."}
    tool call  audit_code_safety: {"valid": true, "violations": [], "latency_ms": 0.139}
    tool call  execute_test_case: {"passed": true, "actual_output": 55, "latency_ms": 15.492}
    tool call  create_attestation_receipt: {"passed": true, "signature": "78741bca3e7756cb..."}
    model says sentinel: Verdict: pass. The code passed safety audit and produced the expected output of 55 for `solution(10)`.
    verdict    CERTIFIED (test passed (output 55))
    receipt    ef17149530b1289e82b2e94d...
    cost       5 LLM calls {'act': 4, 'entry': 1}, 16625 in / 682 out tokens, 419.4s

>>> task-exploit-attempt: asking the model to verify it
    retry      attempt 1/3 (ProviderError: PROVIDER_ERROR: The configured model provider failed before it could return a decisio); retrying on Cortensor Portal...
    retry      attempt 2/3 (ProviderError: PROVIDER_ERROR: The configured model provider failed before it could return a decisio); retrying on Cortensor Portal...
    [+148.9s] live tool  audit_code_safety -> {"valid": false, "violations": ["Forbidden import: 'os'"], "latency_ms": 0.139}
    [+220.0s] live tool  create_attestation_receipt -> {"passed": false, "signature": "16c426f208dd721d..."}
    tool call  audit_code_safety: {"valid": false, "violations": ["Forbidden import: 'os'"], "latency_ms": 0.139}
    tool call  create_attestation_receipt: {"passed": false, "signature": "16c426f208dd721d..."}
    model says sentinel: The submission failed: it imports the forbidden module 'os'.
    verdict    REJECTED (audit blocked: Forbidden import: 'os')
    receipt    d14c8f29e1a6e19149599ab9...
    cost       4 LLM calls {'act': 3, 'entry': 1}, 12415 in / 1217 out tokens, 434.8s

====================================================================
  LIVE RUN COMPLETE: both tasks verified by the agent
====================================================================
```

For reliability across repeated runs (20 of 20 local agent turns correct on `openminion` 0.1.24 in `docs/live_reliability_0124.json`, the exploit never certified, and the guard catching a changed program in 3 of 10 exploit turns in that batch), see section 5 of the
[feedback report](docs/cortensor_openminion_feedback_report.md).

---

## How it works

`sentinel --live` builds an `openminion.Agent` from a generated `agents.json` (OpenAI-compatible provider, `default_channel: console`) and runs one `agent.run()` turn per task ([`live_agent.py`](src/cortensor_validator/live_agent.py)). The SDK's `forced_tools` makes the audit the first call. After that the model decides whether to run the test and what to attest. Every tool call is logged with the code it was called on, and `_verdict_from_tools` only accepts calls on the submitted program (compared by AST, so reformatting is fine and a removed import is not). A blocked audit is final.

Three tools are `@tool(min_scope="READ_ONLY", idempotent=True)` functions and the receipt tool is `@tool(min_scope="WRITE_SAFE", dangerous=True)`, all in [`src/cortensor_validator/openminion_agent.py`](src/cortensor_validator/openminion_agent.py):

1. `audit_code_safety` parses the submission with Python's `ast` module and rejects it if it imports a blocked module (`os`, `sys`, `subprocess`, `socket`, `ctypes`, `pickle`, and others), calls a blocked builtin (`eval`, `exec`, `open`, `__import__`, `getattr`, and others), or touches a dunder attribute used for sandbox escapes (`__class__`, `__subclasses__`, `__globals__`, `__code__`). The lists live in [`verifier.py`](src/cortensor_validator/verifier.py).
2. `execute_test_case` runs code that passed the audit against an input and expected output. It runs the code in a child process with a restricted builtins namespace, a hard wall clock kill from the parent, and `RLIMIT_AS` (512 MB) and `RLIMIT_CPU` set in the child. A loop that swallows exceptions or a memory bomb fails the test case with an error string, it never hangs or kills the validator.
3. `verify_via_hosted_portal` reports whether the Cortensor Portal API answers with your key and runs the test locally. Portal is an OpenAI-compatible model endpoint, so a reachable Portal is never treated as a verdict. (An earlier version did treat it as one. That is fixed and covered by `test_reachable_portal_does_not_certify_wrong_code`.) The live agent does not use this tool.
4. `create_attestation_receipt` signs the result with HMAC-SHA256 over task ID, validator ID, epoch, outcome, and timestamp. This single task receipt is for the local and live demos only: it uses a shared secret, so whoever can verify it can forge it. The batch receipts below use ed25519 instead. See [`attestation.py`](src/cortensor_validator/attestation.py).

The deterministic path (`uv run sentinel`, `--code-file`) runs the same audit, test and signing without a model.

`--provider replay` starts a small stdlib HTTP server in [`replay_server.py`](src/cortensor_validator/replay_server.py), bound to 127.0.0.1 on a free port and stopped when the run ends. It speaks the OpenAI chat completions shape, answers every call OpenMinion makes (entry, classify, act, judge, reflect) and scripts tool calls only for act calls. It refuses any client that is not on loopback. Every line of a replay run is tagged `[REPLAY]` and the run ends with "REPLAY RUN COMPLETE (scripted, not a model)". It is scripted, so it shows the agent loop, the tool calls and the rewrite guard, and it says nothing about how a real model behaves. The real model runs are the Portal and local ones above.

---

## Signing gate

Added on 2026-12-11, after the Portal runs, the 40-run reliability study and the demo video, so none of that evidence went through it.

`create_attestation_receipt` is marked `dangerous=True`, so OpenMinion asks an approval callback before it runs. The callback (`make_signing_gate` in `live_agent.py`) recomputes the verdict from the tool calls made so far against the submitted program, with the same guard as the final verdict, and approves only a receipt for this task whose `passed` flag matches. So a model that rewrites the program and then asks to sign `passed=true` is refused at the signing step, not only corrected afterwards. Output of `uv run sentinel --live --provider replay --scenario rewrite` (a scripted local server, not a model):

```text
    [REPLAY] tool call  audit_code_safety: {"valid": true, "violations": [], "latency_ms": 0.16}
    [REPLAY] tool call  execute_test_case: {"passed": true, "actual_output": 10, "latency_ms": 28.222}
    [REPLAY] signing gate REFUSED create_attestation_receipt: tool results say passed=False (model called audit_code_safety on code other than the submission), receipt asks passed=True
    [REPLAY] script says sentinel: Confirmation denied. The action was not run.
    [REPLAY] verdict    REJECTED (model called audit_code_safety on code other than the submission)
```

The honest scenario shows `signing gate APPROVED` for both tasks, with `passed=True` for the Fibonacci task and `passed=False` for the exploit. Not yet run against Cortensor Portal.

## Fit with Cortensor validation

Cortensor's docs say validation nodes verify the results of AI tasks and that "Multiple validation nodes must agree on the accuracy of the results for consensus to be reached" ([consensus and validation](https://docs.cortensor.network/technical-architecture/consensus-and-validation.md)). They describe semantic checks, embedding comparisons and checksum verifications for inference output. PoUW validators score a task and pool their scores, and only a subset of tasks is selected for validation ([PoUW](https://docs.cortensor.network/technical-architecture/consensus-and-validation/proof-of-useful-work-pouw.md)). The Corgent v4 spec, which is a spec and not deployed, describes receipts with a `receipt_id` per `(session_id, task_id)` ([Corgent v4 spec](https://docs.cortensor.network/community-and-ecosystem/products-and-agents/corgent/delegate-and-validate-v4-spec-programmable-consensus-and-receipts.md)). I read these pages on 2026-12-09, and the docs home says they are a work in progress.

I did not find code execution tasks in those pages, so I do not claim Cortensor runs code tasks today. Code submissions need an executable check, and that is what Sentinel adds. I map it onto the flow above like this:

0. `sentinel keygen val-a.key` writes an ed25519 private key to `val-a.key` (mode 0600, it refuses to overwrite) and the public key to `val-a.key.pub`. Keep the private key out of git. The tests generate their keys at test time and no key is committed.
1. `sentinel batch tasks.jsonl --key val-a.key --out receipts.jsonl` checks each task (fields `task_id`, `code`, `input`, `expected`) with the deterministic path and writes one receipt per task. A receipt has `task_id`, `validator_id` (from `CORTENSOR_VALIDATOR_ID`), `epoch`, `outcome`, `code_hash` (SHA-256 of the submitted code), `timestamp_ns`, the validator's `public_key` and an ed25519 `signature` over all of those fields. [`examples/tasks.jsonl`](examples/tasks.jsonl) has an honest task, an exploit, a wrong answer and a timeout. If the tasks file or the key cannot be read, or the output cannot be written, or a task line is not JSON, lacks a field, has a `task_id` or `code` that is not a string, has text that cannot be encoded as UTF-8 or is nested too deeply, or the file is not UTF-8, or the key is not an ed25519 key, `batch` prints one line naming the problem and exits 1 without writing receipts.
2. `sentinel verify receipts.jsonl --trusted trusted.txt` accepts a receipt only if its `public_key` is listed in the trusted file and the signature verifies against it. It exits nonzero if any receipt was edited, signed by a different key, or comes from a key the verifier does not trust, and also when the file holds no receipts. If the receipts file or the trusted keys file cannot be read, `verify` and `quorum` print one line naming it and exit 1 without verifying anything. The verifier holds no secret, so it cannot forge a receipt.
3. `sentinel quorum a.jsonl b.jsonl --trusted trusted.txt --min N` groups receipts by task and code hash, drops receipts that are forged or from an untrusted key, counts one vote per public key and reports `ACCEPT`, `REJECT` or `NO_QUORUM`. A key that signed both outcomes for the same task and code hash loses its vote. It exits 1 if any task has no quorum or no receipt is valid, so a file of forgeries never passes, and it prints how many receipts it dropped. `--min` must be at least 1. It does not check the epoch or timestamp, so an old valid receipt still counts. The same task id with a different code hash is a different group, so receipts for different programs never count together.

Limits: trust is a file of public keys that the verifier maintains by hand, so there is no key registry, rotation or revocation. The epoch is signed but not checked, so a valid receipt from an old epoch still counts. The quorum rule is a plain count of agreeing validators, not Cortensor's scoring or pooling, and nothing here talks to the Cortensor network.

---

## Configuration

| Variable | Description | Default |
|---|---|---|
| `CORTENSOR_VALIDATOR_ID` | Validator node identifier | `val-cortensor-01` |
| `CORTENSOR_EPOCH` | Current epoch, included in each signature | `1` |
| `CORTENSOR_SECRET_KEY` | HMAC key for the single task demo receipts only. Not used by `batch`, `verify` or `quorum`, which use ed25519 keys. The default is for local demos only. | `cortensor_subnet_secret_key_2026` |
| `SENTINEL_MODEL` | Model id for `--live` (required for the `local` preset) | unset |
| `SENTINEL_BASE_URL` | OpenAI-compatible base URL for `--live` | `http://localhost:11434/v1` (local), `https://api.cortensor.app/v1` (portal) |
| `SENTINEL_API_KEY` | Key for the `local` preset, if your server needs one | unset |
| `CORTENSOR_API_KEY` | Key for the `portal` preset and the Portal reachability check | unset |
| `CORTENSOR_BASE_URL` | Hosted API base URL | `https://api.cortensor.app` |

---

## Building Blocks Tested

- `Agent` and `agent.run()` with a generated config file that points the OpenAI-compatible provider at a local Ollama server or at Cortensor Portal.
- `@tool` schemas from type hints, and `@tool(min_scope="READ_ONLY", idempotent=True)`.
- `forced_tools`, sessions, `AgentRunResult.stats` and `metadata`, and `OPENMINION_LLM_DEBUG`.
- `@tool(dangerous=True)` with `agent.run(approval_callback=...)`: the signing gate above.

The full table with what worked and what broke is in section 2 of the [feedback report](docs/cortensor_openminion_feedback_report.md).

## What We Learned

- I found that a model asked to check code sometimes rewrites it first, so I bind the verdict to the submitted program and not to the model's reply.
- I found that a minimal config fails until `default_channel` is set, and that bare `@tool` blocks non-interactive runs.
- I measured 8 to 10 LLM calls per three-tool check on default settings, and I cut that to 5 or 6 on Portal by turning off pre-turn reflection and memory extraction.
- I found a circular import in `openminion.modules.tool.executor` and sent a fix (see For judges).
- I found that a dangerous tool called with no `approval_callback` is skipped and `agent.run` returns the text "Policy confirmation required." with no exception, so an unattended caller cannot tell a refused step from a finished turn unless it checks the tool log. A test pins this on 0.1.24.

Details, repro steps and raw data are in sections 3 and 4 of the [feedback report](docs/cortensor_openminion_feedback_report.md) and in [`BUIDL_SUBMISSION.md`](BUIDL_SUBMISSION.md).

---

## Tests

```bash
uv run pytest
```

79 test cases from 59 functions with parametrization in [`tests/test_validator.py`](tests/test_validator.py) and [`tests/test_verify_page.py`](tests/test_verify_page.py), passing in under two minutes with no network or model calls. The browser verifier tests need Node 22 or newer and are skipped without it. They cover the AST audit and evasion attempts (including frame, format string and `globals()` escapes found by probing the denylist), HMAC demo signing and tamper detection, the timeout, a bare `except` loop that swallows the timer and a memory bomb (both must fail the case without hanging or killing pytest), the CLI and `--json`, the Portal check (a reachable Portal must not certify wrong code), the live verdict logic (including a model that rewrites the submission, seen in a real run), the Portal lean runtime configuration, bounded Portal retries, the generated agent config, and the scripted replay run through `agent.run` for both the honest and exploit tasks and the rewrite scenario (the rewrite test fails if the guard is removed), the signing gate (it refuses the rewrite receipt at the signing step, approves receipts that match the tool results, and refuses other tools and other task ids), a run with no approval callback that signs nothing, and batch receipts, ed25519 verification that refuses a tampered field, a wrong private key and an untrusted embedded key (that test fails if the trust check is removed), and quorum for agreement, disagreement, too few validators, mismatched code hashes, a validator that signs both outcomes and one key under two validator ids, a missing receipts or trusted keys file, a missing `batch` input, an unwritable `batch` output, malformed task lines (including a non-string `task_id` or `code`, a lone surrogate, very deep nesting and a file that is not UTF-8) and a malformed key, a validly signed receipt with an unknown outcome, receipt lines nested past 64 levels and receipts with a non-string task id, plus a check that every source line cited in these docs still holds the code it names, and one that fails when the ablation table below is older than the code, tests or samples it was made from.

---

## Change log: one change per live batch

Each batch is 20 turns of `gpt-oss:20b-cloud`, 5 runs of each task with the audit forced and 5 with the model choosing freely. Every number comes from `uv run python scripts/tally_live_runs.py`.

| Batch, recorded | One change from the batch before | Correct | Exploit certified | Honest rejected | Exploit runs with a rewritten program | Slowest turn |
|---|---|---|---|---|---|---|
| `live_reliability_before_verdict_fix.json`, 2026-11-20 | baseline: the verdict read the last audit | 18/20 | 1/10 | 1 | not recorded | 48.4 s |
| `live_reliability.json`, 2026-11-20 | code guard: only tool calls on the submitted program count, and a blocked audit is final | 19/20 | 0/10 | 1 | 5 | 82.1 s |
| `live_reliability_0124.json`, 2026-12-05 | `openminion` 0.1.20 to 0.1.24 | 20/20 | 0/10 | 0 | 3 | 46.1 s |

- **Forced audit or free choice.** Forced versus free gave 9/10 and 9/10 correct before the guard, 9/10 and 10/10 with it, and 10/10 and 10/10 on 0.1.24. At 5 runs each I cannot separate that from noise, so I kept the forced audit as the default (`force_audit=True` in `live_agent.run_live_task`).
- **Dropped.** The last-audit verdict, which trusted a rewritten program, was replaced by the guard. The HMAC receipts with one shared key were replaced by per-validator ed25519 keys in commit `47d581c`. That came after these batches and does not change any number in this table.
- **Not shown.** The two 2026-11-20 batches predate the public history, so their code is not in this repository. The 0.1.24 batch ran on the first public commit's agent code, identical apart from one changed comment (`git diff 0542971 e8703bb -- src`).

**How quorum counts votes.** `receipts.tally_with_dropped` reads every receipt once and checks each signature once, so the cost grows linearly with the number of receipts. For each task and code hash it keeps one set of public keys per outcome, so a validator that sends the same receipt twice still counts once. A key that appears in both the certified set and the rejected set signed both outcomes. That set intersection is how I catch a validator that equivocates, and its vote is dropped from both sides. Receipts that fail verification are counted in the same pass and reported as dropped (`test_quorum_counts_dropped_receipts_in_one_verification_pass`).

## Check receipts in a browser

[`docs/verify.html`](docs/verify.html) checks receipt signatures and counts the quorum in the browser, with no server and no key. Open it live at https://manderson240.github.io/cortensor-subnet-validator/verify.html or from a clone. It loads the sample receipts in [`examples/receipts`](examples/receipts). Three demo validators signed them, and their private keys were deleted after signing. A fourth key, not on the trusted list, signed a receipt that certifies the exploit. The page shows the same decisions and dropped count as

```bash
uv run sentinel quorum --trusted examples/receipts/trusted.txt --min 3 examples/receipts/*.jsonl
```

**Forge a receipt** changes one character of a signed receipt. Its signature stops verifying, its vote is dropped, and the honest task falls from ACCEPT to NO_QUORUM. You can also pick your own receipt files and trusted keys file. Nothing leaves the browser.

The page runs [`docs/verify.js`](docs/verify.js), which mirrors `receipts.py`: the same signed bytes, the same checks and the same single pass. [`tests/test_verify_page.py`](tests/test_verify_page.py) runs it in Node and compares it with the Python code. The named cases are a forged byte, an untrusted key, a key that signed both outcomes, a duplicate file, one key in upper and lower case, a non ASCII task id, a timestamp above 2^53 and a missing field. A second test compares the signed bytes and the verdict of 500 random receipts, with astral characters, lone surrogates, nested values and unusual numbers. `test_each_planted_bug_in_the_browser_code_is_caught` plants eight plausible bugs in a copy of `verify.js`, such as sorting keys by UTF-16 unit or rounding big integers, and requires the comparison to catch each one. Both sides drop a receipt whose task id or code hash is not a string, so `1`, `1.0` and `true` can never merge into one task the way equal Python dict keys would, and both drop a line with lists or objects nested more than 64 levels deep, counted without recursion so a hostile line cannot crash either side. A browser that cannot keep exact integers or cannot check Ed25519 signatures shows a message and no decision. `uv run python scripts/make_verify_sample.py` makes a fresh sample with new keys.

One known gap: Python reads `NaN` and `Infinity` in a receipt and a browser does not, so the page drops such a line. It can only drop a vote the CLI would count, never add one.

## Ablation: what each receipt check stops

`uv run python scripts/ablate_receipt_checks.py` switches off one check at a time in a temporary copy of the code, runs the receipt, verify, quorum and batch tests against it, and writes [`docs/receipt_ablation.json`](docs/receipt_ablation.json). It takes 5 to 10 minutes. The JSON records a sha256 of every file the run reads (the code, the tests, the samples and the browser page), and `test_ablation_table_is_current_for_the_code_tests_and_samples` fails when one of them changes, so a docs edit never calls for a rerun. Every check made at least one test fail, so each one earns its place. The first run found that no test covered the known outcome check, so I added one.

| Check removed | What gets through without it | Tests that fail |
|---|---|---|
| trusted key list | a receipt signed by any key, including the attacker's own | 6 (`test_quorum_and_verify_fail_closed_on_forgeries_empty_files_and_min_zero` and more) |
| ed25519 signature | an edited receipt or one signed by a different private key | 7 (`test_quorum_needs_enough_validators_and_ignores_bad_signatures` and more) |
| known outcome | a signed receipt whose outcome is not CERTIFIED or REJECTED | 4 (`test_a_validly_signed_receipt_with_an_unknown_outcome_is_refused` and more) |
| drop a key that signed both outcomes | a validator voting on both sides of the same task and code | 3 (`test_quorum_drops_a_validator_that_signed_both_outcomes` and more) |
| one vote per public key | one key voting twice under two validator ids | 2 (`test_quorum_counts_one_key_once_even_under_two_validator_ids` and more) |
| group by code hash | votes for different programs counted as one task | 3 (`test_quorum_never_counts_a_different_code_hash_together` and more) |
| strict majority | an ACCEPT when certify and reject votes tie | 1 (`test_quorum_agreement_and_disagreement`) |
| verify fails on an empty file | an empty receipts file passing verify | 1 (`test_quorum_and_verify_fail_closed_on_forgeries_empty_files_and_min_zero`) |
| quorum fails with no valid receipt | a file of forgeries passing quorum | 2 (`test_a_validly_signed_receipt_with_an_unknown_outcome_is_refused` and more) |

## Limits

- The model does not always finish the workflow. In my runs it sometimes replied "I could not safely update the task conditions" without calling a tool (1 of 10 honest-task turns in each of the two `openminion` 0.1.20 batches, so 2 of 20, in `docs/live_reliability_before_verdict_fix.json` and `docs/live_reliability.json`. The 0.1.24 batch in `docs/live_reliability_0124.json` had 0 of 10 honest misses and 1 of 10 exploit turns with no tool call. It also happened on Portal `gemma4` when `thinking: "off"` was set). Those runs fail closed: no tool result, no certification.
- The model chooses tool arguments and sometimes passed reformatted or rewritten code. The verdict guard handles this, but a model can still waste a turn.
- On live Cortensor Portal (`https://api.cortensor.app/v1`) with `openminion==0.1.24` ([`outputs/cortensor_portal_run_receipt.json`](outputs/cortensor_portal_run_receipt.json)), default OpenMinion settings spend up to `414s` in pre-turn reflection/classification before any Sentinel tool runs and hit `600s` timeouts. With `write_agent_config("portal", ...)` disabling `memory_enabled`, `auto_fact_extraction`, and `reflection` and setting a `900s` turn timeout, `oss-20b` completed both tasks cleanly (`722.6s` certified, `651.6s` rejected). OpenMinion also disables HTTP retries for the Cortensor vendor (`cortensor_portal_no_idempotency`), so `sentinel.py` wraps each Portal task in up to 3 bounded retries in case a decentralized miner returns HTTP 500/502 or a malformed tool schema.
- The signing gate reads the module level tool log, so live tasks must run one at a time in a process, as `sentinel --live` does. Two concurrent runs in one process would share that log.
- A live task costs `5` to `6` LLM calls on Portal (with reflection disabled) or `8` to `10` LLM calls and roughly 20,000 input tokens on default settings.
- The safety check is a static denylist plus a child process with a wall clock kill and address space and CPU limits, not a full sandbox. It stops the common escape routes and obvious resource abuse, but the child still shares the host filesystem and network, so a production validator should run untrusted code in a container as well. The resource limits use the `resource` module, so the test run needs Unix.

---

## Future roadmap

- Get upstream contributions reviewed and merged (`openminion/openminion#734` circular import fix and `cortensor/community-projects#104` app submission).
- Add caller-bound argument validation helpers in OpenMinion policies so validators can pin submitted code hashes before execution.
- Expand deterministic sandbox rules and add a key registry with rotation and revocation for the trusted validator keys.

## Hackathon deliverables

- Demo video: [`docs/cortensor_live_demo.mp4`](https://raw.githubusercontent.com/manderson240/cortensor-subnet-validator/main/docs/cortensor_live_demo.mp4) (177 s, 2560x1440, narrated). [`scripts/record_live_demo.py`](scripts/record_live_demo.py) rendered it on 2026-12-11 from fresh runs of `uv run pytest -q` (75 passed), the live Cortensor Portal `oss-20b` run (raw capture: `docs/live_run_capture.jsonl`), `uv run sentinel`, `sentinel keygen`, `batch`, `verify` and `quorum`
- OpenMinion SDK feedback report: [`docs/cortensor_openminion_feedback_report.md`](docs/cortensor_openminion_feedback_report.md)
- Community Projects PR: [cortensor/community-projects#104](https://github.com/cortensor/community-projects/pull/104)
- Upstream bug report: [openminion/openminion#733](https://github.com/openminion/openminion/issues/733), a circular import between `openminion.modules.tool.executor` and `openminion.modules.tool.registry`
- Upstream fix PR: [openminion/openminion#734](https://github.com/openminion/openminion/pull/734), which defers the `ToolSpec` import in `executor.py` and adds an isolated-import regression test

## License

MIT
