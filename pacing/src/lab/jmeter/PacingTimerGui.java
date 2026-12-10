package lab.jmeter;

import java.awt.BorderLayout;
import javax.swing.JLabel;
import org.apache.jmeter.testelement.TestElement;
import org.apache.jmeter.timers.gui.AbstractTimerGui;

/** GUI label so the plan opens in JMeter. The interval is calculated in Java. */
public class PacingTimerGui extends AbstractTimerGui {
    public PacingTimerGui() {
        super();
        setLayout(new BorderLayout());
        setBorder(makeBorder());
        add(makeTitlePanel(), BorderLayout.NORTH);
        add(new JLabel("Пауза до конца интервала итерации. Интенсивность читается из CSV-профиля."), BorderLayout.CENTER);
    }

    @Override
    public String getLabelResource() {
        return "pacing_timer";
    }

    @Override
    public String getStaticLabel() {
        return "Pacing";
    }

    @Override
    public TestElement createTestElement() {
        PacingTimer timer = new PacingTimer();
        modifyTestElement(timer);
        return timer;
    }

    @Override
    public void modifyTestElement(TestElement element) {
        configureTestElement(element);
    }
}
