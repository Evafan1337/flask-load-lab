package lab.inventory;

import java.util.concurrent.atomic.AtomicLong;
import org.springframework.jmx.export.annotation.ManagedAttribute;
import org.springframework.jmx.export.annotation.ManagedOperation;
import org.springframework.jmx.export.annotation.ManagedResource;
import org.springframework.stereotype.Component;

@Component
@ManagedResource(objectName = "lab.inventory:type=Warehouse,name=stats", description = "Учебные счётчики склада")
public class WarehouseStats {
    private final AtomicLong lookups = new AtomicLong();
    private final AtomicLong reservations = new AtomicLong();
    private volatile long lastLatencyNanos;

    public void recordLookup(long nanos) {
        lookups.incrementAndGet();
        lastLatencyNanos = nanos;
    }

    public void recordReservation(long nanos) {
        reservations.incrementAndGet();
        lastLatencyNanos = nanos;
    }

    @ManagedAttribute(description = "Число запросов остатка")
    public long getLookups() {
        return lookups.get();
    }

    @ManagedAttribute(description = "Число резервов")
    public long getReservations() {
        return reservations.get();
    }

    @ManagedAttribute(description = "Последняя задержка, мс")
    public double getLastLatencyMs() {
        return lastLatencyNanos / 1_000_000.0;
    }

    @ManagedOperation(description = "Сбросить счётчики")
    public void reset() {
        lookups.set(0);
        reservations.set(0);
        lastLatencyNanos = 0;
    }
}
