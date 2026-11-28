# Sources and reading coverage

Intake and authored-fixture stage, 28 November 2026. Released episode inputs have been structurally parsed; no released case has been replayed or graded. The final protocol and implementation will be frozen before those outcomes.

## Papers

- Zhu and colleagues, [Establishing Best Practices for Building Rigorous Agentic Benchmarks, v5](https://arxiv.org/abs/2507.02825v5). The parent research lane read all 39 pages and 2,439 extracted layout lines. This lane relies on that full-reading record; it does not claim a second full reading of the central paper.
- Yao and colleagues, [τ-bench: A Benchmark for Tool-Agent-User Interaction in Real-World Domains, v1](https://arxiv.org/abs/2406.12045v1). This lane read all 50 pages through the extracted text: 2,978 physical text records, including the final unterminated form-feed record. The source PDF SHA-256 is `0ce66a1763d698c61bb311c3c874bf593d1e9a5bfff11bb35f6f72b981f6da56`. It is CC BY 4.0. Full text reading does not mean every figure was visually inspected.

## Native artifact and source boundary

The executed mechanism will use the [MIT-licensed Sierra τ-bench release](https://github.com/sierra-research/tau-bench/tree/14bf0ef52e595922d597a38f32d3e8c0dce3a8f8). All 113 acquired blobs were checked against their Git blob identities. The source manifest records complete SHA-256 identities. Source acquisition is distinct from reading or execution.

The selected grading/tool dependency closure was read through EOF: 56 files, 3,346 lines. It includes the environment and record types, offline dependency boundaries, both domain loaders and registries, all selected tool bodies, and their policy/wiki files. Native provider agents and user-model execution remain outside this study. The offline adapter blocks provider calls and bypasses random constructor/reset task selection.

| Selected native path | Lines read through EOF |
| --- | ---: |
| `LICENSE` | 21 |
| `README.md` | 161 |
| `setup.py` | 22 |
| `tau_bench/__init__.py` | 4 |
| `tau_bench/types.py` | 90 |
| `tau_bench/envs/__init__.py` | 37 |
| `tau_bench/envs/base.py` | 164 |
| `tau_bench/envs/tool.py` | 12 |
| `tau_bench/envs/user.py` | 353 |
| `tau_bench/agents/__init__.py` | 1 |
| `tau_bench/agents/base.py` | 14 |
| `tau_bench/agents/tool_calling_agent.py` | 93 |
| `tau_bench/envs/retail/__init__.py` | 3 |
| `tau_bench/envs/retail/env.py` | 41 |
| `tau_bench/envs/retail/data/__init__.py` | 21 |
| `tau_bench/envs/retail/tools/__init__.py` | 38 |
| `tau_bench/envs/retail/tools/calculate.py` | 36 |
| `tau_bench/envs/retail/tools/cancel_pending_order.py` | 78 |
| `tau_bench/envs/retail/tools/exchange_delivered_order_items.py` | 126 |
| `tau_bench/envs/retail/tools/find_user_id_by_email.py` | 34 |
| `tau_bench/envs/retail/tools/find_user_id_by_name_zip.py` | 50 |
| `tau_bench/envs/retail/tools/get_order_details.py` | 34 |
| `tau_bench/envs/retail/tools/get_product_details.py` | 34 |
| `tau_bench/envs/retail/tools/get_user_details.py` | 34 |
| `tau_bench/envs/retail/tools/list_all_product_types.py` | 31 |
| `tau_bench/envs/retail/tools/modify_pending_order_address.py` | 89 |
| `tau_bench/envs/retail/tools/modify_pending_order_items.py` | 129 |
| `tau_bench/envs/retail/tools/modify_pending_order_payment.py` | 111 |
| `tau_bench/envs/retail/tools/modify_user_address.py` | 84 |
| `tau_bench/envs/retail/tools/return_delivered_order_items.py` | 82 |
| `tau_bench/envs/retail/tools/think.py` | 34 |
| `tau_bench/envs/retail/tools/transfer_to_human_agents.py` | 34 |
| `tau_bench/envs/airline/__init__.py` | 3 |
| `tau_bench/envs/airline/env.py` | 37 |
| `tau_bench/envs/airline/data/__init__.py` | 21 |
| `tau_bench/envs/airline/tools/__init__.py` | 33 |
| `tau_bench/envs/airline/tools/book_reservation.py` | 226 |
| `tau_bench/envs/airline/tools/calculate.py` | 35 |
| `tau_bench/envs/airline/tools/cancel_reservation.py` | 50 |
| `tau_bench/envs/airline/tools/get_reservation_details.py` | 34 |
| `tau_bench/envs/airline/tools/get_user_details.py` | 34 |
| `tau_bench/envs/airline/tools/list_all_airports.py` | 70 |
| `tau_bench/envs/airline/tools/search_direct_flight.py` | 50 |
| `tau_bench/envs/airline/tools/search_onestop_flight.py` | 74 |
| `tau_bench/envs/airline/tools/send_certificate.py` | 52 |
| `tau_bench/envs/airline/tools/think.py` | 30 |
| `tau_bench/envs/airline/tools/transfer_to_human_agents.py` | 35 |
| `tau_bench/envs/airline/tools/update_reservation_baggages.py` | 84 |
| `tau_bench/envs/airline/tools/update_reservation_flights.py` | 138 |
| `tau_bench/envs/airline/tools/update_reservation_passengers.py` | 64 |
| `tau_bench/envs/retail/rules.py` | 11 |
| `tau_bench/envs/retail/wiki.py` | 8 |
| `tau_bench/envs/retail/wiki.md` | 81 |
| `tau_bench/envs/airline/rules.py` | 3 |
| `tau_bench/envs/airline/wiki.py` | 8 |
| `tau_bench/envs/airline/wiki.md` | 70 |

The active retail and airline `tasks_test.py` files were fully parsed through a restricted AST reader and inspected for Task/Action constructor schemas and counts: 115 retail tasks and 50 airline tasks. This is declarative-data inspection, not a line-by-line prose reading. An earlier combined read of the legacy `tasks.py` files was truncated; no complete-reading claim is made for them, and they are not the selected active loader.

## ABC source is read-only

The [ABC repository](https://github.com/uiuc-kang-lab/agentic-benchmarks/tree/ae1124758098876db04336e1d8c6e419a139c6e3) has no discovered code licence grant. The selected τ-bench README and required-action fix patch were read through EOF. The broader parent source ledger records its additional reading. The 4,220-line second exploit patch was acquired but not read in full. No ABC patch or exploit is executed or redistributed.

The existing ABC fix already requires goal-action presence and protects the saved candidate action list. This project does not present that check as a new contribution. The proposed extension is a caller-isolated receipt and a bounded write-deletion inspector under an explicit terminal-state contract; it is not complete agent-policy verification or a novel generic minimizer.

## Data and scope

The native release contains 1,980 historical episodes in four files. A prespecified trial-0 census supplies 330 episode inputs. A separate scripted no-op cohort uses the 165 active tasks. Sixteen structurally selected multi-write episodes supply 184 exhaustive subsets, plus 16 target-state constructions. All selections precede replay and ignore stored historical rewards.

Archived task annotations differ from some current active definitions. Every historical episode uses its own archived task contract under the pinned runtime. No published leaderboard parity follows. The selected tools have no clocks, UUIDs, OS entropy or global RNG calls; constructor/reset randomness is bypassed, and Python RNG state is restored by the complete-restore control. Functions, module state and tool-class globals are explicitly outside the mutable graph contract; selected source inspection found no mutation of them.

Only authored fixtures have executed so far, including native API counterexamples. Those examples are labelled authored and are not natural benchmark error rates. Provider calls remain zero. Actual native-suite findings will be written only after the protocol/code/input freeze and independent validation.
