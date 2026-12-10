package lab.jmeter;

import java.io.Serializable;
import org.apache.jmeter.testelement.AbstractTestElement;
import org.apache.jmeter.threads.JMeterContextService;
import org.apache.jmeter.timers.Timer;

/** One pause per iteration. The delay keeps the thread on the CSV profile. */
public class PacingTimer extends AbstractTestElement implements Timer, Serializable {
    @Override
    public long delay() {
        String caseName = JMeterContextService.getContext().getVariables().get("lab_case");
        if (caseName == null || caseName.isBlank()) {
            throw new IllegalStateException("lab_case is not set");
        }
        return PacingPlan.delayMillis(caseName);
    }
}
