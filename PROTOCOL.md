# Verdict Scope: prospective protocol

Written 28 November 2026 before released-case outcomes. Source acquisition, structural preparation and authored fixtures preceded this protocol. Its eventual pre-score seal is identified by results/freeze.json and the committed scientific input revision. No released-case replay or grading has run at the time of writing.

## Research question

Can an offline grading adapter preserve the original one-shot state-and-output verdict while making grading repeatable, free of input mutation, and independently inspectable?

The central paper is Zhu and colleagues, *Establishing Best Practices for Building Rigorous Agentic Benchmarks*, arXiv 2507.02825v5. The root research lane read all 39 pages and 2,439 extracted lines. This lane read the original supporting *τ-bench* paper, arXiv 2406.12045v1, through all 50 pages and 2,978 physical text lines (2,977 newline characters), including examples and appendices. Figure inspection remains separately scoped.

The ABC release already identifies the no-op-agent problem and supplies a required-action-presence patch. That check is an existing contribution, not our proposed novelty. The unlicensed ABC repository remains read-only: no patch is applied, executed, or redistributed. The native mechanism in this project will come from the separately MIT-licensed Sierra τ-bench revision `14bf0ef52e595922d597a38f32d3e8c0dce3a8f8`.

## What the source establishes before execution

The native `Env.calculate_reward` records the candidate database hash, replaces the live database with a freshly loaded database, executes goal actions through `self.step`, and compares hashes. Those goal actions enter the same action list as the candidate's actions. A later call therefore operates on an object that the earlier grading call has changed. This is source-derived behavior; its frequency and numerical consequences in the selected episodes have not been measured.

Several native tools also retain references to mutable arguments. For example, `book_reservation` stores the supplied passenger and payment lists in the database. An isolation boundary must preserve the task, actions, user-simulator bookkeeping and argument graph as well as the database.

The paper explicitly limits its state-and-output reward: a passing state need not establish user confirmation or every policy obligation. Our adapter will not turn that contract into a claim of complete task correctness, privacy, or policy compliance.

## Released sources and version boundary

All 113 blobs in the pinned native repository were acquired and checked against their Git blob identities by the root lane. The complete selected grading/tool dependency closure has now been read through EOF. The original ABC paper and selected ABC patch reading are recorded separately from that native source reading.

The release contains 1,980 historical episodes in four files:

| File | Episodes | Task IDs | Trials |
| --- | ---: | ---: | --- |
| `gpt-4o-airline.json` | 200 | 50 | 0–3 |
| `gpt-4o-retail.json` | 460 | 115 | 0–3 |
| `sonnet-35-new-airline.json` | 400 | 50 | 0–7 |
| `sonnet-35-new-retail.json` | 920 | 115 | 0–7 |

Structural inspection found differences between archived `info.task` objects and the active `tasks_test.py` definitions. For GPT airline, 148 of 200 records differ in instruction text. For GPT retail, 24 differ in instruction, four in outputs and four in actions; 32 records differ overall. The Sonnet files have twice those counts because they contain eight trials. These are input comparisons, not reward discrepancies.

Replay each episode against its own archived task contract under the pinned runtime. Preserve source-version mismatch flags. Do not silently replace its task with a newer annotation, equate replayed scores with the published leaderboard, or infer that the archived environment exactly matches the pinned runtime. Original stored rewards may be compared only as a separately labelled post-run compatibility diagnostic.

## Fixed bounded cohorts

The main cohort is trial 0 from every task in every historical file: 330 real saved episodes, covering both historical agents and both domains. This rule uses no reward values. Repeated trials remain in the acquisition/structural ledger but are outside the primary replay budget.

A separate reproduction cohort contains one empty-action program per active released task: 115 retail and 50 airline tasks, 165 cases. These are scripted no-op programs on released tasks, not fresh model generations or historical model episodes. Keep their denominator and findings separate from the 330 observed episodes.

The explanation cohort is four episodes per historical file, selected by ascending SHA256 of `verdict-scope-v1|<filename>|<task_id>|<trial>`, followed by that tuple as an exact tie rule. Eligibility is structural: trial 0 and between three and six calls to the declared state-mutating tool names. The lower bound keeps the application focused on multi-write interactions; the initial one-to-six design is preserved in `analysis/design-draft-1.md`. This revision uses call counts only, before any replay or reward inspection. Counts before grading show enough cases in every file: 5, 24, 7 and 14, respectively. Select all four in each file before execution. No unsuccessful, uninformative, or difficult case is replaced after outcomes.

