package lab.jmeter;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.HashMap;
import java.util.Map;
import org.apache.jmeter.services.FileServer;
import org.apache.jmeter.threads.JMeterContextService;
import org.apache.jmeter.util.JMeterUtils;

/** Load profile from CSV and the pacing interval for one iteration. */
public final class PacingPlan {
    /** Stability holds this fraction of the maximum profile. */
    public static final double STABILITY_FRACTION = 0.9;
    /** One thread aims at about one iteration per second, so the ramp is visible. */
    private static final double PER_THREAD_RPS = 1.0;
    private static Map<String, Double> cachedRates;
    private static long cachedStamp = -1L;
    private static Path cachedFile;

    private PacingPlan() {}

    public static int smokeThreads() {
        return "smoke".equals(profile()) ? 1 : 0;
    }

    public static int stabilityThreads(String caseName) {
        if (!"stability".equals(profile())) {
            return 0;
        }
        return threadsFor(iterationRps(caseName, maxRps(caseName) * STABILITY_FRACTION));
    }

    public static int maxperfThreads(String caseName) {
        if (!"maxperf".equals(profile())) {
            return 0;
        }
        return threadsFor(iterationRps(caseName, maxRps(caseName)));
    }

    public static long stabilitySeconds() {
        return positive("STABILITY_RAMP_UP_SECONDS", 30) + positive("STABILITY_DURATION_SECONDS", 120);
    }

    public static long maxperfSeconds() {
        return positive("MAXPERF_STEPS", 4) * positive("MAXPERF_STEP_SECONDS", 30);
    }

    /** Wait at the end of an iteration so this thread keeps the group on target. */
    public static long delayMillis(String caseName) {
        double target = iterationRps(caseName, targetRps(caseName, System.currentTimeMillis()));
        int planned = "maxperf".equals(profile())
            ? threadsFor(iterationRps(caseName, maxRps(caseName)))
            : threadsFor(iterationRps(caseName, maxRps(caseName) * STABILITY_FRACTION));
        long interval = Math.max(1L, Math.round(planned * 1000.0 / target));
        var vars = JMeterContextService.getContext().getVariables();
        long now = System.currentTimeMillis();
        String raw = vars.get("lab.pacing.next");
        if (raw == null) {
            vars.put("lab.pacing.next", Long.toString(now + interval));
            return 0L;
        }
        long next = Long.parseLong(raw);
        long wait = Math.max(0L, next - now);
        vars.put("lab.pacing.next", Long.toString(now + wait + interval));
        return wait;
    }

    static int threadsFor(double rps) {
        return Math.max(1, (int) Math.ceil(rps / PER_THREAD_RPS));
    }

    /** HTTP samplers in one pass of the Test Fragment. */
    static int httpPerIteration(String caseName) {
        if (!"UC05".equals(caseName)) {
            throw new IllegalStateException("Pacing is only for UC05, got " + caseName);
        }
        return 4;
    }

    static double iterationRps(String caseName, double httpRps) {
        return httpRps / httpPerIteration(caseName);
    }

    static double targetRps(String caseName, long nowMs) {
        double max = maxRps(caseName);
        if ("maxperf".equals(profile())) {
            return maxperfRps(max, Math.max(0L, nowMs - JMeterContextService.getTestStartTime()));
        }
        return max * STABILITY_FRACTION;
    }

    static double maxperfRps(double max, long elapsedMs) {
        int steps = (int) positive("MAXPERF_STEPS", 4);
        long stepMs = positive("MAXPERF_STEP_SECONDS", 30) * 1000L;
        long rampMs = Math.min(positive("MAXPERF_RAMP_UP_SECONDS", 5) * 1000L, stepMs);
        return steppedRps(max, elapsedMs, steps, stepMs, rampMs);
    }

    static double steppedRps(double max, long elapsedMs, int steps, long stepMs, long rampMs) {
        int stage = (int) Math.min(steps - 1L, stepMs == 0 ? 0 : elapsedMs / stepMs);
        long into = stepMs == 0 ? 0 : elapsedMs % stepMs;
        double plateau = max * (stage + 1) / (double) steps;
        double previous = stage == 0 ? plateau * 0.5 : max * stage / (double) steps;
        if (rampMs > 0 && into < rampMs) {
            return previous + (plateau - previous) * (into / (double) rampMs);
        }
        return plateau;
    }

