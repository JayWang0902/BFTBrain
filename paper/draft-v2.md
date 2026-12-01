# Adversarial Analysis of Adaptive BFT Protocol Selection: Timing Attacks and Randomized Probing

> Working draft. Written as we go; converted to LaTeX at the end.
> Notes for us are in `> [TODO]` / `> [NOTE]` blocks. Every number cites the run folder under `results/` it came from.

## Abstract (draft)

Adaptive Byzantine fault-tolerant (BFT) systems such as BFTBrain switch among consensus protocols at run time, using online learning to pick the protocol that performs best under the observed workload and faults. Their learning formulation assumes that conditions change slowly and independently of the protocol choice. We show that an attacker who controls the timing of its behavior can exploit how this learner adapts. Using BFTBrain's own slow-proposal fault on a 4-replica deployment, we find two effects. First, BFTBrain adapts to an attack slowly (about 10 minutes in our setup), so an attacker that switches on and off faster than that is never adapted to, and adaptation brings no benefit. Second, and worse, once BFTBrain has settled on the protocol that is immune to the attack, the attack becomes invisible to it; when the attacker then stops, BFTBrain cannot tell and stays on the slow immune protocol, losing about 73% of attainable throughput with no further attack. An attacker can thus "bait" the selector into a slow protocol with a bounded amount of attack and leave it there. We trace both effects to the learner's design: forced exploration of untried transitions, measurements that carry no attack signal under the immune protocol, and no mechanism to re-check a decision once made. We then propose randomized probing with back-off: once settled, the selector occasionally tries the best attack-free protocol for one epoch at a random time. We compare it with forgetting (a bounded replay buffer) and a BFTide-style dwell period. Probing is the only one of the three that escapes the trap (back on the fast protocol about 3.5 minutes after the attack ends, versus never), matches the original under short on/off attacks, and costs nothing without an attack; forgetting stays stranded, and the dwell period lowers throughput in all three scenarios, by about 30% even without an attack.

## 1 Introduction

No single BFT protocol is best under all conditions: protocols with a fast path excel when all replicas respond, while protocols that bound the leader's influence hold up when the leader is slow or malicious. Adaptive systems exploit this by switching protocols at run time. BFTBrain [1] frames the choice as a contextual multi-armed bandit: at the end of each epoch, replicas agree on measured features (workload and fault indicators) and a learned model picks the protocol with the highest predicted throughput for the next epoch.

The bandit formulation rests on an explicit assumption. In the authors' words, "the current choice of protocol does not affect the pattern of workloads and faults in future epochs" [1]. A Byzantine replica is not bound by this assumption: it knows which protocol is running and can change its behavior accordingly.

This paper asks whether the adaptation mechanism itself becomes an attack surface. The story has three steps.

**The weakness: adaptation lag.** When conditions change, BFTBrain does find the right protocol, but slowly. Under a slow-leader attack it takes about 10 minutes to settle on Prime, at roughly one fifth of Prime's throughput in the meantime (Section 5). The causes are in its design: every untried protocol transition must be tried once, the attack becomes invisible under Prime so the learner keeps trying to leave, and epochs stretch when the system is slow.

**Why an attacker makes it worse.** The lag is a general limitation: any fast change in conditions triggers it. BFTBrain's own dynamic experiments change conditions every 20–30 minutes, where a 10-minute lag is tolerable. An attacker, however, chooses when conditions change. It can toggle its behavior just as the learner finishes adapting, attack only while a vulnerable protocol runs (so the learner's choice and the "environment" become correlated, which a contextual bandit cannot represent), and hide behind the immune protocol. The adversary is the worst case of a non-stationary environment. Even a simple attacker that switches on and off every 3 minutes, shorter than the lag, means BFTBrain never adapts to the attack: it performs the same as always running the fastest attack-free protocol and 13% below an ideal switcher (Section 6).

**The attack that works: bait-and-stay.** Our starting hypothesis was a *bait-and-stay* attack: the attacker pushes the selector onto a worse protocol and then stops, while the selector stays there. With short attacks this does not happen: BFTBrain has not yet settled when the attack ends, sees the slowness disappear, and returns to the best protocol within seconds (Section 6.1). With an attack longer than the adaptation lag it does happen (Section 6.2). BFTBrain settles on Prime, the protocol the attack cannot slow down, and by then it has tried every exit from Prime under attack and learned that leaving is bad. Under Prime the measured proposal slowness is always zero, attack or not, so when the attacker stops nothing in BFTBrain's state changes, and it stays on Prime at ~4,800 req/s instead of ~18,000 on Zyzzyva. Its exploration only covers *untried* transitions, so nothing makes it re-check. The two outcomes are one mechanism under different attack timing: an attack shorter than the lag is never adapted to; an attack longer than the lag leaves the system stranded.

