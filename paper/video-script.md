# Video script (≤ 10 minutes)

Spoken text is ~1,000 words: about 7.5 minutes at a normal pace (~135 words per minute), 8.5 at a slow one, which leaves time for pauses and slide changes. Each section lists the slide, the time budget, and what to say. Numbers match `paper/final-report.md`. Speaker split is a suggestion: Jay takes the problem and the attack (slides 1–6), David takes the defense and the conclusions (slides 7–12).

---

## Slide 1 — Title (0:00–0:20) · Jay

**On screen:** title, names.

> Hi, we're Jay Wang and David Jiang. Our project is an adversarial analysis of adaptive BFT protocol selection: we show that the learning that makes adaptive BFT systems adaptive is itself an attack surface, and we propose a simple fix.

## Slide 2 — The problem (0:20–1:10) · Jay

**On screen:** two protocols side by side. Zyzzyva: fast when everyone behaves. Prime: slower, but robust to a slow leader.

> No BFT protocol is best everywhere. Zyzzyva has a fast path and wins when every replica behaves. Prime bounds how much a leader can slow things down, so it's slower normally but holds up when the leader is malicious.
>
> So adaptive systems switch protocols at run time. BFTBrain learns online which protocol is best under the current conditions. After each epoch, the replicas agree on measured features, like how slowly the leader is proposing, and a learned model picks the next protocol.

## Slide 3 — Why it matters (1:10–1:50) · Jay

**On screen:** the quote from the BFTBrain paper: "the current choice of protocol does not affect the pattern of workloads and faults in future epochs."

> The learner assumes that its own choice doesn't affect the faults it will see. But a Byzantine replica isn't bound by that. It always knows which protocol is running, and it decides when to misbehave. So the question we ask is: can an attacker steer the selector? If it can, adaptivity, the feature meant to make the system robust, becomes a way to hurt it.

## Slide 4 — Setup (1:50–2:20) · Jay

**On screen:** 4 replicas, replica 0 is the attacker (the leader), 20 ms delay per proposal; one machine.

> We use BFTBrain's own code and its own slow-proposal fault: replica 0, the leader, delays every proposal by 20 milliseconds. It doesn't forge messages or lie about features; it only chooses *when* to attack. Under attack, Prime runs at about 4,600 requests per second, and every other protocol drops below 900.

## Slide 5 — The weakness: adaptation lag (2:20–3:20) · Jay

**On screen:** "~10 minutes to settle on Prime" and the three causes as short bullets.

> First finding: BFTBrain does adapt, but slowly. It takes about 10 minutes to settle on Prime. Three reasons. One, forced exploration: every untried transition must be tried once, and under attack each try is a slow epoch. Two, from Prime the attack is invisible, so the model keeps trying to leave. Three, epochs are a fixed number of requests, so an attacked epoch lasts tens of seconds, and decisions slow down exactly when they matter.
>
> An attacker can exploit this lag in two ways. If it switches on and off faster than the lag, BFTBrain never catches up and does about the same as never adapting. But the second way is worse.

## Slide 6 — Bait-and-stay (3:20–4:40) · Jay

**On screen:** Figure 1, the original (orange) line only; attack period shaded.

> Here the attacker attacks for about 15 minutes, long enough for BFTBrain to settle on Prime, and then stops. Look at what happens after the shaded region: nothing. BFTBrain stays on Prime at about 4,700 requests per second, instead of about 18,000 on Zyzzyva. That's a 74% loss with no attack going on, and it happened in all three of our runs.
>
> Why? Under Prime, the measured leader slowness is zero whether or not the attacker is active. And during the attack, BFTBrain tried every way out of Prime and got hit each time, so it learned that leaving is bad. When the attack stops, its view of the world doesn't change, so its decision doesn't change. We also checked BFTBrain's other model structures; they don't avoid this.
>
> So this is a bounded attack, about 10 minutes, that buys unbounded damage. The attacker can just leave.

## Slide 7 — Key insight (4:40–5:20) · David

**On screen:** "You can't measure what the immune protocol hides. You have to test."

> The key insight is that measuring better can't fix this. Under the immune protocol there is nothing to measure. The selector has to *test*: occasionally go back to the fast protocol and see whether it's still under attack.

## Slide 8 — Defense: randomized probing with back-off (5:20–6:30) · David

**On screen:** a small flow: settled and degraded → wait a random interval → run the best protocol for 1 epoch → success: stay / failure: go back, double the interval.

> We add a small prober next to BFTBrain's learner, without changing the learner. When the selector has settled and throughput is well below the best it has ever seen, it waits a random interval and then runs the best attack-free protocol for one epoch. If that epoch is fast, the attack is over and it stays. If not, it goes back and doubles the interval, so during a long attack failed probes get rarer.
>
> The timing is random so the attacker can't predict it, but all replicas use the same seed and the same agreed inputs, so they make the same decision without any extra messages.

## Slide 9 — Does it work? (6:30–7:40) · David

**On screen:** Figure 1 with both lines; then the defense table (original, forgetting, dwell, probing × trap, on/off, no attack).

> Here's the same trap test with probing, in blue. A few probes fail during the attack, those are the small dips. The first probe after the attack ends succeeds, on average 216 seconds later, and the selector goes back to Zyzzyva. Across three runs it averages about 13,500 requests per second after the attack, versus 4,700 for the original.
>
> We compared it with two obvious alternatives. Forgetting, a bounded replay buffer, doesn't escape: once the selector stays on Prime, the models for leaving Prime get no new samples, so the old belief never expires. A dwell period, from the closest related work, BFTide, slows every switch, including leaving a bad choice, and costs throughput in every scenario, about 30% even with no attack. Probing is the only one that escapes the trap, does as well as the original under on/off attacks, and costs nothing without an attack.

## Slide 10 — What if the attacker knows about probing? (7:40–8:40) · David

**On screen:** the probe-aware attacker table with the "Can the attacker stop and keep the damage?" column.

> The natural question is: what if the attacker knows we probe? We tried two attackers. "Rebait" goes quiet so a probe succeeds, then attacks again to lure the selector back. It doesn't pay: the selector returns to Prime within about a minute each time, and it still gets 44% more throughput than the original. "Hold" just keeps attacking, so every probe fails. That keeps the system on Prime, but only while the attacker stays, and while it's attacking, Prime is the right protocol anyway.
>
> So the last column is the point. Without probing, every attacker can stop and keep the damage. With probing, none can.

## Slide 11 — Insight and limitations (8:40–9:30) · David

**On screen:** one-line insight; three limitations.

> The general lesson: an online learner can freeze a stale decision whenever its own choice hides the condition it reacts to. Damping and forgetting don't help, because they're passive. What helps is active, randomized re-testing with back-off.
>
> Limitations: all runs are on one machine, with one attack strength, and BFTBrain disables view change, so a slow leader is never replaced. View change would bound how strong the attack can be, but not when it happens.

## Slide 12 — Future work and close (9:30–9:55) · David

**On screen:** three next steps; thank you.

> Next, we want to reproduce this on a real cluster, try weaker and different attacks, and make recovery faster; in a first run, a lower probe cap halved the recovery time. Thanks for watching.

---

## Recording notes

- Read it once with a timer. If you're over 9:30, cut the three-causes list on slide 5 to one sentence, and the dwell-period sentence on slide 9.
- Show Figure 1 twice: orange only on slide 6 (the problem), both lines on slide 9 (the fix). The same picture telling both halves of the story is the most memorable thing in the video.
- Say numbers rounded, as written here; the exact means and spreads are in the report.
