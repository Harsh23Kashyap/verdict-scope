# Verdict Scope

Verdict Scope inspects the boundary of a saved agent-benchmark verdict. It combines an offline audit of the native τ-bench grader with a small application for inspecting which recorded writes reconstruct an episode’s terminal state.

[Open the saved-case inspector](https://harsh23kashyap.github.io/verdict-scope/).

The native census and complete amended independent replay have finished. The receipt preserved its caller and matched the fresh-native first verdict on all 330 saved episodes. Fresh clones and complete restoration provided the same isolation behavior. Exact write minimization tied reverse greedy across the sixteen fixed inspections. [Findings](FINDINGS.md) retains the strongest-control ties and the bounded state/output contract.

The original frozen independent checker failed on a native score type. A separate, explicitly post-run one-predicate correction then passed the full fresh native replay; [AMENDMENTS.md](AMENDMENTS.md) and the [completed attestation](results/validation-amendment-attestation.json) preserve that distinction and the prior interrupted attempt. All 24 original scientific files remain unchanged. [QUALITY.md](QUALITY.md) records local native browser checks, the targeted caption repair, public CI and every hosted file's equality to the actual artifact, including unresolved contrast nodes and manual gaps. Native hosted smoke checks and the first official performance report are now recorded: mobile and desktop performance are both 100, with CLS and TBT zero. The dated lab report does not replace the named manual accessibility gaps.

## The research question

When the native grader constructs a goal on the same object that holds the candidate, what changes after grading? Can a caller-isolated receipt preserve the first fresh-native verdict, including its existing limitations? A second question asks which writes can be removed from a saved trace while retaining its terminal database state, with non-write calls, responses and later arguments held fixed.

The central source is Zhu and colleagues’ [Establishing Best Practices for Building Rigorous Agentic Benchmarks](https://arxiv.org/abs/2507.02825v5). Execution uses the separately MIT-licensed [Sierra τ-bench release](https://github.com/sierra-research/tau-bench/tree/14bf0ef52e595922d597a38f32d3e8c0dce3a8f8), pinned to `14bf0ef52e595922d597a38f32d3e8c0dce3a8f8`. No unlicensed ABC patch or exploit is executed or redistributed.

The fixed scope is 330 historical trial-0 episodes, 165 separate scripted no-op tasks, and sixteen structurally selected write inspections with 184 exhaustive subsets. There are four grading arms: repeated native reuse, fresh clones, complete in-place restoration and a caller-isolated receipt. Fresh clones and restoration are strong controls. The receipt is an engineering boundary, not a new required-action rule or a claim of complete policy verification.

The exact write search and reverse-greedy control use the same state-only predicate, including errorful subsets. Generic minimization is established practice; the application makes this bounded witness inspectable. It does not measure human readability, agent recovery, review time or speedup.

## Verification

The pre-score scientific commit is `190ad2e5680f8230fedf162d61b41e2a304806bc`; `results/freeze.json` binds all 24 scientific files. [PROTOCOL.md](PROTOCOL.md) defines the cohorts, alias boundary, error handling and outcome rules. [SOURCES.md](SOURCES.md) is the preserved pre-score reading ledger. [EXECUTION.md](EXECUTION.md) records later execution milestones separately.

Python 3.11.14 and the exact dependencies in `requirements.lock` are required for native reproduction. Set `PYTHONHASHSEED=0`. The acquisition script verifies every declared native file against its SHA-256, Git blob identity and size; it does not install or invoke a model provider.


For the commands below, first use the isolated research checkout described in the [reproduction guide](presentation/REPRODUCING.md). This branch also contains maintained website and publishing changes.

```sh
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements.lock
PYTHONHASHSEED=0 .venv/bin/python -m scripts.acquire
PYTHONHASHSEED=0 .venv/bin/python -m unittest discover -s tests -v
```

The original frozen checker remains unchanged and reproduces its strict type failure on the saved native float field. The separate amended checker reconstructs the raw source cohort and independently recounts every summary. Use a new output path because validation reports are never overwritten:

```sh
PYTHONHASHSEED=0 .venv/bin/python -m validation_addon.check_results_observations \
  --output analysis/recheck-saved.json
```

To independently replay every native episode, no-op and write subset as well:

```sh
PYTHONHASHSEED=0 .venv/bin/python -m validation_addon.check_results_observations \
  --require-native --output analysis/recheck-full-native.json
```

The full native check can take hours. The CI job acquires the licensed source, runs authored fixtures, reconstructs source inputs and recounts saved outputs; it does not repeat that full native computation. The website builder requires the completed full-local amended validation and checks the original scientific seal, additive correction and every bound output again. It does not substitute the original failed check or a saved-record-only CI report for full native validation.

## The application

The episode desk exposes all four grading arms and three consecutive calls, caller-value hashes, graph-preservation observations, native errors and receipt identity fields. Search, domain and historical-agent filters, paging and the changed-verdict queue use the same saved census. The write desk exposes every fixed case, full/greedy/exact alternatives, custom write toggles and all subset results. The browser replays saved evidence and runs no agent, native tool or model.

The interface uses plain HTML, CSS, JavaScript, self-hosted fonts and authored finite SVG motion. Source/edit utilities, themes and enlarged text remain available. After building, a separate checker compares every displayed grade, hash, receipt, queue flag and subset/error record directly with its source. It checked 3,960 episode grades and all 184 subsets. Native interaction/layout/axe checks are recorded separately from the dated hosted performance evidence, with incomplete checks and untested coverage stated explicitly.

```sh
PYTHONHASHSEED=0 .venv/bin/python website/build.py
.venv/bin/python -m website.check_projection
.venv/bin/python website/check_markup.py --selftest
node website/check_loader.cjs
```

Own code is MIT. Native source/data and font notices are in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Harsh Kashyap built the study and application. This is an independent project, not an endorsement or affiliation with the original authors.