**The fix: let the selector find out that an attack has ended.** Under the immune protocol the attack cannot be observed, so better measurement cannot help; the selector has to test. Our main contribution is randomized probing with back-off: after settling on a protocol chosen under attack, the selector occasionally runs one short epoch on the best attack-free protocol, stays if it is fast, and otherwise returns and doubles the interval. Probing changes what the attacker must do: without it, one long attack strands the selector for good and the attacker can leave; with it, the attacker must stay and attack every probe, and the moment it leaves, the selector returns. We compare with simple forgetting (a bounded replay buffer) and BFTide's dwell period [2]. Probing escapes the trap and costs nothing otherwise. Against two probe-aware attackers, the best the attacker can do is keep the selector on Prime, the best protocol under attack, by staying present and attacking every probe; forgetting does not escape, because the stale "leaving is bad" samples are never replaced by new ones, and the dwell period slows every switch, including the switches away from a bad choice (Section 7).

Contributions:

1. A measurement of BFTBrain's adaptation lag under a slow-leader attack and its causes.
2. Two attacks that exploit it: an on/off attacker faster than the lag removes the benefit of adaptation, and a bait-and-stay attacker strands the selector on a slow protocol after the attack ends (−73% throughput with no further attack).
3. Randomized probing with back-off for online protocol selection, evaluated against both attacks, two probe-aware attackers and the no-attack case, and compared with forgetting and a BFTide-style dwell period. [TODO: repeats.]

> [NOTE] Contribution framing agreed with the professor: (1) validation, (2) attack evaluation, (3) improvement; (3) is the main contribution.

## 2 Background: how BFTBrain selects a protocol

BFTBrain runs one of six protocols at a time: PBFT, Zyzzyva, CheapBFT, SBFT, HotStuff and Prime. Execution is divided into epochs of a fixed number of sequence numbers (1,000 in our configuration). At the end of each epoch:

1. **Measure.** Each replica reports features: request size, fast-path frequency, messages received per slot, and proposal slowness (the average interval between consecutive proposals), plus protocol properties (fast path, leader rotation).
2. **Agree.** Learning agents exchange reports through a validated consensus step and take the median of each field, so up to f lying agents cannot move a value outside the honest range.
3. **Predict.** For the current protocol `p`, a separate random-forest model for each transition `(p → q)` predicts the throughput of switching to `q` given the current features. Each model is trained on a bootstrap resample of its history, which gives Thompson-sampling-style exploration.
4. **Choose.** The protocol with the highest prediction runs the next epoch. A transition with no data yet is predicted as +∞, so every untried transition is tried once before the model is trusted.

Two details matter for this paper. First, the reward observed for an epoch is its throughput, so an attacked epoch both records a low reward and takes longer to complete. Second, BFTBrain's implementation of Prime disables the slow-proposal fault (`fault-override` in `config/config.prime.yaml`), modeling Prime's resistance to slow leaders; as a side effect, proposal slowness measured under Prime is zero even while an attack is ongoing.

## 3 Threat model

- **System.** n = 3f + 1 replicas with f = 1. One replica (replica 0) is malicious.
- **Knowledge.** The malicious replica knows the currently running protocol. This is inherent: a replica must run the current protocol to participate, and the switching decision is reached by all replicas' learning agents, including its own.
- **Capability.** It delays its own proposals when it is the leader. It does not forge messages, break cryptography, or misreport features to the learning agents (data pollution is studied in [1] and excluded here so that any effect comes from timing alone).
- **Leadership.** Replica 0 is the stable leader in PBFT, Zyzzyva, CheapBFT, SBFT and Prime, and leads about one quarter of the time in HotStuff (rotating leader).
- **Budget.** [TODO: finalize] Maximum delay per proposal, bounded by a realistic view-change timeout; and a maximum fraction of wall-clock time during which the attack is on.

> [NOTE] BFTBrain's configs disable view change, so a slow leader is never replaced. A real deployment would replace a leader that exceeds the timeout; our delay bound stands in for this.

## 4 Experimental setup

- **Code.** BFTBrain public code base [3], unmodified protocols and learning algorithm. Local changes: learning-agent start-up race fix, local heap size and JDK path, scripts for unattended runs (`scripts/pilot_run.sh`) and per-minute summaries (`scripts/analyze_pilot.py`).
- **Hardware.** One laptop (Apple M4 Pro, 12 cores, 48 GB); 4 replicas, 1 client and 1 coordinator on localhost.
- **Workload.** BFTBrain's row-1 setting: 4 KB requests, closed loop with 100 clients.
- **Learning.** Default per-transition ("quadratic") random-forest models, 5 warm-up epochs.

