# Verdict Scope: actual native results

The receipt met the fixed engineering target on all 330 saved episodes: it preserved the caller, remained repeatable and matched the fresh-native first verdict. Fresh clones and complete in-place restoration provided the same isolation behavior. The receipt did not improve the underlying state-and-output contract. Exact write minimization also tied reverse greedy on the sixteen fixed inspections.

**Validation includes an explicitly post-run correction.** The original frozen checker failed because it required a Boolean where the pinned native Pydantic model serializes a float. Its source and failure remain preserved. A separate checker changed only that predicate, then completed a fresh native replay of every fixed episode, no-op and subset on 29 November 2026. This is an amended validation pass, not an original prospective-validator pass. [AMENDMENTS.md](AMENDMENTS.md) records the correction; [the completed attestation](results/validation-amendment-attestation.json) binds the report and prior failures.

## What was executed

The study used the MIT-licensed Sierra τ-bench revision `14bf0ef52e595922d597a38f32d3e8c0dce3a8f8`. It replayed trial 0 from each archived task/agent file under the pinned runtime: 330 historical episodes, a separate 165-task scripted no-op cohort, and sixteen structurally selected write inspections with 184 exhaustive subsets. There were no new model generations or provider calls. Unlicensed ABC patches were read selectively but neither executed nor redistributed.

The protocol, code, source identities, environment and prepared inputs were fixed before the native run. The scientific input commit is `190ad2e5680f8230fedf162d61b41e2a304806bc`; the 24-file freeze SHA-256 is `0ca0acdb6e25a7aa40b78bdbc39a8f34f7ed2f37a6bf63de576c5bb98925c785`. All original scientific bytes and producer outputs remain unchanged. [PROTOCOL.md](PROTOCOL.md), [SOURCES.md](SOURCES.md) and [EXECUTION.md](EXECUTION.md) separate the prospective design, reading scope and later events.

## Caller isolation and repeatability

Each saved episode had three grading calls per method. These calls are repeated observations of the same episode, not 3,960 independent statistical samples.

| Method | Caller-graph change cases | First-to-later verdict change cases | First-verdict mismatches with fresh native |
| --- | ---: | ---: | ---: |
| Repeated native reuse | 330 / 330 | 129 / 330 | Not a separate comparison |
| Fresh clone | 0 / 330 | 0 / 330 | Reference |
| Complete restore | 0 / 330 | 0 / 330 | 0 / 330 |
| Receipt adapter | 0 / 330 | 0 / 330 | 0 / 330 |

All 330 episode records were complete; none had an integrity failure. The independently checked receipt identities, state/output predicates and strong-control parity met the declared engineering requirements. The strong controls already solve the isolation problem, so this is evidence for an inspectable implementation boundary rather than a new accuracy or cloning result.

“Caller graph changed” includes reference identity. It does not mean that all 330 database values changed. Native grading changed these component values in at least one of the three calls:

| Component | Episodes with changed values |
| --- | ---: |
| Database | 146 / 330 |
| Action records | 306 / 330 |
| Task/goal arguments | 0 / 330 |
| User bookkeeping | 0 / 330 |

The native first-to-later verdict changes were 26/50 GPT-4o airline, 26/50 Claude 3.5 Sonnet airline, 42/115 GPT-4o retail and 35/115 Claude 3.5 Sonnet retail. These are finite-suite reuse observations. They are not reproduced model pass rates: archived task definitions differ from active definitions, some saved traces reach the step limit, and this replay evaluates a captured terminal state rather than recreating the historical agent/user interaction.

The preservation boundary covers the declared reachable mutable environment graph, including task/action argument aliases. Separate authored fixtures exercise outside aliases and mutation isolation of returned receipts. Public component hashes alone do not prove reference preservation. Function closures, module state and tool-class globals remain outside the boundary; the selected source inspection found no mutations of those locations.

## The existing no-op limitation remains

