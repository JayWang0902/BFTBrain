package com.gbft.framework.fault;

import com.gbft.framework.utils.AdvanceConfig;
import com.gbft.framework.utils.Config;
import com.gbft.framework.utils.Printer;
import com.gbft.framework.utils.Printer.Verbosity;

public class SlowProposalFault extends Fault {

    private final static String POLICY = "slow-proposal";

    public SlowProposalFault() {
        super(POLICY);
    }

    /**
     * Log every change of the attacker's on/off state (the schedule in the config),
     * independent of the running protocol. Under Prime the delay itself is overridden,
     * so this log is the only record of when the attacker is active.
     * Only the affected (malicious) entities log.
     */
    public void startAttackLog(int entityId, String prefix) {
        if (!getAffectedEntities().contains(entityId)) return;
        var thread = new Thread(() -> {
            Boolean last = null;
            while (true) {
                boolean now = AdvanceConfig.bool(getField("attacking"));
                if (last == null || now != last) {
                    var line = "[ATTACK STATE] time-ms=" + System.currentTimeMillis()
                            + " attacking=" + now + " timer-ms=" + AdvanceConfig.integer(getField("timer"));
                    System.out.println(prefix + line);
                    Printer.print(Verbosity.V, prefix, line);
                    Printer.flush();
                    last = now;
                }
                try {
                    Thread.sleep(500);
                } catch (InterruptedException e) {
                    return;
                }
            }
        });
        thread.setDaemon(true);
        thread.start();
    }

    public long getDelay() {
        // check if is overridden
        if (this.isOverridden.get()) return 0;
        // check if is attacking
        if (!AdvanceConfig.bool(getField("attacking"))) return 0;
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
