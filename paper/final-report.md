# Baited and Stranded: Adaptation Lag as an Attack Surface in Learning-Based BFT Protocol Selection

Jay Wang, David Jiang

> Draft of the final report (≤ 4 pages). Details and run folders are in `paper/draft-v2.md`. Key cells are means ± standard deviation over 3 runs (`scripts/analyze_repeats.py`); other cells are single runs.

## Abstract

Adaptive BFT systems such as BFTBrain learn online which consensus protocol performs best under current conditions and switch to it. We show that the adaptation mechanism itself is an attack surface. Using a slow-leader attack on BFTBrain's own code base, we find that BFTBrain takes about 10 minutes to adapt to an attack. Worse, once it has settled on Prime, the one protocol the attack cannot slow down, the attack becomes invisible to it. An attacker can therefore attack long enough to drive BFTBrain onto Prime and then stop: BFTBrain stays on Prime indefinitely and loses about 74% of its attainable throughput with no attack in progress (3 of 3 runs) ("bait-and-stay"). The root cause is that a passive learner cannot detect the end of a condition it can no longer observe. We propose *randomized probing with back-off*: once settled, the selector occasionally tries the best attack-free protocol for one epoch. Probing recovers from the trap within about 3.5 minutes, adds no cost without an attack, and beats two baselines, forgetting and a BFTide-style dwell period. Against attackers that know about probing, the attacker's best option is to stay and attack every probe, which keeps the selector on the best protocol for the ongoing attack.

## 1 Introduction

**The problem.** No BFT protocol is best everywhere. Protocols with a fast path, such as Zyzzyva, are fastest when every replica behaves. Protocols that bound the leader's influence, such as Prime, are slower but hold up when the leader is slow. Adaptive systems therefore switch protocols at run time. BFTBrain [1] frames the choice as a contextual bandit: after each epoch, replicas agree on measured features, such as how slowly the leader proposes, and a learned model picks the protocol with the highest predicted throughput for the next epoch.

**Why it matters.** This learning formulation assumes that "the current choice of protocol does not affect the pattern of workloads and faults in future epochs" [1]. A Byzantine replica is not bound by this assumption. It always knows which protocol is running, and it decides when to misbehave. If the selector can be steered, adaptivity, the feature meant to make the system robust, becomes a way to degrade it, and possibly more cheaply than attacking a fixed protocol.

**What we found.** The weakness is *adaptation lag*. Under a slow-leader attack, BFTBrain needs about 10 minutes to settle on Prime, because it must first try every untried protocol transition, and each attacked epoch is slow. An attacker can exploit this lag in two ways:

- **Attack faster than the lag.** An attack that switches on and off every 3 minutes is never adapted to. BFTBrain then performs about like always running Zyzzyva: adaptation brings almost no benefit.
- **Attack longer than the lag, then stop (bait-and-stay).** Once BFTBrain has settled on Prime, the attack is invisible: under Prime the measured leader slowness is zero whether or not the attacker is active. BFTBrain has also learned, from its own attacked attempts, that leaving Prime is bad. When the attacker stops, nothing in BFTBrain's state changes, and it stays on Prime at ~4,800 req/s instead of ~18,000 on Zyzzyva.

**Key insight.** Measuring better cannot fix bait-and-stay, because under the immune protocol there is nothing to measure. The selector has to *test*: occasionally run the fast protocol again and see whether it is still attacked. This changes the attacker's position. Without testing, one long attack strands the system and the attacker can leave. With testing, the attacker must stay and attack every test, and the moment it leaves, the system returns.

**Contributions.**

1. A measurement of BFTBrain's adaptation lag and its three causes (Section 4).
2. Two timing attacks: an on/off attack that cancels the benefit of adapting, and a bait-and-stay attack that strands the selector after the attack ends (Section 4).
3. Randomized probing with back-off, evaluated against forgetting, a BFTide-style dwell period, and two probe-aware attackers (Sections 5 and 6).

## 2 Closely related work

**BFTBrain** [1] selects among six protocols (PBFT, Zyzzyva, CheapBFT, SBFT, HotStuff, Prime) with bootstrapped random forests, one per protocol transition. It evaluates fixed, scheduled and random faults, and *data pollution*, in which malicious agents misreport features. None of its adversaries reacts to the selected protocol or times its behavior against the learner. Our attacker reports nothing false; it only chooses *when* to misbehave.

**BFTide** [2] switches between a leader-based and a leaderless protocol. It avoids some of the instability we exploit by giving up online learning: the policy is trained offline in a simulator, and switching is damped with a *dwell period* (stay at least k windows after a switch, and double k after rapid re-switching). Its network adversary follows the current leader, not the selected protocol. We use its dwell period as a baseline: damping costs throughput in every scenario we test and escapes the trap only erratically. Our defense keeps online learning.

**Adversarial bandits** (e.g., EXP3) assume an adversary who can choose rewards adaptively. Their guarantees compare against the best *fixed* arm in hindsight, so they do not address our failure, a learner that keeps a stale belief after conditions change. Our probing is a lightweight, system-level form of forced re-exploration aimed at exactly that.