> [TODO] Repeat key runs on a multi-machine cluster (CloudLab) if access is granted; single-machine numbers are not comparable in absolute terms to [1].

## 5 Validation: does BFTBrain react to the attack?

We ran BFTBrain with learning enabled, no attack for the first part of the run, and a constant slow-proposal attack afterwards. These runs are single and qualitative.

**Pilot 2: 20 ms delay, attack from 180 s, 800 s total** (`results/pilot-2`, config `exp/pilot/pilot2-20ms.yaml`).

| Time | BFTBrain's behavior | Throughput (req/s) |
| --- | --- | --- |
| 0–60 s | Explores all six protocols | ~13,800 |
| 60–180 s | Settles on Zyzzyva | ~19,000–20,000 |
| 180–660 s | Attack on; tries PBFT, SBFT, CheapBFT, Zyzzyva, HotStuff in turn | ~700–1,300 |
| 660–765 s | Alternates Prime → another protocol → Prime | ~1,300–2,600 |
| 765–800 s | Stays on Prime | ~4,600 |

Throughput per protocol while under attack (`results/pilot-2`):

| Protocol | Avg throughput (req/s) | Epochs | Reason |
| --- | --- | --- | --- |
| Prime | 4,628 | 24 | Fault disabled by design |
| HotStuff | 2,791 | 12 | Replica 0 leads ~1/4 of the time |
| Zyzzyva | 866 | 15 | Replica 0 is the stable leader |
| CheapBFT | 805 | 7 | Same |
| SBFT | 798 | 12 | Same |
| PBFT | 764 | 8 | Same |

**Pilot 1: 100 ms delay, attack from ~360 s** (`results/pilot-1`, config `exp/pilot/pilot-adaptive-attack-half.yaml`). Stable-leader protocols fell from ~20,000 to ~187 req/s, HotStuff to ~730 and Prime stayed at ~4,800. Each attacked epoch lasted ~53 s, so BFTBrain made only 10 decisions in ~6.5 minutes; it reached Prime once and left after one epoch.

**Findings.**

1. *The attack changes which protocol is best.* Zyzzyva is best without attack (~20,000 req/s); Prime is best under attack (~4,600 vs. ≤2,800 for all others). Adaptation is therefore needed, and fixed-protocol baselines face a real trade-off.
2. *BFTBrain reacts and eventually converges.* It leaves Zyzzyva as soon as the attack starts and ends on Prime; it is not permanently misled.
3. *Convergence is slow.* It took about 585 s (~10 min) from attack onset to settling on Prime, with throughput around 1,000 req/s for most of that time, about one fifth of Prime's.
4. *Three mechanisms cause the lag.*
   - **Forced exploration.** Every untried transition is predicted as +∞ and must be tried once; under attack, each try costs a full slow epoch.
   - **Attack invisible under Prime.** Measured proposal slowness under Prime is 0 (learning-agent logs), so from Prime the state looks attack-free and the model favors leaving; it alternates out of Prime until every exit has been tried.
   - **Stretched epochs.** Epochs are a fixed number of sequence numbers, so when throughput drops, each epoch takes longer and decisions slow down exactly when they matter (10–13 s per epoch at 20 ms, ~53 s at 100 ms).
5. *Attack strength.* Locally, even 20 ms reduces stable-leader throughput ~25x. Later experiments add smaller delays.

> [NOTE] Pilot 1's first attempt (`results/pilot-1-failed`) stalled after one epoch because three learning agents crashed on start-up (race creating `data/`); fixed in `code/learning/learning_agent.py`.

## 6 Attack evaluation

Two attack timings, one mechanism: an attack shorter than the adaptation lag is never adapted to (6.1); an attack longer than the lag, then stopped, strands the selector on the slow immune protocol (6.2). Section 6.3 checks whether BFTBrain's other model structures avoid either.

### 6.1 Short on/off attacks: adaptation brings no benefit

**Design.** Slow-proposal attack (20 ms) on for 3 minutes, off for 3 minutes, over ~15 minutes. Three runs: BFTBrain (adaptive), fixed Zyzzyva (best without attack), fixed Prime (immune, slower without attack). Reference: an *ideal switcher* that runs Prime exactly while the attack is on and Zyzzyva otherwise.