The 16 explanation episodes are a small, selected application cohort, not an independent population sample. Their exact selected IDs, call counts and exhaustive subset budget must be saved before scoring.

## Baselines and proposed adapter

1. **Native stateful grading:** call the unchanged native grader three times on the same replayed object. Save the first, second and third verdict, hashes and audit changes. This measures a reuse hazard, not normal-agent performance.
2. **Fresh isolated native grading:** for each call, clone the same pristine candidate/task/action/user state and run the unchanged native grader on that clone. This is a strong control and should already remove the mutation hazard for the caller.
3. **Snapshot-and-restore native grading:** run the unchanged native grader while restoring the complete candidate object graph after each call. This tests a second practical isolation strategy, with a shared reference fixture that would reveal a database-only shallow restore.
4. **Pure receipt adapter:** compute the candidate verdict from immutable candidate and goal snapshots, use only the candidate's own response events for substring obligations, and return a versioned receipt containing input, task, action, candidate-state and goal-state identities. Goal construction runs native tools in a separate object. Returned records must not alias live task or action objects.

All arms share the same archived candidate actions and task contract. Tools are the actual pinned native tools. No agent or user model is called. A deterministic, explicitly authored offline user stub records response events and refuses provider access. The stub supplies no new task reasoning or confirmations; replay does not claim to recover a new conversation.

Candidate replay must call the native tool bodies through an explicit offline action adapter rather than inadvertently invoking the full `Env.step` termination path: that path automatically grades on a transfer or simulated stop. Stop at the first transfer, retain the original ordered response events, and capture the candidate database before any grader call. Goal construction follows the native grader's declared termination-tool exclusion. The grader itself remains unmodified in native controls.

Some saved conversations can exhaust the agent's 30-step limit without a normal stop. They remain in the fixed cohort with an explicit termination status. An offline terminal-state verdict on such a record is not the original harness's episode reward, which may remain zero without a terminal grading call. This is another reason not to present the new verdicts as reproduced model pass rates.

The expected comparison with the strong isolated controls is parity, not a forced accuracy advantage. The proposed contribution is an auditable engineering layer for existing semantics, with a bounded application for explaining which saved writes determine a terminal state. Neither cloning nor generic minimization is a new algorithmic claim.

## Independent reference and correctness boundary

An independent checker must reconstruct the exact ordered episode manifest and tool-call parsing from the licensed raw release. It must not trust producer reward fields. Independently compare candidate and separately constructed goal snapshots by a strict typed JSON representation, then check the native case-insensitive, comma-stripped output substring rule over the original candidate responses only.

Typed comparison preserves list order and distinguishes dictionaries from lists, booleans from integers, and integer from floating-point representation. Unknown/nonfinite values or duplicate JSON keys are integrity failures. Native tuple hashing can erase some container-type distinctions in crafted inputs; such authored counterexamples are a separate challenge set. They must not be represented as a naturally observed error rate in the released episodes.

This independently checks the state-and-output contract, not the human correctness of the released goal annotations or complete policy compliance. The goal itself still comes from released task annotations and pinned native tools. A source-version mismatch, parsing ambiguity, replay error or goal error remains visible. No invalid record is silently excluded or relabelled as a model failure.

The first pure verdict must match the fresh isolated native verdict on every successfully replayed released case for a parity claim. Any mismatch is inspected and reported; do not adjust the contract to make it disappear. If input integrity or the declared native-parity condition fails, the primary engineering claim is inconclusive.

## Bounded explanation application

For the fixed 16 episodes, hold all non-mutating calls and saved agent responses fixed. Consider deletion subsets of the original state-mutating calls, preserving their original order. Enumerate every subset, at most 64 per episode, with a fresh starting database and isolated argument graph. The target is the complete recorded terminal state, not the annotated goal state or the original pass/fail label. A subset that reproduces it is a state-producing write witness.

The proposed inspector returns the fewest retained writes, breaking exact ties by the lexicographically smallest original index tuple. Compare this witness with the full write trace and with a declared reverse-order greedy deletion control that repeats until no single deletion preserves the state. All checks use the same exact state relation and native replay tools.

Independently verify the complete subset table and minimum. Record any greedy/exhaustive difference and negative findings. Enumeration is the exact oracle on this small finite cohort, not a claim about scalable or novel minimization. A witness does not show that an agent could reach the same outcome without the deleted information: responses and later action arguments are held fixed, making this an open-loop program reduction rather than a counterfactual agent-policy experiment.