## 3 Setup and threat model

- **Deployment.** BFTBrain's public code [3] with unmodified protocols and learner: 4 replicas (f = 1), 1 client and 1 coordinator on one machine (Apple M4 Pro, 48 GB). Workload: 4 KB requests in a closed loop; epochs of 1,000 sequence numbers.
- **Attacker.** Replica 0, the stable leader in all protocols except HotStuff, where the leader rotates. It delays each proposal by 20 ms, using BFTBrain's own slow-proposal fault. It knows the running protocol, since it participates in it, and it chooses when to attack. It does not forge messages or misreport features.
- **Prime.** BFTBrain models Prime as immune: the slow-proposal fault is disabled under Prime. Under attack, Prime runs at ~4,600 req/s, while every stable-leader protocol drops below 900.
- **Metric.** Throughput (req/s), averaged per phase. The attacker logs every change in its own state, so the start and end of each attack are recorded, not inferred.

## 4 The weakness: adaptation lag and bait-and-stay

**Lag (constant attack from 180 s).** BFTBrain leaves Zyzzyva immediately but takes about 10 minutes to settle on Prime. For most of that time it runs at ~1,000 req/s, about one fifth of Prime's throughput. Three mechanisms cause the lag:

1. **Forced exploration.** An untried transition is predicted as +∞, so each must be tried once, and under attack every try costs a full slow epoch.
2. **The attack is invisible under Prime.** From Prime the state looks attack-free, so the model keeps trying to leave until every exit has been tried.
3. **Stretched epochs.** Epochs have a fixed number of sequence numbers, so an attacked epoch lasts 10–50 s, and decisions slow down exactly when they matter.

**On/off attack (3 minutes on, 3 off).**

| System | Avg. throughput (req/s) |
| --- | --- |
| BFTBrain (3 runs) | 11,370 ± 411 |
| Always Zyzzyva (1 run) | 10,904 |
| Always Prime (1 run) | 4,775 |
| Ideal switcher (Prime only during attacks) | ~12,600 |

BFTBrain never reaches Prime during an attack. Adaptation buys at most 4% over always running Zyzzyva and leaves BFTBrain about 10% below an ideal switcher.

**Bait-and-stay (attack 180–1,080 s, then off).** BFTBrain settles on Prime ~10 minutes into the attack. After the attack stops, it stays on Prime for the remaining 15 minutes (~440 epochs) at 4,710 ± 73 req/s, versus ~18,000 on Zyzzyva before the attack: a 74% loss with no attack in progress. This happens in all 3 runs (settling at 820 ± 43 s). The agents' logs confirm the mechanism: every exit from Prime was tried under attack and recorded as bad, and the measured slowness under Prime stays 0 after the attack ends. BFTBrain's other model structures do not avoid the trap. A single shared model under-explores and never finds Prime (8,928 req/s under on/off). One model per target protocol falls into the same trap faster (8,345 req/s; 1 run each).

The two attacks are one mechanism under different timing: an attack shorter than the lag is never adapted to, and an attack longer than the lag strands the selector.

## 5 Defense: randomized probing with back-off

The selector cannot observe the attack under Prime, so it must test. We add a small *prober* next to BFTBrain's learner and leave the learner unchanged.

- **When to probe.** The selector is *settled* (on one protocol for ≥ 10 epochs, and the model wants to stay) and *degraded* (recent throughput below 0.5× the best throughput ever seen on any protocol). Then, after a random interval, it overrides the model for one epoch and runs the protocol with the best throughput ever seen.
- **Judge the probe.** If the probe epoch reaches ≥ 0.7× that best throughput, the attack is over: the selector stays, and the interval resets. Otherwise it returns, and the interval doubles.
- **Back-off.** The mean interval starts at 10 epochs, doubles on each failure up to 320, and is jittered uniformly by 0.5–1.5×. Back-off makes failed probes rarer the longer an attack lasts.
- **Consistency.** All four agents seed the prober's random generator identically and see the same agreed inputs, so they make the same decision without extra communication.
- **Baselines.** *Forgetting*: BFTBrain's own bounded replay buffer (last 50 samples per model), so that the stale "leaving is bad" might expire. *Dwell period*: BFTide's rule [2] re-implemented in BFTBrain.

## 6 Evaluation

**Defenses against the attacks of Section 4** (average req/s; trap = after the attack ends; original and probing: mean ± sd over 3 runs, other columns: 1 run).

| Scenario | Original | + forgetting | + dwell period | **+ probing** |
| --- | --- | --- | --- | --- |
| Trap, after the attack | 4,710 ± 73 (stuck, 3/3) | 4,740 (stuck) | 11,705 (erratic) | **13,481 ± 945** |
| On/off attack | 11,370 ± 411 | 11,457 | 6,215 | 11,376 ± 335 |
| No attack | 17,946 ± 806 | 18,744 | 12,018 | 18,404 ± 650 |

