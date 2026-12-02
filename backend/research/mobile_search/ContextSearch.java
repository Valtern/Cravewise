package dev.cravewise.mobilebench;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.File;
import java.io.FileInputStream;
import java.io.InputStreamReader;
import java.io.OutputStreamWriter;
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.function.BooleanSupplier;

public final class ContextSearch {
    private static final long TIMEOUT_SECONDS = 120;

    private final Object runLock = new Object();
    private final Object processLock = new Object();

    private long cancellationGeneration;
    private Process process;
    private JSONObject measurements = new JSONObject();

    JSONObject measurements() { return measurements; }

    public ContextSearch() {
    }

    public void cancel() {
        synchronized (processLock) {
            cancellationGeneration++;
            if (process != null) {
                process.destroyForcibly();
            }
        }
    }

    public List<String> refine(
            File libraryDir,
            File dataDir,
            String query,
            List<String> eligibleEmbeddingOrder,
            String mode,
            BooleanSupplier stillActive) throws Exception {
        if (libraryDir == null || dataDir == null || query == null
                || eligibleEmbeddingOrder == null || stillActive == null) {
            throw new IllegalArgumentException("Missing context search input.");
        }
        if (!"rerank".equals(mode) && !"verifier".equals(mode)
                && !"combined".equals(mode)) {
            throw new IllegalArgumentException("Unknown context search mode.");
        }

        long generation;
        synchronized (processLock) {
            generation = cancellationGeneration;
        }

        synchronized (runLock) {
            measurements = new JSONObject();
            checkActive(generation, stillActive);

            List<String> order = new ArrayList<>(eligibleEmbeddingOrder);
            Set<String> seen = new HashSet<>();
            for (String id : order) {
                if (id == null || id.isEmpty() || !seen.add(id)) {
                    throw new IllegalArgumentException("Invalid or duplicate recipe ID.");
                }
                for (int i = 0; i < id.length(); i++) {
                    if (Character.isISOControl(id.charAt(i))) {
                        throw new IllegalArgumentException("Invalid recipe ID.");
                    }
                }
            }
            if (order.isEmpty()) {
                return order;
            }

            JSONObject fixture = readFixture(new File(dataDir, "context.json"));
            JSONObject evidence = fixture.getJSONObject("evidence");
            String rankPrefix = stringField(fixture, "rank_prefix");
            String rankInstruction = stringField(fixture, "rank_instruction");
            String rankSuffix = stringField(fixture, "rank_suffix");
            String verifyPrefix = stringField(fixture, "verify_prefix");
            String verifySuffix = stringField(fixture, "verify_suffix");

            for (String id : order) {
                stringField(evidence, id);
            }

            String cleanQuery = clean(query);
            if ("rerank".equals(mode) || "combined".equals(mode)) {
                order = runStage(
                        libraryDir, dataDir, order, evidence, cleanQuery,
                        "rank", 8, rankPrefix, rankInstruction, rankSuffix,
                        generation, stillActive);
            }
            if ("verifier".equals(mode) || "combined".equals(mode)) {
                order = runStage(
                        libraryDir, dataDir, order, evidence, cleanQuery,
                        "verify", 6, verifyPrefix, "", verifySuffix,
                        generation, stillActive);
            }

            checkActive(generation, stillActive);
            return order;
        }
    }