## Prospective outcomes and reporting

Primary engineering requirements are zero mutation of the caller's frozen candidate/task/action/user graph, identical first/second/third pure-adapter verdicts, one-shot parity with fresh isolated native grading, and independently valid receipts on the complete 330-case cohort. Report the native and strong-control results beside these requirements. Any incomplete replay or broken integrity gate makes an unconditional primary success claim unavailable.

Report per-domain and per-agent counts of database mutation, action-list mutation, task/argument mutation, and first-to-later verdict changes. Keep repeat calls within the same episode and episodes within their tasks; no repeated-call pseudo-sample size or significance claim. This is a finite released-suite audit, so exact counts and complete case records are the primary evidence.

The no-op cohort reproduces the known benchmark mechanism under this artifact and is labelled separately. Do not present its pass fraction as a new discovery or compare it to a mismatched paper denominator.

The explanation application reports all 16 fixed cases, complete-search status, retained writes, greedy count, exact optimum and replay calls. There is no prespecified human-readability, speedup, or review-time claim. Shared-machine runtime is descriptive only; no inference cost is incurred.

## Execution and publication gates

Before any released-case replay: finish source coverage, implement authored-only fixtures, save the exact cohort and subset-search budget, define all serialization/error contracts, freeze protocol plus code/environment/input hashes, and obtain an independent protocol/code review. Do not execute the unlicensed ABC patches or the full provider harness.

After actual outcomes: independently reconstruct every case, preserve failures and negative results, build the application from checked records, audit all interactions and true 390/768/1440 layouts plus 200% text, run accessibility and official performance checks, and request the parent's explicit public-file allowlist review before GitHub/Pages publication.

The visual proposal is an ink-and-cobalt inspection bench with a three-frame grading timeline, an animated separation between candidate and goal objects, side-by-side state diffs, a readable action ribbon and exact witness replay. Measurements remain primary; explanations are concise, with source and method details available on demand.

Daniel Kang's official homepage currently invites contact at `ddkang@g.illinois.edu`; the `g` is intentional. Research does not establish that the owner has applied, mentioned him in an SOP, been admitted or obtained supervision. No email will be sent from this work.

## Implementation contracts settled before scoring

The complete-restore boundary is the environment instance and all mutable dictionaries, lists, sets, object dictionaries and inherited slots reachable from it, including Pydantic task/action dictionaries and field-set slots. The snapshot retains original object references and restores each container in place. An outside holder of a passenger, payment or action list must retain the same object and original contents. Equal-valued replacement does not count as preservation. Receipts are deep-copied before restoration and must not alias that caller graph.

Functions and their closures/attributes, module objects, tool classes and class globals are shared source dependencies outside this mutable graph contract. Static inspection of the pinned selected tools found no mutation of those locations, no clock, UUID, OS entropy or global RNG calls. The native numeric calculator alone uses a restricted-character numeric eval. Env constructor/reset contain random task selection; neither is used. Environments are created with Env.__new__ and an explicit task. The complete-restore wrapper additionally captures and restores Python's random state, including when the grader raises. No claim is made about arbitrary plugins or uninspected hidden state.

The archived tool arguments may be a JSON string or an already parsed JSON object. Both forms enter the same strictly checked object schema without coercion. Strings reject duplicate keys, trailing text, nonfinite floats and invalid Unicode; parsed objects receive the same value/type validation. Action names are strings and kwargs are objects. The first tool call is selected, matching the pinned native tool-calling agent; additional simultaneous calls are not executed. Responses use the saved assistant text. Replay stops at the first transfer, a saved user STOP marker after a response, the 30-assistant-step limit, or the end of the saved trace. These statuses remain visible. No historical reward value enters preparation, replay, selection or the primary verdict comparison.

A native tool's Error string, a native invoke exception, and an unknown action are legitimate visible native events. Exceptions retain any partial state mutation, matching Env.step. They are not silently converted into parser/setup failures or excluded cases. Malformed source JSON, schema/integrity failure, non-string native observations and setup errors are separate integrity failures. Full candidate and goal error lists remain available. All arms share those semantics.

Witnesses use exact typed terminal-state equality only, even when the retained subset contains native error events. Every subset and all its errors remain in the exhaustive table. No errorful subset is removed or awarded special treatment. The reverse greedy control uses the identical predicate and error handling. It scans original write indices from last to first and repeats until an entire pass removes nothing. Search ties are minimum retained count, then lexicographically smallest original index tuple. The control runs first; an exact-input cache avoids executing the same subset twice while preserving the full greedy predicate-query sequence. Report algorithmic predicate requests and distinct native replay executions separately; no latency or scalable-search claim follows.