![Trap test: throughput over time, original vs. probing](figures/trap-timeline.png)

*Figure 1. Trap test (attack shaded). Both systems take ~10 minutes to settle on Prime. After the attack ends, the original stays on Prime; with probing, the first probe after the attack succeeds and the selector returns to Zyzzyva. The dips at 15–17 min are failed probes during the attack. The slow decline at the end is a single-machine artifact that also appears without any attack.*

- **Probing escapes the trap (Figure 1).** In all 3 runs, 2–3 probes fail during the attack, and the first probe after the attack ends succeeds 216 ± 22 s later (198–240 s); the selector then stays on Zyzzyva. Under on/off attacks and without an attack, probing is within noise of the original.
- **Probing has a cost during the attack.** From settling on Prime until the attack ends, failed probes lower throughput from ~4,700 to ~4,100 req/s (−13%) in this short window; back-off makes this cost shrink as the attack goes on.
- **Forgetting does not escape.** A bounded buffer drops old samples only when new ones arrive. Once the selector stays on Prime, the "leaving Prime" models receive no new samples, so the stale belief never expires.
- **The dwell period hurts everywhere.** Damping slows every switch, including switching away from a bad choice. Without an attack, an early exploratory switch to Prime was held for ~170 epochs (−30%). In the trap test it left Prime *during* the attack and wandered after it.

**Probe-aware attackers.** The attacker knows the selector probes. *Hold* attacks whenever a vulnerable protocol runs; after the selector settles, this means only during probes. *Rebait* goes quiet once the selector has settled on Prime, so a probe can succeed, and attacks again 60 s after the selector has left Prime. Both are active from 180 s to the end. The table shows throughput from when the selector first settles on Prime until 1,980 s (trap: after the attack), mean ± sd over 3 runs (hold/original: 1 run), and whether the attacker can stop attacking and keep the damage.

| Attacker | Original | + probing | Can the attacker stop and keep the damage? (original → probing) |
| --- | --- | --- | --- |
| Trap, then leave | 4,710 ± 73 | 13,481 ± 945 | Yes → **No**: back on Zyzzyva 216 ± 22 s after it stops |
| Rebait | 4,741 ± 72 | 6,833 ± 109 | Yes → **No**: each time it goes quiet, the selector escapes |
| Hold | 4,652 | 4,565 ± 87 | Yes → **No**: it must attack every probe until the end |

- **Rebait does not pay.** Without probing, the selector stays stranded once the attacker goes quiet. With probing, the selector escapes each time, and when re-attacked it returns to Prime within about a minute, because its exploration is already done. It is lured back several times, yet still averages 44% more than the original.
- **Hold is the attacker's best option, and it is harmless beyond the attack itself.** The selector stays on Prime, within 2% of the original, and Prime is the best protocol while the attack lasts. The attacker gets this only by staying present and attacking throughout.
- **Takeaway.** Without probing, bait-and-stay is asymmetric: a bounded attack (about 10 minutes) buys unbounded damage, and the attacker can leave. With probing, the damage lasts only as long as the attacker stays and attacks, and during that time the selector is on the best protocol for the ongoing attack.

## 7 Insights and future work

**Insight.** Online selectors learn from what they observe, so any condition that becomes unobservable under the chosen option, here an attack hidden by an immune protocol, can freeze a stale decision. Damping and forgetting do not help, because both are passive. What helps is *active, randomized re-testing of the abandoned option*, with back-off to bound its cost. This applies beyond BFTBrain to any adaptive system that can select an option that hides the condition it reacts to.

**Limitations.** All runs are on one machine with a shared CPU, use one attack strength (20 ms), and repeat only the key cells 3 times (baselines and fixed protocols are single runs). BFTBrain disables view change, so a slow leader is never replaced; a real deployment would replace a leader whose delay exceeds the timeout, which bounds the attack's strength but not its timing. Prime's immunity is idealized.

**Next steps.**

1. Reproduce the key runs on a multi-machine cluster, and repeat the single-run baselines.
2. **Faster recovery.** After a long attack, recovery takes ~3.5 minutes, because the probe interval grows to 160 epochs. In a first run, capping the interval at 40 instead of 320 epochs halved recovery (107 s); its cost under a long hold attack, where a lower cap means more failed probes, is still to be measured. Epochs capped in *time* rather than sequence numbers would make each failed probe cheaper.
3. **Broader attacks.** Weaker delays, other faults (in-dark, timeouts), and attackers that combine timing with data pollution.
4. **Theory.** Relate probing to non-stationary bandits, and bound the selector's regret against an attacker that controls when conditions change.

## References

1. C. Wu et al. BFTBrain: Adaptive BFT Consensus with Reinforcement Learning. NSDI 2025.
2. S. Bhujel et al. Adaptive Switching Between Leader-Based and Leaderless BFT Protocols (BFTide). Preprint, 2026.
3. BFTBrain source code, https://github.com/JeffersonQin/BFTBrain.
