# Adaptive BFT: Progress Report (v2, working draft)

Nov 6, 2026 · Jay Wang, David Jiang

> Working version after the intermediate report. Adds the bait-and-stay result (Key result 3, Appendix F) and the first Phase 3 results (Key result 4, Appendix G). The submitted version is `progress-report-2026-11.*`.

## Summary

An attacker that controls the timing of its behavior can exploit how BFTBrain, a learning-based BFT system, adapts: short on/off attacks cancel the benefit of adapting, and a long attack followed by a stop strands BFTBrain on a slow protocol (about 73% throughput lost with no attack in progress). Our defense, randomized probing, lets the selector find out when an attack has ended: it escapes the trap and costs nothing without an attack, while two baselines (forgetting, BFTide's dwell period) do not escape or cost throughput everywhere.

## Motivation and story

**The problem.** BFT consensus lets a group of servers agree on the order of transactions even when some of them are malicious. Many BFT protocols exist, and none is best everywhere: some are fastest when every server behaves, others stay stable when the leader is slow. Adaptive systems such as BFTBrain therefore learn at run time which protocol suits current conditions, and switch to it.

**The hidden assumption.** BFTBrain's learner treats conditions as something that changes slowly and on its own, regardless of which protocol it picks. A malicious server breaks both halves: it can change its behavior whenever it likes, and it always knows which protocol is running.

**What we expected.** Our proposal assumed a "bait-and-stay" attack: with a small budget, the attacker pushes BFTBrain off its best protocol and then stops, while BFTBrain stays on a worse protocol. Under equal attack budgets, the adaptive system would then do worse than a fixed one.

**What we found.** It depends on the attack's timing. With short on/off attacks, BFTBrain never finishes adapting: during attacks it performs like an attacked Zyzzyva, and when an attack stops it sees the slowness disappear and returns within seconds, so adaptation simply brings no benefit. With an attack longer than BFTBrain's ~10-minute adaptation time, it settles on Prime, the only protocol the attack cannot slow down. Under Prime the attack is invisible, so when the attacker stops, BFTBrain cannot tell and stays on slow Prime. The bait-and-stay attack works.

**What we did about it.** Under Prime the attack cannot be observed, so the selector has to test: occasionally and at random times, try the fast protocol for one short epoch, stay if it is fast, and back off if it is not. An attacker who wants to keep the system stranded can no longer attack once and leave: it must stay and attack every probe.

In our first experiments this works: the selector returns to the fast protocol about 3.5 minutes after the attack ends.

In one sentence: a learning-based protocol selector can be lured onto a slow protocol and left there, and randomized probing lets it find its way back.

## Roadmap

![Project roadmap: 3 phases, 1 checkpoint](figures/roadmap.png)

Phase 1 is complete and Phase 2 is a short, three-run experiment for the Nov 7 update; most of the remaining time goes to Phase 3.

## Key results

1. **BFTBrain adapts, but slowly.** Under a constant slow-leader attack it eventually settles on Prime, the only protocol the attack cannot slow down, after about 10 minutes; in the meantime its throughput is about one fifth of Prime's. Three design choices cause the lag: it must try every untried protocol transition once, the attack is invisible while Prime runs, and decisions slow down when the system is slow (Appendix B).
2. **A simple on/off attacker removes the benefit of adapting.** With the attack on for 3 minutes and off for 3, BFTBrain never reaches Prime during an attack. It averages 10,930 req/s: the same as always running Zyzzyva (10,904), and 13% below an ideal switcher (~12,600) that would use Prime only during attacks (Appendix C).

3. **A long attack, then a stop, strands BFTBrain (bait-and-stay).** Attacked for 15 minutes, BFTBrain settles on Prime after ~10 minutes; after the attack stops it stays on Prime for the rest of the run (~5 minutes in one run, ~15 minutes and ~440 epochs in a repeat) at ~4,800 req/s instead of ~18,000 on Zyzzyva. BFTBrain's other model structures do not avoid this: one under-explores, the other falls into the same trap faster (Appendix F).

4. **Randomized probing gets BFTBrain out; simple fixes do not.** After the trap attack ends, BFTBrain with probing averages 13,908 req/s (back on Zyzzyva after 209 s), versus ~4,800 for the original and for forgetting, which both stay on Prime. A BFTide-style dwell period does escape, but slowly and erratically (11,705), and it costs about 30% even without an attack. Probing matches the original under short on/off attacks and without an attack (Appendix G). Against attackers that know about probing, the attacker's best option is to stay and attack every probe, which keeps the system on Prime, the best protocol while the attack lasts; an attacker that repeatedly lets it escape and lures it back still leaves it 44% better off than the original (Appendix H).

![Throughput over time: during attacks BFTBrain falls with Zyzzyva to ~830 req/s; Prime holds ~4,800](figures/phase2-throughput.png)

## Next steps

Phase 3's main experiments are done (Key result 4) and the key cells are repeated:

1. **Repeats (done).** Three runs per key cell confirm every conclusion: the original is stranded in 3/3 trap runs (4,710 ± 73 req/s after the attack); probing escapes in 3/3 (216 ± 22 s, 13,481 ± 945 req/s); on/off and no-attack differences are within run-to-run spread; rebait 6,833 ± 109 vs. 4,741 ± 72; hold 4,565 ± 87 vs. 4,652. Details in `paper/draft-v2.md` Section 7.4.
2. **Probe tuning (first run).** A probe-interval cap of 40 instead of 320 epochs halves recovery (107 s); its cost under a long hold attack is not yet measured.

Time-capped epochs (making each failed probe cheaper) are deferred.

## References

1. Wu, C., et al. BFTBrain: Adaptive BFT Consensus with Reinforcement Learning. NSDI 2025. [arXiv 2408.06432](https://arxiv.org/html/2408.06432)
2. Bhujel, S., et al. Adaptive Switching Between Leader-Based and Leaderless BFT Protocols (BFTide). Preprint, 2026. [arXiv 2609.31388](https://arxiv.org/html/2609.31388)
3. BFTBrain source code. [GitHub](https://github.com/JeffersonQin/BFTBrain)

# Appendix: details

The sections below give the setup, the full results and the scope changes behind the summary above.

## A. Experimental setup

All runs so far use the public [BFTBrain code base](https://github.com/JeffersonQin/BFTBrain) on one laptop (Apple M4 Pro, 12 cores, 48 GB), with small local fixes and no change to the protocols or the learning algorithm.

| Item | Setting |
| --- | --- |
| Replicas | 4 (f = 1), plus 1 client and 1 coordinator, all on localhost |
| Malicious replica | Replica 0, the stable leader in PBFT, Zyzzyva, CheapBFT, SBFT and Prime |
| Protocol pool | PBFT, Zyzzyva, CheapBFT, SBFT, HotStuff, Prime (BFTBrain default) |
| Learning | BFTBrain default: per-transition random forests with bootstrap sampling, epoch = 1,000 sequence numbers |
| Workload | Paper's row-1 setting: 4 KB requests, closed loop, 100 clients |
| Attack | BFTBrain's built-in slow-proposal fault: the leader delays each proposal; Prime ignores it by design |

Local fixes: a race in the learning agent's start-up (agents crashed when started at the same moment on one host), local heap size and JDK path, and a script that runs one unattended experiment and collects its logs.

Code, configs, raw results and analysis scripts: [our fork, branch attack-pilot](https://github.com/JayWang0902/BFTBrain/tree/attack-pilot) (`LOCAL_SETUP.md` explains how to reproduce a run).

## B. Phase 1 details: validation

BFTBrain does react to the attack and eventually picks the best protocol, but the adaptation takes about 10 minutes. Both pilots are single, qualitative runs: learning enabled, no attack at first, then a constant attack until the end.

Pilot 2 (20 ms delay, attack from 180 s, 800 s total):

| Time | What BFTBrain did | Throughput (req/s) |
| --- | --- | --- |
| 0–60 s | Explored all six protocols | \~13,800 |
| 60–180 s | Settled on Zyzzyva | \~19,000–20,000 |
| 180–660 s | Attack on; tried PBFT, SBFT, CheapBFT, Zyzzyva and HotStuff in turn | \~700–1,300 |
| 660–765 s | Alternated: Prime, then another protocol, back to Prime | \~1,300–2,600 |
| 765–800 s | Stayed on Prime | \~4,600 |

Throughput per protocol while under attack (pilot 2):

| Protocol | Avg throughput (req/s) | Why |
| --- | --- | --- |
| Prime | 4,628 | Attack has no effect |
| HotStuff | 2,791 | Rotating leader: replica 0 leads about 1/4 of the time |
| Zyzzyva | 866 | Replica 0 is always the leader |
| CheapBFT | 805 | Same |
| SBFT | 798 | Same |
| PBFT | 764 | Same |

Pilot 1 (100 ms delay) gave the same picture with a stronger attack: stable-leader protocols fell from \~20,000 to \~190 req/s. Because an epoch is a fixed number of requests, each attacked epoch lasted \~53 s, so BFTBrain made only 10 decisions in 6.5 minutes; it reached Prime once and left after one epoch.

What we learned:

1. BFTBrain switches under attack and, given enough epochs, converges to the right protocol.
2. Convergence is slow because it first tries every untried (previous → next) protocol pair, and each try costs a full attacked epoch.
3. Under Prime the measured proposal slowness is 0, so the state looks attack-free; this is why it keeps trying to leave Prime until every exit has been tried once.
4. Epochs defined by request count stretch under attack, which slows decisions exactly when they matter.
5. Locally, even 20 ms cuts stable-leader throughput \~25x; later experiments will add smaller delays.

## C. Phase 2 details: attack evaluation

Phase 2 is deliberately small: three runs, no new attack code, to measure how much the adaptation lag costs when the attack keeps turning on and off. Results are below.

Attack: the same slow-proposal fault, on for 3 minutes and off for 3 minutes, repeated over a \~15-minute run.

| Run | System | Role |
| --- | --- | --- |
| 1 | BFTBrain (adaptive) | System under test |
| 2 | Fixed Zyzzyva | Fastest protocol without attack |
| 3 | Fixed Prime | Immune to the attack, slower without it |

Metrics:

- Average throughput over the whole run, adaptive vs. each fixed protocol
- Time to settle after each attack onset and each attack end
- Number of protocol switches

These numbers are the baseline that Phase 3 must improve on.

**Results (Nov 4, single runs, 20 ms delay).** BFTBrain gained nothing from adapting: it averaged 10,930 req/s, the same as always running Zyzzyva (10,904), and 13% below an ideal switcher (~12,600) that runs Prime only during attacks.

| Run | Average from 60 s | Off 60–180 s | On 180–360 s | Off 360–540 s | On 540–720 s | Off 720–900 s |
| --- | --- | --- | --- | --- | --- | --- |
| BFTBrain (adaptive) | 10,930 | 20,189 | 1,021 | 16,830 | 1,124 | 18,703 |
| Fixed Zyzzyva | 10,904 | 19,454 | 868 | 18,307 | 862 | 17,995 |
| Fixed Prime | 4,775 | 4,798 | 4,787 | 4,796 | 4,764 | 4,739 |
| Ideal switcher (computed) | ~12,600 | Zyzzyva | Prime | Zyzzyva | Prime | Zyzzyva |

Throughput in req/s, from the coordinator's 3-second samples. The ideal switcher takes the better fixed protocol in each phase. Data: `results/phase2-*`.


- During each 3-minute attack, BFTBrain tried CheapBFT, SBFT, PBFT, HotStuff and Zyzzyva but never settled on Prime, so it ran at ~1,000 req/s while Prime would have given ~4,780.
- After each attack ended it returned to Zyzzyva within seconds, so it lost little in the attack-free phases.
- Net effect: adaptation recovered quickly from attacks but never adapted to them, so it matched the best fixed protocol rather than beating it.
- Prime's throughput is the same with and without the attack (~4,780), confirming the fault is fully disabled under Prime.

A first attempt at the fixed runs disabled checkpoints (to stop switching), which made throughput decay over time; it was discarded and rerun with a one-protocol switching sequence and normal checkpoints.

## D. Scope changes from the proposal

The focus has moved from searching for the strongest attack to fixing the weakness the pilots exposed.

| Proposal | Now |
| --- | --- |
| Automated search over a family of protocol-aware attack rules | Dropped for now; Phase 2 uses one simple on/off attack |
| Protocol-aware attacker as the main subject | Kept as a stress test for the Phase 3 defenses |
| Mitigation only if an effect is found | Mitigation is the main contribution (Phase 3) |
| Reduced protocol pool | Full six-protocol pool, BFTBrain default |
| Multi-machine cluster | Single machine for now; key runs repeated on a cluster if one is available |
| Hypothesis: a bait-and-stay attacker makes adaptive selection worse than a fixed protocol at equal budget | Not supported with short attacks (BFTBrain returns within seconds); supported once the attack outlasts BFTBrain's ~10-minute adaptation time (Appendix F). Phase 3 now targets detecting that an attack has ended |

## E. Limitations and open questions

The Phase 1 findings are qualitative: each pilot is one run on one machine.

- Single machine: no real network delay, and six processes share the CPU, so absolute numbers are not comparable to the paper's.
- Attack strength: locally even 20 ms is severe; we will add smaller delays (a few ms).
- No view change: BFTBrain's configs disable leader replacement, so a slow leader is never removed. The attack delay should stay below a realistic timeout.
- Open: how much of the lag comes from forced exploration vs. from the attack-free state under Prime? The two Phase 3 defenses test each cause separately.
- Open: access to a cluster (e.g., CloudLab) for the final runs.

## F. Bait-and-stay and other model structures

**Trap test** (default BFTBrain; attack from 180 s to 1,080 s, then off; `results/phase3-trap-quadratic`).

| Time | Attack | BFTBrain's protocol | Throughput (req/s) |
| --- | --- | --- | --- |
| 60–180 s | Off | Zyzzyva | ~17,000–20,000 |
| 180–780 s | On | Cycles through PBFT, SBFT, CheapBFT, Zyzzyva, HotStuff, briefly Prime | ~840–1,500 |
| 780–1,080 s | On | Prime (100%) | ~4,800 |
| 1,080–1,400 s | Off | Prime (100%), never leaves | ~4,670–4,810 |
| 1,080–2,000 s (repeat, `results/phase3-trap-quadratic-long`) | Off | Prime (100%), never leaves | ~4,760–4,810 |

Why it stays: under Prime the measured proposal slowness is always 0. While under attack, BFTBrain tried each exit from Prime and was attacked each time, so its models learned that leaving Prime from this state is bad. When the attack stops the state does not change, and BFTBrain only forces exploration of transitions it has never tried.

Why the short on/off attacks (Key result 2) did not trigger this: each attack lasted 3 minutes, shorter than the ~10-minute adaptation time, so BFTBrain had not settled on Prime when the attack stopped and could still see the slowness disappear.

**Other model structures** (same on/off attack as Key result 2; `results/phase3-diag-single`, `results/phase3-diag-multi`).

| Model | Average (req/s) | Behavior |
| --- | --- | --- |
| Default (36 per-transition models) | 10,930 | Never settles during attacks; returns to Zyzzyva after |
| One shared model | 8,928 | Locks onto CheapBFT even without attack; never tries Prime |
| One model per target protocol | 8,345 | Finds Prime in the second attack, then stays on Prime after it ends (4,794 vs. ~18,000) |

Single runs on one machine; the trap is clear-cut (no exit from Prime in ~150 epochs) and has a mechanism confirmed in the agents' logs, and a repeat with a 15-minute post-attack window showed the same (no exit in ~440 epochs).

## G. Phase 3: probing vs. forgetting vs. dwell period

Each system ran in three scenarios (`results/p3-*`, summary in `results/p3-summary.txt`). Forgetting is BFTBrain's own `--replay-buffer 50`. The dwell period is our implementation of BFTide's rule: switch only if the same target is proposed twice in a row and at least k epochs (5, doubling up to 80 after rapid re-switching) have passed since the last switch. Average throughput in req/s.

| System | Trap: after the attack ends | On/off attack | No attack |
| --- | --- | --- | --- |
| Original | 4,791 (stays on Prime) | 10,930 | 17,016 |
| + forgetting | 4,740 (stays on Prime) | 11,457 | 18,744 |
| + dwell period | 11,705 (wanders, back on Prime for ~3 min) | 6,215 | 12,018 |
| + probing | **13,908** (Zyzzyva after 209 s) | 11,371 | 17,694 |

- **Forgetting cannot help** with the trap. Old samples are only dropped when new ones arrive, and once the selector stays on Prime, "leaving Prime is bad" gets no new samples.
- **The dwell period slows every switch**, including switching away from a bad choice. Without an attack, an early exploratory switch to Prime was held for ~170 epochs.
- **Throughput drift.** Every no-attack run, the original included, loses throughput in its last minutes, so the drift comes from the single-machine setup, not from the defenses.
- **Caveat:** single runs; differences below ~2,000 req/s are within noise.

## H. Probe-aware attackers

Both attackers know the selected protocol and are present from 180 s to the end. **Hold** attacks whenever a vulnerable protocol runs, so after the selector settles on Prime it only acts during probes. **Rebait** attacks until the selector has stayed on Prime for 60 s, goes quiet so a probe can succeed, and attacks again once the selector has been off Prime for 60 s. Average throughput after the selector first settles on Prime (780–1,980 s):

| Attacker | Original | + probing | Attacker's extra cost with probing |
| --- | --- | --- | --- |
| Trap, then leave | ~4,800 | 13,908 | none |
| Rebait | 4,774 | 6,884 | ~260 s of attack |
| Hold | ~4,800 | 4,441 | ~67 s (5 failed probes) |

With probing, the selector returns to Prime within about a minute each time it is re-attacked, so luring it back does not pay. The attacker's best option is to hold, which keeps the selector on Prime: the best protocol while the attack lasts. Single runs (`results/p3-rebait-*`, `results/p3-hold-probe`).