    private List<String> runStage(
            File libraryDir,
            File dataDir,
            List<String> order,
            JSONObject evidence,
            String query,
            String stage,
            int limit,
            String prefix,
            String instruction,
            String suffix,
            long generation,
            BooleanSupplier stillActive) throws Exception {
        checkActive(generation, stillActive);

        File executable = new File(libraryDir, "libcwcontext.so");
        File model = new File(dataDir, stage + ".gguf");
        if (!executable.isFile() || !model.isFile() || !model.canRead()) {
            throw new Exception("Missing context executable or model: " + stage);
        }

        File stderr = File.createTempFile("cw-context-", ".log", dataDir);
        final long startedNs = System.nanoTime();
        long peakRssKib = 0;
        double loadMs = 0;
        ScheduledExecutorService scheduler = Executors.newSingleThreadScheduledExecutor();
        ScheduledFuture<?> timeout = null;
        AtomicBoolean expired = new AtomicBoolean(false);
        Process launched = null;

        try {
            ProcessBuilder builder = new ProcessBuilder(
                    executable.getAbsolutePath(), model.getAbsolutePath(), stage);
            builder.directory(libraryDir);
            builder.environment().put("LD_LIBRARY_PATH", libraryDir.getAbsolutePath());
            builder.redirectError(ProcessBuilder.Redirect.appendTo(stderr));

            launched = builder.start();
            final Process child = launched;

            synchronized (processLock) {
                process = child;
                if (generation != cancellationGeneration
                        || Thread.currentThread().isInterrupted()
                        || !stillActive.getAsBoolean()) {
                    child.destroyForcibly();
                    throw new Exception("Context search interrupted.");
                }
            }

            timeout = scheduler.schedule(() -> {
                expired.set(true);
                child.destroyForcibly();
            }, TIMEOUT_SECONDS, TimeUnit.SECONDS);

            List<ScoredId> scored = new ArrayList<>();
            int count = Math.min(limit, order.size());

            try (BufferedReader reader = new BufferedReader(new InputStreamReader(
                    child.getInputStream(), StandardCharsets.UTF_8));
                 BufferedWriter writer = new BufferedWriter(new OutputStreamWriter(
                         child.getOutputStream(), StandardCharsets.UTF_8))) {
                JSONObject ready = readObject(reader, "ready");
                if (!Boolean.TRUE.equals(ready.opt("ready")) || !stage.equals(ready.optString("stage"))) {
                    throw new Exception("Invalid context engine ready response.");
                }
                loadMs = ready.getDouble("load_ms");

                for (int i = 0; i < count; i++) {
                    checkStage(generation, stillActive, expired);

                    String id = order.get(i);
                    String document = clean(stringField(evidence, id));
                    String rowPrefix;
                    String body;
                    if ("rank".equals(stage)) {
                        rowPrefix = prefix;
                        body = clean("<Instruct>: " + instruction
                                + "\n<Query>: " + query
                                + "\n<Document>: " + document);
                    } else {
                        rowPrefix = prefix + "{\"craving\": "
                                + JSONObject.quote(query) + "}\nRecipe evidence: ";
                        body = document;
                    }

                    writer.write(id);
                    writer.write('\t');
                    writer.write(hex(rowPrefix));
                    writer.write('\t');
                    writer.write(hex(body));
                    writer.write('\t');
                    writer.write(hex(suffix));
                    writer.newLine();
                    writer.flush();

                    JSONObject result = readObject(reader, "result");
                    checkStage(generation, stillActive, expired);
                    if (!(result.opt("id") instanceof String)
                            || !id.equals(result.getString("id"))) {
                        throw new Exception("Context engine returned an unexpected ID.");
                    }

                    JSONArray probabilities = result.getJSONArray("probs");
                    int expectedLength = "rank".equals(stage) ? 2 : 4;
                    if (probabilities.length() != expectedLength) {
                        throw new Exception("Invalid context probability count.");
                    }
                    double sum = 0;
                    for (int j = 0; j < probabilities.length(); j++) {
                        sum += probability(probabilities.get(j));
                    }
                    if (Math.abs(sum - 1.0) > 0.00001) {
                        throw new Exception("Unnormalized context probabilities.");
                    }

                    double score = probability(result.get("score"));
                    nonnegativeInteger(result, "tokens");
                    nonnegativeInteger(result, "cached_tokens");
                    nonnegativeInteger(result, "rss_kib");
                    peakRssKib = Math.max(peakRssKib, result.getLong("rss_kib"));
                    nonnegativeNumber(result, "ms");
                    nonnegativeNumber(result, "cpu_ms");
                    if (!(result.opt("body_truncated") instanceof Boolean)) {
                        throw new Exception("Invalid context truncation flag.");
                    }

                    scored.add(new ScoredId(id, rounded(score)));
                }

                writer.close();
                if (reader.readLine() != null) {
                    throw new Exception("Unexpected extra context engine output.");
                }
            }

            int exitCode = child.waitFor();
            checkStage(generation, stillActive, expired);
            if (exitCode != 0) {
                throw new Exception("Context engine exited with an error.");
            }

            Collections.sort(scored, (a, b) -> b.score.compareTo(a.score));
            List<String> refined = new ArrayList<>(order.size());
            for (ScoredId item : scored) {
                refined.add(item.id);
            }
            refined.addAll(order.subList(count, order.size()));
            JSONObject measurement = new JSONObject();
            measurement.put("wall_ms", (System.nanoTime() - startedNs) / 1_000_000.0);
            measurement.put("load_ms", loadMs);
            measurement.put("peak_rss_kib", peakRssKib);
            measurement.put("recipes", count);
            measurements.put(stage, measurement);
            return refined;
        } finally {
            if (timeout != null) {
                timeout.cancel(false);
            }
            scheduler.shutdownNow();
            if (launched != null) {
                launched.destroyForcibly();
                closeProcessStreams(launched);
                reap(launched);
                synchronized (processLock) {
                    if (process == launched) {
                        process = null;
                    }
                }
            }
            stderr.delete();
        }
    }