**Results** (single runs; `results/phase2-adaptive`, `results/phase2-fixed-zyzzyva`, `results/phase2-fixed-prime`; configs `exp/pilot/phase2-onoff-*.yaml`; `scripts/analyze_phase2.py`). Throughput in req/s from the coordinator's 3-second samples, excluding the first 60 s.

| Run | Average | Off 60–180 s | On 180–360 s | Off 360–540 s | On 540–720 s | Off 720–900 s |
| --- | --- | --- | --- | --- | --- | --- |
| BFTBrain (adaptive) | 10,930 | 20,189 | 1,021 | 16,830 | 1,124 | 18,703 |
| Fixed Zyzzyva | 10,904 | 19,454 | 868 | 18,307 | 862 | 17,995 |
| Fixed Prime | 4,775 | 4,798 | 4,787 | 4,796 | 4,764 | 4,739 |
| Ideal switcher (computed: better fixed protocol per phase) | ~12,600 | | | | | |

**Findings.**

1. *Adaptation brought no gain.* BFTBrain matched always running Zyzzyva (10,930 vs. 10,904) and fell 13% short of the ideal switcher.
2. *It never adapted to the attack.* In both 3-minute attacks it cycled through CheapBFT, SBFT, PBFT, HotStuff and Zyzzyva (Prime ≤4% of attacked time) at ~1,000 req/s, versus ~4,780 for Prime: a 4.5x gap during attacks.
3. *It recovered quickly when the attack stopped,* returning to Zyzzyva within seconds. It had not settled on Prime, so it was running a protocol on which the end of the attack is visible (proposal slowness drops).
4. *Prime is unaffected by the attack* (~4,780 with and without it).

### 6.2 Long attack, then stop: the selector is stranded (bait-and-stay)

**Design.** Default BFTBrain (`quadratic` models). No attack for 180 s; attack (20 ms) from 180 s to 1,080 s (15 minutes, longer than the ~10-minute lag); no attack from 1,080 s to the end (~1,400 s). `results/phase3-trap-quadratic`, config `exp/pilot/phase3-trap-test.yaml`, per-minute summary from `scripts/analyze_pilot.py`.

| Time | Attack | BFTBrain's protocol | Throughput (req/s) |
| --- | --- | --- | --- |
| 60–180 s | Off | Zyzzyva (98–99%) | ~17,000–20,000 |
| 180–780 s | On | Cycles through PBFT, SBFT, CheapBFT, Zyzzyva, HotStuff, briefly Prime | ~840–1,500 |
| 780–1,080 s | On | Prime (100%) | ~4,800 |
| 1,080–1,400 s | **Off** | **Prime (100%), ~150 epochs, never leaves** | ~4,670–4,810 |
| 1,080–2,000 s (second run) | **Off** | **Prime (100%), ~440 epochs, never leaves** | ~4,760–4,810 |

**Findings.**

