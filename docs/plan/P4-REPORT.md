# P4 report: offline simulator and golden set (autonomous plan "P7")

| | |
|---|---|
| Date | 2026-11-29 |
| Branch | `phase/P4-simulator-golden` (off `phase/P3b-graph-engine-cli`; local only, not pushed) |
| Plan | `docs/AUTONOMOUS_PLAN_P3_ONWARD.md` §P7; phase mapping in `P3a-REPORT.md` §0 |
| Result | **Done, tier 1 only.** 16 of 18 persona × level runs pass every offline check; the 2 failures are one real policy finding (below). 404 passed, 6 skipped, 18 golden `real` tests deselected. **No `policy.yaml` tuning was applied** |

> **Tuning on fakes is provisional.** Every number here comes from a scripted candidate and a rule-based analyzer. It proves the policy *wiring* and *shape*, not real-interview calibration. Real tuning needs the tier 2/3 runs in `LIVE-CHECKS.md`.

---

## 1. Simulator output

`uv run python -m simulator.run` (from `engine/`):

| persona | level | answers | mean P (last 8) | success (P≥0.6) | max diff. | end (min) | CHALLENGE | failed checks |
|---|---|---|---|---|---|---|---|---|
| strong | intern | 28 | 0.90 | 1.00 | 3 | 28.3 | 0 | none |
| strong | sde1 | 28 | 0.81 | 1.00 | 4 | 28.3 | 0 | none |
| strong | sde2 | 28 | 0.74 | 1.00 | 5 | 28.3 | 3 | none |
| average | intern | 32 | 0.64 | 0.97 | 3 | 28.3 | 0 | none |
| average | sde1 | 32 | 0.64 | 0.97 | 3 | 28.3 | 0 | none |
| average | sde2 | 32 | 0.64 | 0.91 | 4 | 28.3 | 0 | none |
| silent | intern | 19 | 0.15 | 0.16 | 2 | 12.2 | 0 | none |
| silent | sde1 | 19 | 0.13 | 0.00 | 3 | 12.6 | 0 | none |
| silent | sde2 | 18 | 0.11 | 0.00 | 4 | 12.3 | 0 | none |
| rambling | intern | 9 | 0.64 | 0.67 | 2 | 31.0 | 0 | none |
| rambling | sde1 | 9 | 0.58 | 0.22 | 3 | 31.0 | 0 | none |
| rambling | sde2 | 9 | 0.52 | 0.11 | 4 | 31.0 | 0 | none |
| nervous | intern | 24 | 0.60 | 0.38 | 3 | 28.1 | 0 | none |
| nervous | sde1 | 24 | 0.60 | 0.33 | 3 | 28.1 | 0 | **deepen_when_correct** |
| nervous | sde2 | 24 | 0.60 | 0.21 | 4 | 28.1 | 0 | **deepen_when_correct** |
| confidently_wrong | intern | 29 | 0.47 | 0.00 | 2 | 26.3 | 19 | none |
| confidently_wrong | sde1 | 31 | 0.47 | 0.00 | 3 | 28.0 | 24 | none |
| confidently_wrong | sde2 | 31 | 0.47 | 0.00 | 4 | 28.0 | 24 | none |

Checks:

| Check | Persona | Result |
|---|---|---|
| Ladder nudge 1 → nudge 2 → SWITCH, no crash, topic struggling | silent | ✅ all levels |
| Rung ≥ 3 on ≥ 2 topics, difficulty rises, **still interviewing at minute 27** (C1) | strong | ✅ all levels (sde2 reaches difficulty 5) |
| ≥ 1 CHALLENGE | confidently wrong | ✅ 19–24 per run |
| PROBE or LATERAL used | rambling | ✅ |
| K still drives DEEPEN when correct | nervous | ✅ intern; ❌ sde1, sde2 (finding below) |
| Mean P settles in band | all | ✅ all 18 (see §2 for the definition) |
| No repeated concept | all | ✅ |
| Ends by 30:00 | all | ✅ (no new question after 30:00, closed by 32:00) |
| Valid report | all | ✅ |

---

## 2. How the checks were read (and why)

