package lab.inventory;

import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api/skus")
public class InventoryController {
    private final ConcurrentHashMap<String, Integer> stock = new ConcurrentHashMap<>();
    private final WarehouseStats stats;

    public InventoryController(WarehouseStats stats) {
        this.stats = stats;
        stock.put("notebook", 80);
        stock.put("pen", 120);
        stock.put("pencils", 45);
        stock.put("notepad", 30);
        stock.put("eraser", 200);
        stock.put("ruler", 60);
        stock.put("folder", 55);
        stock.put("paper", 90);
    }

    @GetMapping("/{id}")
    public Map<String, Object> lookup(@PathVariable String id) {
        long started = System.nanoTime();
        Integer available = stock.get(id);
        if (available == null) {
            throw new ResponseStatusException(HttpStatus.NOT_FOUND, "sku not found");
        }
        stats.recordLookup(System.nanoTime() - started);
        return Map.of("id", id, "available", available, "warehouse", "spring-main");
    }

    @PostMapping("/{id}/reserve")
    public Map<String, Object> reserve(@PathVariable String id, @RequestBody Map<String, Object> body) {
        long started = System.nanoTime();
        int quantity = ((Number) body.getOrDefault("quantity", 1)).intValue();
        if (quantity < 1 || quantity > 20) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "quantity 1..20");
        }
        Integer remaining = stock.computeIfPresent(id, (key, current) -> Math.max(0, current - quantity));
        if (remaining == null) {
            throw new ResponseStatusException(HttpStatus.NOT_FOUND, "sku not found");
        }
        stats.recordReservation(System.nanoTime() - started);
        return Map.of("id", id, "reserved", quantity, "available", remaining, "warehouse", "spring-main");
    }
}