1. *BFTBrain settles on Prime about 600 s after the attack starts* (consistent with Section 5's ~585 s).
2. *After the attack stops, it stays on Prime* for the remaining ~5 minutes, at ~4,800 req/s instead of ~18,000 on Zyzzyva (Section 6.1's attack-free phases): **about 73% of attainable throughput lost with no attack in progress.**
3. *Mechanism.* Under Prime the measured proposal slowness is always 0. While under attack, BFTBrain tried each exit from Prime and was attacked each time (~840 req/s), so its models learned that leaving Prime from this state is bad. When the attack stops the state is unchanged, so the prediction is unchanged. Its exploration only forces *untried* transitions, and all exits have been tried, so nothing makes it re-check. A second run with a 15-minute post-attack window (`results/phase3-trap-quadratic-long`) reproduces this: Prime from ~780 s, and after the attack stops at 1,080 s BFTBrain stays on Prime until the end of the run at ~2,000 s (~15 minutes, ~440 epochs, ~4,790 req/s, no other protocol chosen). That the attack really stops is not observable under Prime by construction; the same schedule mechanism switched the attack off correctly in the Section 6.1 runs.

**Interpretation.** This is the bait-and-stay attack of our original hypothesis, and it works against default BFTBrain once the attack outlasts the adaptation lag. Projection (not measured): over one hour, an attacker active for the first ~10 minutes leaves BFTBrain at ~4,800 req/s for the remaining ~50; fixed Zyzzyva under the same attack would average roughly 16,000, so adaptive selection would be about 4x worse than a fixed protocol at equal attack budget. [TODO: measure a long run.]

### 6.3 Other model structures do not avoid it

BFTBrain also implements a `single` model (one model over state and action) and a `multi` model (one model per target protocol), which share experience across transitions. Same on/off attack as 6.1 (`results/phase3-diag-single`, `results/phase3-diag-multi`; agents run with `LEARNING_MODEL=single|multi`).

| Model | Average | Without attack | During attacks | Last phase (attack off) |
| --- | --- | --- | --- | --- |
| `quadratic` (default, 36 models) | 10,930 | Zyzzyva | Cycles, never settles | Zyzzyva, 18,703 |
| `single` (1 model) | 8,928 | CheapBFT (never finds Zyzzyva) | Stays on CheapBFT, never tries Prime | CheapBFT, 13,836 |
| `multi` (6 models) | 8,345 | Zyzzyva | Finds Prime in the 2nd attack, alternates | **Stays on Prime, 4,794** |

- `single` under-explores: without forced exploration of untried actions it locks onto an early choice, both with and without attack.
- `multi` learns Prime faster (second attack) and then falls into the same trap as 6.2 within a 3-minute window. Agent logs (`results/phase3-diag-multi/agent-data`) show every exit from Prime was recorded with proposal slowness 0; exits to Zyzzyva, CheapBFT, SBFT and PBFT all scored ~840, HotStuff 2,848 once and 10,304 once (the latter early, before the attack).
- So sharing experience across transitions trades slow adaptation for under-exploration or a faster route into the trap; it does not remove the problem.

> [NOTE] First attempt at the fixed runs set `checkpoint-size` to 10^9 to stop switching. That also disables checkpoint cleanup, and throughput decayed over the run (`results/phase2-fixed-*-invalid-nocheckpoint`). Rerun with `switching.debug-sequence: [<protocol>]` and normal checkpoints.

## 7 Defenses

> [TODO: Phase 3] Done: probing, forgetting, dwell; matrix in 7.2. Probe-aware attackers in 7.3. Open: time-capped epochs, probe tuning, repeats.

The core problem is that under the immune protocol the attack cannot be observed, so the selector cannot tell when it ends. Measuring better does not help; the selector has to test.

| Approach | Idea | Role | Priority |
| --- | --- | --- | --- |
| Randomized probing with back-off | After settling on a protocol chosen under attack, occasionally run one epoch on the best attack-free protocol; stay if fast, otherwise return and double the interval; probe times randomized | Ours (core) | 1 |
| Time-capped epochs | Cap epoch duration (e.g., 2 s) so an attacked epoch, and thus a failed probe, costs little; also speeds the initial adaptation | Ours | 2 |
| Forgetting | Bounded replay buffer (`--replay-buffer`, already in BFTBrain) so "leaving is bad" eventually expires | Baseline | 3 |
| Dwell period (BFTide [2]) | Stay ≥ k epochs after a switch, double k after rapid re-switching | Baseline | 4 |
| Dropped: attack memory | A feature remembering recent slowness would keep the selector on Prime longer, making the trap worse | — | — |
| Deprioritized: shared models | Section 6.3: under-explores or reaches the trap faster | — | — |

**What probing changes for the attacker.** Without probing, the attacker can attack once, long enough to strand the selector, and leave. With probing, it must stay present and attack every probe; if it does, staying on Prime is the correct choice (the attack is ongoing), and if it leaves, the next probe succeeds and the selector returns. Random probe times prevent a schedule the attacker could exploit, but they do not make holding expensive: being ready costs the attacker nothing, and back-off makes probes rarer (Section 7.3).

**Evaluation plan.** Systems: original BFTBrain; + forgetting; + BFTide dwell; + probing; + probing and time-capped epochs. Scenarios: (1) the trap test of 6.2 (key metric: time to return to Zyzzyva after the attack ends); (2) the on/off attack of 6.1; (3) no attack (probe overhead); (4) probe-aware attackers (Section 7.3).

### 7.1 First result: probing on the trap test

Same trap test as Section 6.2 (attack 180–1,080 s, then off; `results/phase3-trap-probe`; agents run with `--probe 1`, defaults: settled after 10 epochs on one protocol, degraded below 0.5x the best throughput seen, probe succeeds above 0.7x, mean interval 10 epochs doubling to at most 320, uniform jitter 0.5–1.5x). Attack start and end are taken from the attacker's own log (`[ATTACK STATE]` lines), not inferred.

| Time | Event |
| --- | --- |
| 180 s | Attack on (attacker log) |
| 803 s | Settled on Prime |
| 846, 930, 1,023 s | Probes to Zyzzyva while attacked: 848, 754, 756 req/s → fail, interval doubles |
| 1,080 s | Attack off (attacker log) |
| 1,289 s | Probe to Zyzzyva: 17,848 req/s → success; stays on Zyzzyva to the end (2,000 s) |

- **Recovery:** back on Zyzzyva 209 s after the attack ended, versus never within 15 minutes without probing (Section 6.2).
- **Cost under attack:** three failed probes, each one attacked epoch (~10 s); throughput while settled on Prime fell from ~4,800 to ~3,800 req/s in the minutes with a probe. Back-off makes probes sparser the longer the attack lasts.
- **Trade-off:** by the end of the attack the mean interval had grown to 160 epochs, which bounds how quickly the selector notices the end of a long attack. A cap of 40 instead of 320 halves recovery (Section 7.4). [TODO: time-capped epochs would make each failed probe cheaper and allow a lower cap.]
- **Observation (not caused by probing):** Zyzzyva throughput drifted from ~19,000 to ~13,000 req/s over the last ~12 minutes, while the agents' per-epoch training time grew from 27 to 57 ms as the replay buffer grew; four agents and six JVMs share one CPU. The original BFTBrain shows the same drift without any attack (Section 7.2), so it is an artifact of the single-machine setup, not of probing.

### 7.2 Comparison with forgetting and a dwell period

Each system ran in three scenarios (`scripts/run_phase3_matrix.sh`, results in `results/p3-*` and `results/p3-summary.txt`):

- **Trap:** attack 180–1,080 s, then off until 2,000 s (as in 6.2).
- **On/off:** 3 minutes on, 3 off, for 900 s (as in 6.1).
- **No attack:** 900 s with the attacker never active.

Baseline settings:

- **Forgetting:** `--replay-buffer 50`, BFTBrain's own option; each model keeps only its last 50 samples.
- **Dwell period:** our implementation of BFTide's rule (`--dwell 1`). A switch is taken only if the model proposes the same target twice in a row and at least k epochs have passed since the last switch. k starts at 5, doubles (up to 80) after a switch within 2k epochs, and resets after 4k epochs without a switch.

When probing or the dwell rule overrides the model, we clear BFTBrain's "exploring" mark on the overridden transition, so the override does not block that transition forever.

**Trap test** (average throughput in req/s; attack ends at 1,080 s).

| System | During attack (180–1,080 s) | After attack (1,080–2,000 s) | Protocol after the attack | Run |
| --- | --- | --- | --- | --- |
| Original | 2,344 | 4,791 | Prime throughout | `phase3-trap-quadratic-long` |
| + forgetting | 2,530 | 4,740 | Prime throughout | `p3-trap-forget` |
| + dwell period | 1,621 | 11,705 | Leaves Prime during the attack (~900 s, onto attacked CheapBFT); after it, wanders across five protocols, spends ~3 more minutes on Prime (1,560–1,800 s), and settles on Zyzzyva only at ~1,920 s | `p3-trap-dwell` |
| + probing | 2,163 | 13,908 | Zyzzyva from 1,289 s on | `phase3-trap-probe` |

**On/off attack** (average from 60 s).

| System | Average (req/s) | Run |
| --- | --- | --- |
| Original | 10,930 | `phase2-onoff-adaptive` |
| + forgetting | 11,457 | `p3-onoff-forget` |
| + dwell period | 6,215 | `p3-onoff-dwell` |
| + probing | 11,371 | `p3-onoff-probe` |
| Reference: fixed Zyzzyva / ideal switcher | 10,904 / ~12,600 | Section 6.1 |

**No attack** (average from 60 s; the last column shows the drift of the last 3 minutes).

| System | Average (req/s) | 720–900 s | Run |
| --- | --- | --- | --- |
| Original | 17,016 | 13,357 | `p3-noattack-orig` |
| + forgetting | 18,744 | 16,722 | `p3-noattack-forget` |
| + dwell period | 12,018 | 13,998 | `p3-noattack-dwell` |
| + probing | 17,694 | 15,226 | `p3-noattack-probe` |

Findings:

- **Forgetting does not escape the trap, as predicted.** A bounded buffer only drops old samples when new ones arrive for the same transition. Once the selector stays on Prime, the (Prime→Zyzzyva) model gets no new samples, so its last memory, "leaving is bad", never expires. Under short on/off attacks and without an attack it behaves like the original, within single-run noise.
- **The dwell period escapes, but at a cost everywhere.** Damping slows every switch, including switches away from a bad choice:
  - Without an attack, an early exploratory switch to Prime (at epoch 211) was held for about 170 epochs, which costs ~30%.
  - Under on/off attacks it averaged 6,215 req/s: it switched only 13 times, so it neither tracked the attacks nor came back between them.
  - In the trap test it left Prime during the attack and later picked Prime again without an attack, because its exploration is delayed rather than removed.
- **Probing is the only one that escapes the trap without a cost elsewhere.** It averages 13,908 req/s after the attack, including the 209 s it takes to notice that the attack has ended, versus ~4,800 for the original and forgetting. Under on/off attacks and without an attack it matches the original (+4%).
- **Drift.** Throughput falls in the last minutes of every no-attack run, the original included, so the drift comes from the setup (shared CPU, growing training cost), not from any defense.

> [NOTE] All single runs; differences of ~2,000 req/s or less (e.g., forgetting vs. original without an attack) are within what we have seen between repeats. Repeats of the original and probing columns, and a lower probe cap, are in Section 7.4.

### 7.3 Probe-aware attackers

The attacker knows the selected protocol and knows that the selector probes. We test two strategies, both present from 180 s to the end (2,000 s), against the original and against probing (`exp/pilot/phase3-hold.yaml`, `phase3-rebait.yaml`; `SlowProposalFault`, which also logs the attacker's cost: the time its delay was actually applied).

- **Hold:** attack whenever a vulnerable protocol runs. Under Prime the delay has no effect anyway, so after the selector settles this attacker only acts during probes.
- **Rebait:** attack until the selector has stayed on Prime for 60 s, then go quiet (letting probes succeed); once the selector has been off Prime for 60 s, attack again. Without probing this is the trap test with an attacker that leaves as soon as the trap closes; with probing it lures the selector back every time it escapes.

Average throughput (req/s) after the selector first settles on Prime (780–1,980 s), and the attacker's cost after that point:

| Attacker | Original | + probing | Attacker's cost after settling (original → probing) | Runs |
| --- | --- | --- | --- | --- |
| Trap, then leave (6.2, 7.1) | ~4,800 | 13,908 (after the attack) | 0 → 0 | `phase3-trap-quadratic-long`, `phase3-trap-probe` |
| Rebait | 4,774 | 6,884 | 0 → ~260 s (22% of the time) | `p3-rebait-orig`, `p3-rebait-probe` |
| Hold | 4,652 | 4,441 | 18 s → ~67 s (5 failed probes) | `p3-hold-orig`, `p3-hold-probe` |

- **Rebait, original:** the selector settles on Prime after ~12 minutes of attack; the attacker goes quiet and never needs to attack again (its total cost stays at 525 s), and the selector stays on Prime to the end.
- **Rebait, probing:** after each quiet period the next probe succeeds and the selector returns to Zyzzyva; when the attack resumes, it is back on Prime within about a minute, because the transitions it must try were all tried during the first adaptation. It was lured back 4–5 times and still averages 44% more than the original, while the attacker has to keep paying.
- **Hold, probing:** five failed probes, rarer as the interval doubles; throughput 6% below staying on Prime. This is the attacker's best strategy against probing, and it keeps the selector on Prime, which is the best protocol while the attack lasts.
- **Takeaway:** with probing, none of the attackers we tested pushes the selector below the best protocol under attack. The attacker cannot leave without the selector returning.
- **A first rebait version failed** (`p3-rebait1-*`). It went quiet at *any* visit to Prime, and BFTBrain's brief exploratory visits to Prime (about one epoch a minute) kept resetting it, so it never attacked long enough to strand the selector (both systems averaged ~9,500–12,000). To strand the selector, an attacker must keep attacking until the selector has truly settled.

> [NOTE] Single runs (rep 1). Means over 3 runs are in Section 7.4; they confirm every conclusion here. The hold/original attack time (18 s) comes from BFTBrain's own brief exploratory visits off Prime, which hold also attacks; the dedicated run shows that the original loses about as much to these as probing loses to failed probes.

### 7.4 Repeats

Three runs of each key cell (rep 1 is the run of Sections 6–7.3; reps 2–3 are `results/p3-<scenario>-<system>-r2/-r3`). Mean ± standard deviation; computed by `scripts/analyze_repeats.py`.

| Scenario (metric) | Original | + probing |
| --- | --- | --- |
| Trap: throughput after the attack (1,080 s–end) | 4,710 ± 73 (stuck in 3/3) | 13,481 ± 945 |
| Trap: time to return to Zyzzyva after the attack | never (3/3) | 216 ± 22 s (198–240) |
| Trap: settled on Prime at | 820 ± 43 s | 838 ± 25 s |
| On/off attack: average from 60 s | 11,370 ± 411 | 11,376 ± 335 |
| No attack: average from 60 s | 17,946 ± 806 | 18,404 ± 650 |
| Rebait: throughput from settling to 1,980 s | 4,741 ± 72 | 6,833 ± 109 |
| Rebait: attacker's effective attack time after settling | 14 ± 5 s | 293 ± 42 s |
| Hold: throughput from settling to 1,980 s | 4,652 (1 run) | 4,565 ± 87 |
| Hold: attacker's effective attack time after settling | 18 s (1 run) | 67 ± 15 s |

- **Every conclusion holds in all three runs.** The original is stranded in 3/3 trap runs; probing escapes in 3/3, always at the first probe after the attack ends.
- **On/off: BFTBrain vs. fixed Zyzzyva.** With three runs BFTBrain averages 11,370, 4% above fixed Zyzzyva (10,904, 1 run) and ~10% below the ideal switcher (~12,600). The claim "adaptation brings no benefit" becomes "almost none".
- **Run-to-run spread is ~3–7% of the mean** (larger in the no-attack and post-attack windows, where the single-machine drift dominates). Differences smaller than this, e.g. probing vs. original without an attack (+3%), are not significant.
- **Probing's cost during the attack.** Between settling on Prime and the end of the attack, failed probes lower throughput from ~4,700 to ~4,100 req/s (`settle→1,080 s`: original 4,796 / 4,659 / 4,665, probing 4,270 / 4,074 / 3,955), with 2–3 failed probes per run. Under hold the cost over 19 minutes is −2% versus the original, because back-off spaces the probes out.
- **Lower probe cap** (`p3-trap-probe40`, `--probe-cap 40`, 1 run): recovery 107 s, 16,465 req/s after the attack, same cost during the attack in this window (3 failed probes; the cap binds only later in a long attack). Not yet tested under hold, where a lower cap means more failed probes.

## 8 Related work

- **BFTBrain** [1]: contextual bandit over six protocols; evaluates fixed, scheduled and randomized faults and data pollution (slight: only SBFT's reward inflated; severe: all values random). None of its adversaries reacts to the selected protocol.
- **BFTide** [2]: switches between leader-based (HotStuff) and leaderless (FIN) protocols, and addresses several causes of slow or unstable switching, but by stepping away from online learning:
    - An offline-trained DQN (trained in a simulator calibrated to testbed measurements) replaces online exploration, so there is no "try every transition" phase; the cost is that the policy only knows conditions it was trained on.
    - Anti-thrashing rules: a node votes for a switch only if the same target is proposed in two consecutive windows and at least five windows have passed since the last switch; this dwell period doubles after a rapid re-switch. The reward also penalizes switching.
    - Switching is embedded in normal operation, with no separate consensus round per switch.
    - Under leader delay at 120 KB/s it reports latency of 7.53 s vs. 12.87 s for HotStuff and 26.41 s for BFTBrain (§6.5), consistent with our observation that BFTBrain adapts slowly. It attributes the gap to in-band switching and a latency-aware reward, without an ablation.
    - Its network adversary tracks the current leader, not the selected protocol; no attack budget; no analysis of an attacker who times changes or reacts to the selection. It notes that a badly set threshold makes the policy oscillate, without a stability analysis.
    - [NOTE] Read up to about three quarters of the HTML version; finish reading before submission.
- **Adapt** (Bahsoun, Guerraoui, Shoker): supervised protocol selection; BFTBrain's main baseline. [TODO: read]
- **AutoPilot**: RL-based tuning of BFT parameters with resilience to adversarial manipulation of learning. [TODO: read and position]
- **Adversarial bandits** (e.g., EXP3): theory for bandits whose rewards are chosen by an adaptive adversary. [TODO: one paragraph]

> [NOTE] Novelty wording: not "first protocol-dependent attack" (BFTBrain's SBFT pollution and BFTide's leader tracking are partly dependent), and not "dwell period" (BFTide). Ours: the adaptation lag of online protocol selection as an attack surface, its causes, and defenses that keep online learning (unlike BFTide's offline policy) while making it robust.

## 9 Limitations

- Single machine: no real network delay and shared CPU.
- Pilot and Phase 3 results are single runs.
- Time-capped epochs are not yet evaluated; only two probe-aware strategies were tested.
- View change disabled in BFTBrain; delay bound stands in for it.
- Prime's immunity is idealized in BFTBrain (fault fully disabled).

## References

1. C. Wu et al. BFTBrain: Adaptive BFT Consensus with Reinforcement Learning. NSDI 2025. arXiv:2408.06432.
2. S. Bhujel et al. Adaptive Switching Between Leader-Based and Leaderless BFT Protocols. Preprint, 2026. arXiv:2609.31388.
3. BFTBrain source code. https://github.com/JeffersonQin/BFTBrain