- **"Mean P settles in band"** (the autonomous plan's wording) = mean P of the last 8 answers inside the controller's 0.55–0.70 band, **or** difficulty pinned at the level's band edge in the right direction. Strong candidates at the top of their band, and silent or wrong ones at the bottom, have nothing more the controller can do.
- **The TDD's "success rate 50–75%"** (share of answers with P ≥ 0.6) is printed but not gated offline. Example: average sits at mean P 0.64, inside the controller's band, so difficulty correctly holds, yet 97% of answers clear 0.6 because the fake analyzer has little spread. The rate depends on the analyzer's variance, which only a real LLM shows. **Gate it in the tier 2/3 runs.**
- **"Ends by 30:00"** = no new question after 30:00 and closed by 32:00. Rambling's last question came at 27:54 and its 3-minute answer ran to 31:00, which TDD §3.7 allows.

---

## 3. Findings for the owner

| # | Finding | Evidence | Options (none applied) |
|---|---|---|---|
| G-1 | **A nervous but correct candidate cannot be DEEPENed at sde1/sde2.** DEEPEN needs P ≥ 0.75, with P = 0.6K + 0.4C. With C ≈ 0.4 (hedging, long pauses, fillers), P ≥ 0.75 needs K ≈ 1.0. That conflicts with the TDD §10 check "low A/F/L, but K still drives DEEPEN when correct" | nervous sde2: K up to 0.83, C ≈ 0.40, P ≤ 0.76 once; pinned by `test_known_gap_nervous_cannot_deepen_at_sde2` | (a) DEEPEN on `K ≥ 0.75` regardless of C; (b) `strong_p` 0.70; (c) performance weights K 0.70 / C 0.30. Each changes brief-fixed numbers, so it's your call; re-check on real runs first |
| G-2 | **A mostly silent candidate's interview ends at ~12 min.** Every topic switches to struggling after the silence ladder; 2 extensions run; nothing is mastered, so there's no stretch revisit, then WRAP. Matches TDD §3.7 (WRAP when neither is possible) | silent runs end at 12.2–12.6 min | Allow a struggling-topic revisit when ≥ 8 min remain, or more extensions for low performers. Product call |
| G-3 | The success-rate metric (§2) is not meaningful on tier-1 fakes | average: mean P 0.64, success 97% | Keep it for tier 2/3 only |

No `policy.yaml` value was changed: every candidate change above alters a number the build prompt fixes.

---

## 4. Golden set

- `samples/golden/{intern,sde1,sde2}.yaml`: 6 answers each (strong, solid, average, weak, confidently wrong, and one resume/ownership answer), with key points and expected ratings for correctness, depth, problem solving, ownership (resume topics only), assertiveness and specificity. **Status: owner to review.**
- `test_golden_files_are_complete` (always runs): shape, ids, rating ranges, ownership only on resume topics.
- `test_real_analyzer_within_one` (`-m real`, 18 cases): runs the **production** `analyze_answer` prompt (`graph/nodes/analyze_answer.messages`, extracted in this phase) and asserts ±1 on every dimension.

---

## 5. What was built

- `engine/simulator/personas.py` (personas, seeded `Candidate`, persona-aware `analyze`), `run.py` (`simulate()` with a simulated clock and a 6 s engine overhead per answer), `metrics.py` (`check_run`, `summary_table`).
- `engine/tests/test_simulator.py` (6 persona runs in CI, strong at minute 27, the pinned G-1 gap, determinism, marker parsing), `engine/tests/test_golden.py`.
- `analyze_answer.messages()` (no behaviour change).

## 6. Assumptions (D-010)

| # | Point | Choice |
|---|---|---|
| H-1 | Offline personas | Linear skill model: quality = skill − 0.12·(difficulty − 3) − 0.08·(rung − 2) + N(0, 0.08), written into the transcript as a marker the fake analyzer reads. `shortcut:` until LLM personas (tier 2/3) |
| H-2 | Simulated time | answer length (capped at 180 s) + 6 s engine overhead per answer; think time or 12 s per silence step |
| H-3 | Check definitions | as in §2 |

## 7. Live checks added

L-11 (tier 2 mini run), L-12 (tier 3 full sign-off + LLM level judge), L-13 (golden evaluator) in `LIVE-CHECKS.md`.