    private void checkActive(long generation, BooleanSupplier stillActive) throws Exception {
        synchronized (processLock) {
            if (generation != cancellationGeneration
                    || Thread.currentThread().isInterrupted()
                    || !stillActive.getAsBoolean()) {
                throw new Exception("Context search interrupted.");
            }
        }
    }

    private void checkStage(
            long generation,
            BooleanSupplier stillActive,
            AtomicBoolean expired) throws Exception {
        if (expired.get()) {
            throw new Exception("Context engine timed out.");
        }
        checkActive(generation, stillActive);
    }

    private static JSONObject readFixture(File file) throws Exception {
        if (!file.isFile() || !file.canRead()) {
            throw new Exception("Missing or unreadable context.json.");
        }
        StringBuilder content = new StringBuilder();
        try (BufferedReader reader = new BufferedReader(new InputStreamReader(
                new FileInputStream(file), StandardCharsets.UTF_8))) {
            char[] buffer = new char[8192];
            int count;
            while ((count = reader.read(buffer)) != -1) {
                content.append(buffer, 0, count);
            }
        }
        return new JSONObject(content.toString());
    }

    private static JSONObject readObject(BufferedReader reader, String description)
            throws Exception {
        String line = reader.readLine();
        if (line == null) {
            throw new Exception("Context engine exited before " + description + ".");
        }
        return new JSONObject(line);
    }

    private static String stringField(JSONObject object, String key) throws Exception {
        Object value = object.get(key);
        if (!(value instanceof String)) {
            throw new Exception("Invalid context fixture field: " + key);
        }
        return (String) value;
    }

    private static String clean(String text) {
        StringBuilder cleaned = new StringBuilder(text.length());
        for (int i = 0; i < text.length(); i++) {
            char c = text.charAt(i);
            if (!Character.isISOControl(c) || c == '\n' || c == '\r' || c == '\t') {
                cleaned.append(c);
            } else {
                cleaned.append(' ');
            }
        }
        return cleaned.toString().replace("<|", "< ").replace("|>", " >");
    }

    private static String hex(String text) {
        byte[] bytes = text.getBytes(StandardCharsets.UTF_8);
        char[] digits = "0123456789abcdef".toCharArray();
        char[] encoded = new char[bytes.length * 2];
        for (int i = 0; i < bytes.length; i++) {
            int value = bytes[i] & 0xff;
            encoded[i * 2] = digits[value >>> 4];
            encoded[i * 2 + 1] = digits[value & 15];
        }
        return new String(encoded);
    }

    private static double probability(Object value) throws Exception {
        if (!(value instanceof Number)) {
            throw new Exception("Invalid context probability.");
        }
        double number = ((Number) value).doubleValue();
        if (Double.isNaN(number) || Double.isInfinite(number)
                || number < 0 || number > 1) {
            throw new Exception("Invalid context probability.");
        }
        return number;
    }

    private static void nonnegativeNumber(JSONObject object, String key) throws Exception {
        Object value = object.get(key);
        if (!(value instanceof Number)) {
            throw new Exception("Invalid context metric: " + key);
        }
        double number = ((Number) value).doubleValue();
        if (Double.isNaN(number) || Double.isInfinite(number) || number < 0) {
            throw new Exception("Invalid context metric: " + key);
        }
    }

    private static void nonnegativeInteger(JSONObject object, String key) throws Exception {
        nonnegativeNumber(object, key);
        double number = ((Number) object.get(key)).doubleValue();
        if (number != Math.rint(number)) {
            throw new Exception("Invalid context metric: " + key);
        }
    }

    private static BigDecimal rounded(double score) {
        return new BigDecimal(score).setScale(6, RoundingMode.HALF_EVEN);
    }

    private static void closeProcessStreams(Process child) {
        try {
            child.getOutputStream().close();
        } catch (Exception ignored) {
        }
        try {
            child.getInputStream().close();
        } catch (Exception ignored) {
        }
        try {
            child.getErrorStream().close();
        } catch (Exception ignored) {
        }
    }

    private static void reap(Process child) {
        boolean interrupted = false;
        while (true) {
            try {
                child.waitFor();
                break;
            } catch (InterruptedException e) {
                interrupted = true;
                child.destroyForcibly();
            }
        }
        if (interrupted) {
            Thread.currentThread().interrupt();
        }
    }

    private static final class ScoredId {
        final String id;
        final BigDecimal score;

        ScoredId(String id, BigDecimal score) {
            this.id = id;
            this.score = score;
        }
    }
}