Typed state identity recursively tags null, boolean, integer, float, string, array and object; it preserves array order, sorts object string keys, encodes finite floats by their exact binary hex representation and distinguishes positive and negative zero. It is an explicit local contract, not RFC 8785 or a general semantic equivalence claim. Strict typed equality is the independent reference; native tuple/hash parity is measured rather than assumed.

Structural preparation has materialized exactly 330 archived task/action inputs, 165 active task definitions, 16 fixed explanation cases and 184 exhaustive subsets. It computes no case state, goal state or reward. Before any released-case execution, the final protocol, all producer and independent checker code, source identities, exact prepared input bytes, environment and unit tests will be reviewed and frozen. There is no fitting, model load, provider call or hypothesis-driven selection after outcomes.

## Exact record and validation contract

The main output retains all 330 ordered identifiers, including a case-level integrity-error row if setup or parsing fails. Completed rows contain the candidate typed/native state hashes, archived task/action hashes, all candidate replay events and four arms with exactly three grade records each. Each grade records status, result or structured error, component hashes before/after, and an alias-sensitive unchanged-graph flag. Fresh-isolated grading runs on a clone and observes the original caller; complete-restore grading restores that original caller; pure grading calls the receipt function directly. Native grading alone evolves its caller across its three calls. A separate 165-row no-op output records one grade per arm. There are 4,620 planned grade/receipt records, not independent statistical samples.

A complete main engineering result requires the exact 330-case census, no integrity-error records, stable pure/fresh/restore results, unchanged pure/fresh/restore caller graphs, pure first-verdict parity with the fresh native control and complete-restore parity with that control. Integrity failure or incomplete cohort makes the result inconclusive. A detected mutation, repeatability or parity defect makes the engineering target missed. Native tool errors are recorded events under the declared state contract, not automatically omitted cases. This target says nothing about complete human policy compliance or supervision readiness.

The 16 explanation outputs include one full target replay each and every one of the 184 prespecified subsets. Every subset exposes retained original indices, typed state hash, equality flag, all replay events and all native errors. The reverse-greedy predicate query sequence is saved, and its same-input cache is explicit. Target constructions are separate from subset evaluations; total planned explanation replays are 200. There is no post-result substitution, timeout tuning or removal of uninformative witnesses.

Before actual execution, seal all Python source and authored tests in src/, scripts/ and tests/, this protocol, SOURCES.md, the package lock, prepared case/task inputs, fixed cohort and the complete pinned native-file manifest. The native manifest binds all 113 SHA-256 and Git blob identities. Launch actual execution and the full native checker with PYTHONHASHSEED=0 and the frozen Python/Pydantic versions. Tools do not otherwise use global hash-order randomness, but this environment value is fixed for reproducibility. The runner refuses a changed freeze or existing started/output path. A started receipt and final execution receipt bind the freeze and actual artifact bytes.

An independent checker imports no producer functions. It reconstructs JSON typing, source task/action parsing, ordered cohorts, state/output predicates, all numerical/count fields, repeated verdicts, write-subset minima, greedy path and final summary. The local --require-native gate additionally verifies all source-file SHA/Git identities and independently replays the pinned native mechanisms. A public check without raw native artifacts can check saved-record consistency, prepared responses and counts; it must explicitly mark native state truth and source reconstruction as skipped. Such a public consistency pass cannot replace the complete local native gate. No protocol/code change is permitted after outcomes without preserving the original freeze and identifying a separate amendment.

## Active-task constructor metadata

A pre-score independent structural check found that all 165 active source declarations pass an `annotator` argument that the pinned native Task model discards. The initial authored AST preparation incorrectly retained it. Before any scientific freeze or released-case execution, both the producer and independently written checker were corrected to reproduce the native constructor's four semantic fields and remove only that known metadata key. Unknown extras and missing semantic fields still fail explicitly. Authored fixtures compare this projection with the actual hash-verified native Task.model_dump(), and exercise unknown/missing/duplicate fields. The prior prepared 165-task bytes and their SHA-256 remain preserved privately. The 330 archived tasks, fixed cohorts and study targets did not change. Fresh independent raw-source structural reconstruction passes all 113 blob identities, 330 episode inputs, 165 tasks, 16 explanations and 184 subset positions.