    static double maxRps(String caseName) {
        Double perHour = rates().get(caseName);
        if (perHour == null) {
            throw new IllegalStateException("Case " + caseName + " is missing from " + profileFile());
        }
        return perHour / 3600.0 * coefficient();
    }

    private static Map<String, Double> rates() {
        Path file = profileFile();
        long stamp;
        try {
            stamp = Files.getLastModifiedTime(file).toMillis();
        } catch (IOException error) {
            throw new IllegalStateException("Cannot read " + file, error);
        }
        if (cachedRates != null && file.equals(cachedFile) && stamp == cachedStamp) {
            return cachedRates;
        }
        Map<String, Double> loaded = new HashMap<>();
        try {
            for (String line : Files.readAllLines(file, StandardCharsets.UTF_8)) {
                String trimmed = line.replace("\uFEFF", "").trim();
                if (trimmed.isEmpty() || trimmed.startsWith("case,")) {
                    continue;
                }
                String[] fields = trimmed.split(",", -1);
                if (fields.length != 2) {
                    throw new IllegalStateException("Expected case,requests_per_hour: " + line);
                }
                double rate = Double.parseDouble(fields[1].trim());
                if (!Double.isFinite(rate) || rate <= 0) {
                    throw new IllegalStateException("Intensity must be positive: " + line);
                }
                loaded.put(fields[0].trim(), rate);
            }
        } catch (IOException error) {
            throw new IllegalStateException("Cannot read " + file, error);
        }
        if (loaded.isEmpty()) {
            throw new IllegalStateException("Load profile is empty: " + file);
        }
        cachedFile = file;
        cachedStamp = stamp;
        cachedRates = loaded;
        return loaded;
    }

    private static Path profileFile() {
        String configured = JMeterUtils.getPropDefault("LOAD_PROFILE", "").trim();
        if (configured.isEmpty()) {
            configured = "../load-profile.csv";
        }
        Path path = Path.of(configured);
        if (!path.isAbsolute()) {
            String base = FileServer.getFileServer().getBaseDir();
            path = Path.of(base == null ? "" : base).resolve(path).normalize();
        }
        return path;
    }

    private static String profile() {
        return JMeterUtils.getPropDefault("PROFILE", "smoke").trim();
    }

    private static double coefficient() {
        String raw = JMeterUtils.getPropDefault("COEFFICIENT", "").trim();
        if (raw.isEmpty()) {
            raw = JMeterUtils.getPropDefault("STABILITY_COEFFICIENT", "1").trim();
        }
        double value = Double.parseDouble(raw);
        if (!Double.isFinite(value) || value <= 0) {
            throw new IllegalStateException("COEFFICIENT must be positive");
        }
        return value;
    }

    private static long positive(String key, long fallback) {
        String raw = JMeterUtils.getPropDefault(key, Long.toString(fallback)).trim();
        long value = Long.parseLong(raw);
        if (value < 0) {
            throw new IllegalStateException(key + " must not be negative");
        }
        return value;
    }

    public static void main(String[] args) {
        // max 6 rps, 2 steps of 6s, ramp 1s: step 1 plateau is 3, step 2 plateau is 6.
        double first = steppedRps(6.0, 0L, 2, 6_000L, 1_000L);
        double second = steppedRps(6.0, 7_000L, 2, 6_000L, 1_000L);
        if (!(first > 1.4 && first < 1.6)) {
            throw new AssertionError("step 1 should start near half of 3 rps, got " + first);
        }
        if (!(second > 5.9 && second < 6.1)) {
            throw new AssertionError("step 2 plateau should be 6 rps, got " + second);
        }
        if (threadsFor(iterationRps("UC05", 1.8)) != 1) {
            throw new AssertionError("expected 1 thread for 1.8 HTTP rps on UC05");
        }
        if (Math.abs(6.0 * STABILITY_FRACTION - 5.4) > 0.001) {
            throw new AssertionError("stability fraction");
        }
        System.out.println("pacing ok");
    }
}
