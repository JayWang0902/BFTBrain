package com.gbft.framework.fault;

import com.gbft.framework.utils.AdvanceConfig;
import com.gbft.framework.utils.Config;
import com.gbft.framework.utils.Printer;
import com.gbft.framework.utils.Printer.Verbosity;

public class SlowProposalFault extends Fault {

    private final static String POLICY = "slow-proposal";

    /** Protocol the attack cannot slow down (the fault is overridden there). */
    private final static String IMMUNE = "prime";

    /**
     * Optional attacker strategy (fault.slow-proposal.strategy), applied while the
     * schedule's "attacking" field is true:
     *   absent / "schedule": attack whenever the schedule says so (original behavior);
     *   "rebait": a selection-aware attacker with two states.
     *             ATTACK: attack until the selector has stayed on the immune protocol
     *                     for settle-ms without a break (it has settled there), then QUIET.
     *             QUIET:  do not attack (it is pointless under the immune protocol, and
     *                     it lets a probe succeed). Once the selector has been off the
     *                     immune protocol for grace-ms without a break, ATTACK again.
     *             Without probing this is the trap test with an attacker that leaves as
     *             soon as the trap closes; with probing it lures the selector back each
     *             time it escapes. (A first version went quiet at any visit to the
     *             immune protocol; brief exploratory visits then kept it from ever
     *             attacking long enough to trap the selector.)
     * A "hold" attacker (attack whenever a vulnerable protocol runs, i.e. exactly during
     * probes) needs no strategy: under the immune protocol the delay is already 0, so a
     * schedule that stays on is the same attacker.
     */
    private volatile String strategy = null;
    private volatile long graceMs = 0;
    private volatile long settleMs = 60000;
    private volatile boolean quiet = false;
    private volatile boolean strategyReady = false;

    public SlowProposalFault() {
        super(POLICY);
    }

    private boolean scheduleOn() {
        return AdvanceConfig.bool(getField("attacking"));
    }

    private boolean onImmune() {
        return IMMUNE.equals(Config.getCurrentProtocol());
    }

    /** Whether the attacker wants to attack now (before the immune-protocol override). */
    public boolean attackingNow() {
        if (!scheduleOn()) return false;
        if (!strategyReady || strategy == null || strategy.equals("schedule")) return true;
        if (strategy.equals("rebait")) return !quiet;
        return true;
    }

    /**
     * Start the attacker's background thread (only on affected, i.e. malicious, entities).
     * It tracks the selected protocol for the strategy and logs:
     *   [ATTACK STATE] every change of what the attacker does (on/off, protocol, effective);
     *   [ATTACK COST]  every 30 s, the cumulative time the delay was actually applied
     *                  (attacking and not on the immune protocol), i.e. the attacker's cost.
     */
    public void startAttackLog(int entityId, String prefix) {
        if (!getAffectedEntities().contains(entityId)) return;
        try {
            strategy = Config.string(getField("strategy"));
        } catch (Exception e) {
            strategy = null;
        }
        if (strategy != null && strategy.equals("rebait")) {
            int g = Config.integer(getField("grace-ms"));
            graceMs = g < 0 ? 60000 : g;
            int st = Config.integer(getField("settle-ms"));
            settleMs = st < 0 ? 60000 : st;
        }
        strategyReady = true;
        print(prefix, "[ATTACK STRATEGY] strategy=" + (strategy == null ? "schedule" : strategy)
                + " grace-ms=" + graceMs + " settle-ms=" + settleMs);

        var thread = new Thread(() -> {
            String last = null;
            boolean wasImmune = onImmune();
            long sinceChange = System.currentTimeMillis();
            long effectiveMs = 0;
            long lastTick = System.currentTimeMillis();
            long lastCostLog = lastTick;
            while (true) {
                long now = System.currentTimeMillis();
                boolean immune = onImmune();
                if (immune != wasImmune) sinceChange = now;
                wasImmune = immune;
                // rebait state machine (only while the attacker is present per the schedule)
                if ("rebait".equals(strategy) && scheduleOn()) {
                    if (!quiet && immune && now - sinceChange >= settleMs) quiet = true;
                    else if (quiet && !immune && now - sinceChange >= graceMs) quiet = false;
                }

                boolean wants = attackingNow();
                boolean effective = wants && !immune;
                if (effective) effectiveMs += now - lastTick;
                lastTick = now;

                var state = "attacking=" + wants + ("rebait".equals(strategy) ? " quiet=" + quiet : "") + " protocol=" + Config.getCurrentProtocol()
                        + " effective=" + effective;
                if (!state.equals(last)) {
                    print(prefix, "[ATTACK STATE] time-ms=" + now + " " + state
                            + " timer-ms=" + AdvanceConfig.integer(getField("timer")));
                    last = state;
                }
                if (now - lastCostLog >= 30000) {
                    print(prefix, "[ATTACK COST] time-ms=" + now + " effective-ms=" + effectiveMs);
                    lastCostLog = now;
                }
                try {
                    Thread.sleep(100);
                } catch (InterruptedException e) {
                    return;
                }
            }
        });
        thread.setDaemon(true);
        thread.start();
    }

    private static void print(String prefix, String line) {
        System.out.println(prefix + line);
        Printer.print(Verbosity.V, prefix, line);
        Printer.flush();
    }

    public long getDelay() {
        // check if is overridden
        if (this.isOverridden.get()) return 0;
        // check if is attacking
        if (!attackingNow()) return 0;
        return AdvanceConfig.integer(getField("timer"));
    }

    public long getDelay(int entityId) {
        // check if current entity is one of the attacker
        if (this.getAffectedEntities().contains(entityId)) {
            return getDelay();
        }
        return 0;
    }

    public long getPerRequestDelay() {
        return (long) ((double) getDelay() / ((double) Config.integer("general.f") + 1));
    }

    public long getPerRequestDelay(int entityId) {
        return (long) ((double) getDelay(entityId) / ((double) Config.integer("general.f") + 1));
    }

}