The native first verdict accepted 26 of 165 scripted no-op tasks. The receipt accepted the same 26. All no-op records completed, with no integrity-error exclusion.

This is a reproduction of an existing mechanism under the selected artifact and state/output contract, not a newly discovered benchmark failure. The original ABC work already supplies a required-action-presence patch. This project deliberately preserves the existing one-shot contract and does not claim to have invented that patch or made a passing verdict equivalent to complete policy compliance.

## Exact write witnesses tied the strong greedy control

The sixteen explanation cases were selected by a source-structural rule before state or reward inspection. They contain 54 original write calls in total. Both exact enumeration and reverse-order greedy retained 44 writes; exact enumeration produced a smaller witness in **0 of 16 cases**. No zero-write witness occurred. Every one of the 184 prespecified subsets was retained, including 60 subsets with native error events.

| Choice | Retained original writes across 16 inspections |
| --- | ---: |
| Full saved traces | 54 |
| Reverse greedy | 44 |
| Exact minimum | 44 |

The inspector provides a complete finite subset table and a minimum-count/lexicographic witness. Generic minimization is not a novel contribution. This selected cohort provides no measured advantage over greedy, and no readability, review-time, scalable-search or speedup claim.

A witness reproduces the recorded terminal database state while preserving non-write calls, saved responses and later arguments. An errorful subset can satisfy that declared state-only predicate; its errors remain visible. This is an open-loop reduction of a saved program. It does not establish that an agent could obtain the same information, seek the same confirmations or execute a valid alternative policy without the deleted writes.

## Independent evidence and the failed original check

The completed [amended native report](results/validation-observations.json) has SHA-256 `0d000549fe6c5b80d239ef670027e6ec0118510d12bcf23441b427729a9512de`. It independently reconstructed the licensed raw source inputs, checked all source identities and replayed all 330 episodes, 165 no-ops, sixteen explanation cases and 184 subsets through the native tool/grader bodies. It imports no producer functions. Restore results are checked against an equivalent fresh isolated native oracle while observing the original caller unchanged; the alias-specific fixtures remain separate evidence.

The original checker failed before fresh native replay on its exact-Boolean type expectation. The sealed addon requires exact float 0.0 or 1.0, rejects other types/values and preserves every other source byte. Its SHA-256 is `5cc9939d57679a0b6fac2138fb609602331b45bcbf93751ec902fefed6eecc86`. A first packaging attempt stopped at the unchanged fileset guard. A later full replay was interrupted without a completed report or observed exit; its cause is not known precisely. Neither attempt contributes a partial result. The complete unchanged recovery ran from 06:49:27 to 10:45:50 UTC on 29 November and exited 0. The original producer was not rerun.

The producer took 14,231.770526334 shared-machine seconds. That includes receipt work and is descriptive, not an isolated timing comparison. No fitting, prompt tuning, paid API or post-result cohort replacement occurred.

## Application and remaining delivery checks

The real-data application now exposes all 330 episodes and sixteen write inspections. A separate website checker compared all 3,960 displayed episode-grade records and all 184 subset/error rows directly with their source records. The 1,895,746-byte application projection is derived from the completed amended validation; no model or native tool executes in the browser.

The application build, projection parity, literal DOM/font contracts, authored same-page retry fixture and Ruff checks pass. [QUALITY.md](QUALITY.md) records local native screenshots, interaction/reflow review, zero automated violations in the captured whole-document scans, unresolved contrast nodes and unperformed manual checks. The reduced-motion caption passed a targeted native recheck bound to the exact script. The reviewed [public repository](https://github.com/Harsh23Kashyap/verdict-scope), [Pages application](https://harsh23kashyap.github.io/verdict-scope/), exact-head CI and all 16 hosted-file comparisons are verified. Native hosted smoke and the first official performance measurement remain pending the owner's Mac unlock. No full technical completion, professor endorsement or outreach send is claimed.
