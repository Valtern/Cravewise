package dev.cravewise.mobilebench;

import android.app.Activity;
import android.content.Intent;
import android.content.IntentFilter;
import android.os.BatteryManager;
import android.os.PowerManager;
import android.graphics.Canvas;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.view.View;
import android.view.WindowManager;
import android.widget.Button;
import android.widget.ArrayAdapter;
import android.widget.Spinner;
import android.view.inputmethod.EditorInfo;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.InputStreamReader;
import java.io.OutputStreamWriter;
import java.lang.reflect.Method;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public final class MainActivity extends Activity {
    private static final long ENGINE_TIMEOUT_MS = 120_000;
    private static final long DRAW_TIMEOUT_MS = 20_000;

    private final Handler main = new Handler(Looper.getMainLooper());
    private final ExecutorService worker = Executors.newSingleThreadExecutor();
    private final Object processLock = new Object();
    private final ContextSearch contextual = new ContextSearch();

    private volatile Process process;
    private volatile boolean destroyed;
    private volatile int generation;

    // Accessed by the worker, except process, which may also be killed on the UI thread.
    private BufferedReader engineOut;
    private BufferedWriter engineIn;
    private Map<String, String> catalog;
    private double engineLoadMs;
    private double processReadyMs;
    private Long enginePid;
    private boolean queried;

    // Accessed on the UI thread.
    private EditText input;
    private Button search;
    private Spinner modePicker;
    private static final String[] MODES = {null, "rerank", "verifier", "combined"};
    private TextView status;
    private ResultView results;
    private boolean resumed;
    private boolean busy;
    private int pendingBatches;

    private static final class DrawWait {
        final CountDownLatch latch = new CountDownLatch(1);
        volatile long drawnAtNs;
    }

    private static final class Query {
        final String id;
        final String text;

        Query(String id, String text) {
            this.id = id;
            this.text = text;
        }
    }

    private static final class Answer {
        final List<String> ids;
        final String display;
        final double engineMs;
        final double startupWaitMs;
        final boolean cold;

        Answer(List<String> ids, String display, double engineMs,
               double startupWaitMs, boolean cold) {
            this.ids = ids;
            this.display = display;
            this.engineMs = engineMs;
            this.startupWaitMs = startupWaitMs;
            this.cold = cold;
        }
    }

    private final class ResultView extends TextView {
        private DrawWait waiting;

        ResultView() {
            super(MainActivity.this);
            setTextSize(18);
            setTextIsSelectable(true);
            setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
        }

        void showForDraw(String text, DrawWait draw) {
            waiting = draw;
            setText(text);
            invalidate();
        }

        void cancelDraw() {
            if (waiting != null) {
                waiting.latch.countDown();
                waiting = null;
            }
        }

        @Override
        protected void onDraw(Canvas canvas) {
            super.onDraw(canvas);
            if (waiting != null) {
                DrawWait completed = waiting;
                waiting = null;
                completed.drawnAtNs = SystemClock.elapsedRealtimeNanos();
                completed.latch.countDown();
            }
        }
    }

    @Override
    public void onCreate(Bundle state) {
        super.onCreate(state);

        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        int pad = (int) (16 * getResources().getDisplayMetrics().density);
        root.setPadding(pad, pad, pad, pad);

        input = new EditText(this);
        input.setSingleLine(true);
        input.setImeOptions(EditorInfo.IME_ACTION_SEARCH);
        input.setHint("Search recipes");
        input.setContentDescription("Recipe search");
        root.addView(input);
        modePicker = new Spinner(this);
        modePicker.setContentDescription("Search model");
        ArrayAdapter<String> choices = new ArrayAdapter<>(this, android.R.layout.simple_spinner_item,
                new String[]{"Embedding", "Reranker", "Complete-request verifier", "Reranker and verifier"});
        choices.setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item);
        modePicker.setAdapter(choices);
        String initialMode = getIntent().getStringExtra("context");
        for (int i = 1; i < MODES.length; i++) {
            if (MODES[i].equals(initialMode)) modePicker.setSelection(i);
        }
        if (new File(getApplicationInfo().nativeLibraryDir, "libcwcontext.so").isFile()) root.addView(modePicker);

        search = new Button(this);
        search.setText("Search");
        root.addView(search);

        status = new TextView(this);
        status.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
        root.addView(status);

        ScrollView scroll = new ScrollView(this);
        results = new ResultView();
        scroll.addView(results);
        root.addView(scroll, new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, 0, 1));

        setContentView(root);
        search.setOnClickListener(v -> startInteractive());
        input.setOnEditorActionListener((v, action, event) -> {
            if (action != EditorInfo.IME_ACTION_SEARCH) {
                if (event == null || event.getKeyCode() != android.view.KeyEvent.KEYCODE_ENTER) return false;
                if (event.getAction() != android.view.KeyEvent.ACTION_DOWN || event.getRepeatCount() != 0) return true;
            }
            startInteractive();
            return true;
        });

        // A recreated Activity must not replay the launch Intent.
        if (state == null && isBatchIntent(getIntent())) {
            pendingBatches++;
        }
    }

    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        setIntent(intent);
        if (isBatchIntent(intent)) {
            pendingBatches++;
            maybeStartBatch();
        }
    }

    private static boolean isBatchIntent(Intent intent) {
        if (intent == null || intent.getExtras() == null) return false;
        Object value = intent.getExtras().get("batch");
        return Boolean.TRUE.equals(value)
                || (value instanceof String
                && ("true".equalsIgnoreCase((String) value)
                || "1".equals(value)));
    }

    @Override
    protected void onResume() {
        super.onResume();
        resumed = true;
        maybeStartBatch();
    }

    @Override
    protected void onPause() {
        resumed = false;
        generation++;
        results.cancelDraw();
        killProcess();
        getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        super.onPause();
    }

    @Override
    protected void onDestroy() {
        destroyed = true;
        generation++;
        results.cancelDraw();
        killProcess();
        worker.shutdownNow();
        super.onDestroy();
    }

    private void maybeStartBatch() {
        if (!resumed || busy || pendingBatches == 0 || destroyed) return;
        pendingBatches--;
        busy = true;
        search.setEnabled(false);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        status.setText("Running offline benchmark…");
        final int run = generation;

        worker.execute(() -> {
            String message;
            try {
                File output = runBatch(run);
                message = "Finished. You can reconnect USB. " + output.getName();
            } catch (Exception e) {
                killProcess();
                message = "Benchmark failed: " + describe(e);
            }
            finishWork(run, message);
        });
    }

    private void startInteractive() {
        if (busy || !resumed) return;
        final String text = input.getText().toString();
        final String mode = MODES[modePicker.getSelectedItemPosition()];
        try {
            validateQuery(text);
        } catch (Exception e) {
            status.setText(describe(e));
            return;
        }

        busy = true;
        search.setEnabled(false);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        status.setText("Searching…");
        final int run = generation;
        final long submitted = SystemClock.elapsedRealtimeNanos();

        worker.execute(() -> {
            String message;
            try {
                Answer answer = searchEngine(text, run, mode);
                long drawnAt = drawAnswer(answer.display, run);
                double elapsed = (drawnAt - submitted) / 1_000_000.0;
                if (getIntent().getBooleanExtra("recordAcceptance", false)) {
                    JSONObject record = new JSONObject();
                    record.put("query", text);
                    record.put("mode", mode);
                    record.put("top5", new JSONArray(answer.ids.subList(0, 5)));
                    record.put("submit_to_draw_ms", elapsed);
                    record.put("stages", contextual.measurements());
                    record.put("sensors", powerSnapshot());
                    Files.write(new File(externalDir(), "acceptance.json").toPath(),
                            record.toString().getBytes(StandardCharsets.UTF_8));
                }
                message = String.format(java.util.Locale.ROOT,
                        "Search complete. Submit to draw: %.1f ms.", elapsed);
            } catch (Exception e) {
                killProcess();
                message = "Search failed: " + describe(e);
            }
            finishWork(run, message);
        });
    }

    private void finishWork(int run, String message) {
        main.post(() -> {
            if (destroyed) return;
            busy = false;
            search.setEnabled(true);
            getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
            status.setText(run == generation ? message : "Work interrupted.");
            maybeStartBatch();
        });
    }

    private File runBatch(int run) throws Exception {
        File dir = externalDir();
        List<Query> queries = readQueries(new File(dir, "queries.tsv"));
        boolean powerTrial = getIntent().getBooleanExtra("power", false);
        boolean coldTrial = getIntent().getBooleanExtra("cold", false);
        boolean contextualPower = getIntent().getBooleanExtra("contextPower", false);
        if (contextualPower) powerTrial = true;
        if (powerTrial || coldTrial) queries = queries.subList(0, Math.min(20, queries.size()));
        if (contextualPower) {
            queries = new ArrayList<>(queries.subList(0, 4));
            List<Query> firstFour = new ArrayList<>(queries);
            queries.addAll(firstFour);
            queries.addAll(firstFour);
        } else if (getIntent().hasExtra("limit")) {
            int limit = getIntent().getIntExtra("limit", 1);
            if (limit < 1 || limit > queries.size()) throw new Exception("Invalid benchmark count.");
            queries = queries.subList(0, limit);
        }
        String base = "bench-" + UUID.randomUUID();
        File partial = new File(dir, base + ".partial");
        File complete = new File(dir, base + ".jsonl");
        boolean published = false;

        try {
            try (FileOutputStream stream = new FileOutputStream(partial);
                 BufferedWriter writer = new BufferedWriter(
                         new OutputStreamWriter(stream, StandardCharsets.UTF_8))) {
                long blockStart = 0;
                if (powerTrial) {
                    main.post(() -> status.setText("Unplug USB and leave this screen open until Finished."));
                    long deadline = SystemClock.elapsedRealtime() + 300000;
                    while (powerSnapshot().getInt("plugged") != 0) {
                        checkRun(run);
                        if (SystemClock.elapsedRealtime() > deadline) throw new Exception("Unplug interval expired.");
                        Thread.sleep(500);
                    }
                    Thread.sleep(15000);
                    main.post(() -> status.setText("Measuring idle power. Keep this screen open."));
                    int idleSamples = contextualPower ? 10 : 20;
                    for (int i = 0; i < idleSamples; i++) {
                        recordUnplugged(writer, "idle", i);
                        Thread.sleep(12000);
                        checkRun(run);
                    }
                    recordUnplugged(writer, "idle", idleSamples);
                    main.post(() -> status.setText("Measuring searches. Keep this screen open."));
                    blockStart = SystemClock.elapsedRealtime();
                }
                int n = 0;
                for (Query query : queries) {
                    checkRun(run);
                    String mode = contextualPower ? new String[]{"rerank", "verifier", "combined"}[n / 4]
                            : getIntent().getStringExtra("context");
                    String phase = contextualPower ? mode : "active";
                    if (powerTrial) recordUnplugged(writer, phase, contextualPower ? n % 4 : n);
                    if (coldTrial) killProcess();
                    long submitted = SystemClock.elapsedRealtimeNanos();
                    Answer answer = searchEngine(query.text, run, mode);
                    long drawnAt = drawAnswer(answer.display, run);
                    checkRun(run);

                    JSONObject row = new JSONObject();
                    row.put("id", query.id);
                    if (mode != null) {
                        row.put("mode", mode);
                        row.put("stages", contextual.measurements());
                    }
                    row.put("ordered_ids", new JSONArray(answer.ids));
                    row.put("engine_ms", answer.engineMs);
                    row.put("cold_warm", answer.cold ? "cold" : "warm");
                    row.put("submit_to_draw_ms", (drawnAt - submitted) / 1_000_000.0);
                    row.put("startup_wait_ms", answer.startupWaitMs);
                    row.put("engine_load_ms", engineLoadMs);
                    row.put("process_start_to_ready_ms", processReadyMs);
                    row.put("engine_pid", enginePid == null ? JSONObject.NULL : enginePid);
                    row.put("sensors", powerSnapshot());
                    writer.write(row.toString());
                    writer.newLine();
                    n++;
                    if (contextualPower && n % 4 == 0) recordUnplugged(writer, phase, 4);
                    if (powerTrial && !contextualPower) Thread.sleep(Math.max(0, blockStart + 12000L * n - SystemClock.elapsedRealtime()));
                }
                if (powerTrial && !contextualPower) recordUnplugged(writer, "active", n);
                writer.flush();
                stream.getFD().sync();
            }

            // Prevent publication after an Activity pause or destruction.
            synchronized (processLock) {
                checkRun(run);
                Files.move(partial.toPath(), complete.toPath(),
                        StandardCopyOption.ATOMIC_MOVE);
                published = true;
            }
            return complete;
        } finally {
            if (!published) partial.delete();
        }
    }

    private Answer searchEngine(String text, int run) throws Exception {
        return searchEngine(text, run, getIntent().getStringExtra("context"));
    }

    private Answer searchEngine(String text, int run, String mode) throws Exception {
        validateQuery(text);
        checkRun(run);
        long beforeStartup = SystemClock.elapsedRealtimeNanos();
        boolean started = ensureEngine(run);
        double startupWait = started ? elapsedMs(beforeStartup) : 0.0;
        boolean cold = !queried;

        AtomicBoolean expired = new AtomicBoolean(false);
        Runnable timeout = () -> {
            expired.set(true);
            killProcess();
        };
        main.postDelayed(timeout, ENGINE_TIMEOUT_MS);
        String line;
        try {
            engineIn.write(text);
            engineIn.newLine();
            engineIn.flush();
            line = engineOut.readLine();
        } finally {
            main.removeCallbacks(timeout);
        }
        if (expired.get()) throw new Exception("Engine query timed out.");
        checkRun(run);
        if (line == null) throw new Exception("Engine exited during query; see private stderr.");

        String[] fields = line.split("\t", -1);
        if (fields.length != 3 || !"R".equals(fields[0])) {
            throw new Exception("Invalid engine response.");
        }
        double engineMs = parseMs(fields[1]);
        String[] returned = fields[2].split(",", -1);
        if (returned.length != catalog.size()) {
            throw new Exception("Engine returned the wrong number of IDs.");
        }

        List<String> ids = new ArrayList<>();
        Set<String> seen = new HashSet<>();
        for (String id : returned) {
            if (!catalog.containsKey(id) || !seen.add(id)) {
                throw new Exception("Engine returned an unknown or duplicate ID.");
            }
            ids.add(id);
        }

        if (mode != null) {
            long contextStart = SystemClock.elapsedRealtimeNanos();
            ids = contextual.refine(new File(getApplicationInfo().nativeLibraryDir), externalDir(),
                    text, ids, mode, () -> !destroyed && generation == run);
            engineMs += elapsedMs(contextStart);
        }
        StringBuilder display = new StringBuilder("Top recipes\n");
        for (int i = 0; i < Math.min(5, ids.size()); i++) {
            display.append(i + 1).append(". ").append(catalog.get(ids.get(i))).append('\n');
        }
        queried = true;
        return new Answer(ids, display.toString(), engineMs, startupWait, cold);
    }

    private boolean ensureEngine(int run) throws Exception {
        Process existing = process;
        if (existing != null && existing.isAlive()) return false;
        killProcess();
        checkRun(run);

        File dir = externalDir();
        File model = requiredFile(dir, "model.gguf");
        File index = requiredFile(dir, "index.bin");
        File names = requiredFile(dir, "names.tsv");
        catalog = readCatalog(names);

        String libraryDir = getApplicationInfo().nativeLibraryDir;
        File executable = new File(libraryDir, "libcwsearch.so");
        if (!executable.isFile()) {
            throw new Exception("Missing packaged executable: " + executable);
        }

        ProcessBuilder builder = new ProcessBuilder(
                executable.getAbsolutePath(), model.getAbsolutePath(), index.getAbsolutePath());
        builder.directory(dir);
        builder.environment().put("LD_LIBRARY_PATH", libraryDir);
        builder.redirectError(new File(getFilesDir(), "engine-stderr.log"));

        AtomicBoolean expired = new AtomicBoolean(false);
        Runnable timeout = () -> {
            expired.set(true);
            killProcess();
        };
        main.postDelayed(timeout, ENGINE_TIMEOUT_MS);
        long startedAt = SystemClock.elapsedRealtimeNanos();

        try {
            Process launched = builder.start();
            synchronized (processLock) {
                if (destroyed || run != generation || expired.get()) {
                    launched.destroyForcibly();
                    throw new Exception("Startup interrupted or timed out.");
                }
                process = launched;
            }

            engineOut = new BufferedReader(new InputStreamReader(
                    launched.getInputStream(), StandardCharsets.UTF_8));
            engineIn = new BufferedWriter(new OutputStreamWriter(
                    launched.getOutputStream(), StandardCharsets.UTF_8));
            String ready = engineOut.readLine();
            if (expired.get()) throw new Exception("Engine startup timed out.");
            checkRun(run);
            if (ready == null) throw new Exception("Engine exited before READY; see private stderr.");

            String[] fields = ready.split("\t", -1);
            if (fields.length != 2 || !"READY".equals(fields[0])) {
                throw new Exception("Invalid engine READY response.");
            }
            engineLoadMs = parseMs(fields[1]);
            processReadyMs = elapsedMs(startedAt);
            enginePid = readPid(launched);
            queried = false;
            return true;
        } finally {
            main.removeCallbacks(timeout);
        }
    }

    private long drawAnswer(String text, int run) throws Exception {
        DrawWait draw = new DrawWait();
        main.post(() -> {
            if (destroyed || run != generation || !resumed) {
                draw.latch.countDown();
                return;
            }
            results.showForDraw(text, draw);
        });

        if (!draw.latch.await(DRAW_TIMEOUT_MS, TimeUnit.MILLISECONDS)) {
            throw new Exception("Results view did not draw in time.");
        }
        checkRun(run);
        if (draw.drawnAtNs == 0) throw new Exception("Draw was interrupted.");
        return draw.drawnAtNs;
    }

    private void killProcess() {
        contextual.cancel();
        synchronized (processLock) {
            Process p = process;
            process = null;
            if (p != null) p.destroyForcibly();
        }
    }

    private void checkRun(int run) throws Exception {
        if (destroyed || run != generation || Thread.currentThread().isInterrupted()) {
            throw new Exception("Activity left the foreground.");
        }
    }

    private File externalDir() throws Exception {
        File dir = getExternalFilesDir(null);
        if (dir == null || !dir.isDirectory()) {
            throw new Exception("App-specific external storage is unavailable.");
        }
        return dir;
    }

    private static File requiredFile(File dir, String name) throws Exception {
        File file = new File(dir, name);
        if (!file.isFile() || !file.canRead()) {
            throw new Exception("Missing or unreadable file: " + name);
        }
        return file;
    }

    private static BufferedReader utf8Reader(File file) throws Exception {
        return new BufferedReader(new InputStreamReader(
                new FileInputStream(file), StandardCharsets.UTF_8));
    }

    private static Map<String, String> readCatalog(File file) throws Exception {
        Map<String, String> names = new LinkedHashMap<>();
        try (BufferedReader reader = utf8Reader(file)) {
            String line;
            while ((line = reader.readLine()) != null) {
                int tab = line.indexOf('\t');
                if (tab <= 0 || tab == line.length() - 1
                        || line.indexOf('\t', tab + 1) >= 0) {
                    throw new Exception("Invalid names.tsv row.");
                }
                String id = line.substring(0, tab);
                String name = line.substring(tab + 1);
                if (id.indexOf(',') >= 0 || names.put(id, name) != null) {
                    throw new Exception("Duplicate or invalid catalog ID.");
                }
            }
        }
        if (names.isEmpty()) throw new Exception("names.tsv is empty.");
        return names;
    }

    private static List<Query> readQueries(File file) throws Exception {
        if (!file.isFile() || !file.canRead()) {
            throw new Exception("Missing or unreadable file: queries.tsv");
        }
        List<Query> queries = new ArrayList<>();
        Set<String> ids = new HashSet<>();
        try (BufferedReader reader = utf8Reader(file)) {
            String line;
            while ((line = reader.readLine()) != null) {
                int tab = line.indexOf('\t');
                if (tab <= 0 || tab == line.length() - 1
                        || line.indexOf('\t', tab + 1) >= 0) {
                    throw new Exception("Invalid queries.tsv row.");
                }
                String id = line.substring(0, tab);
                String query = line.substring(tab + 1);
                if (!ids.add(id)) throw new Exception("Duplicate query ID.");
                validateQuery(query);
                queries.add(new Query(id, query));
            }
        }
        if (queries.isEmpty()) throw new Exception("queries.tsv is empty.");
        return queries;
    }

    private static void validateQuery(String query) throws Exception {
        if (query == null || query.trim().isEmpty()
                || query.indexOf('\n') >= 0 || query.indexOf('\r') >= 0) {
            throw new Exception("Enter a nonempty, single-line query.");
        }
    }

    private static double parseMs(String value) throws Exception {
        try {
            double number = Double.parseDouble(value);
            if (Double.isNaN(number) || Double.isInfinite(number) || number < 0) {
                throw new NumberFormatException();
            }
            return number;
        } catch (NumberFormatException e) {
            throw new Exception("Invalid engine timing.");
        }
    }

    private static Long readPid(Process p) {
        try {
            // Process.pid() is unavailable on many Android releases.
            Method method = Process.class.getMethod("pid");
            return ((Number) method.invoke(p)).longValue();
        } catch (Exception | LinkageError ignored) {
            return null;
        }
    }

    private static double elapsedMs(long startNs) {
        return (SystemClock.elapsedRealtimeNanos() - startNs) / 1_000_000.0;
    }

    private JSONObject powerSnapshot() throws Exception {
        Intent state = registerReceiver(null, new IntentFilter(Intent.ACTION_BATTERY_CHANGED));
        if (state == null) throw new Exception("Battery state unavailable.");
        BatteryManager battery = getSystemService(BatteryManager.class);
        JSONObject point = new JSONObject();
        point.put("elapsed_ms", SystemClock.elapsedRealtime());
        point.put("plugged", state.getIntExtra(BatteryManager.EXTRA_PLUGGED, -1));
        point.put("percent", state.getIntExtra(BatteryManager.EXTRA_LEVEL, -1));
        point.put("voltage_mv", state.getIntExtra(BatteryManager.EXTRA_VOLTAGE, -1));
        point.put("temperature_deci_c", state.getIntExtra(BatteryManager.EXTRA_TEMPERATURE, -1));
        int charge = battery.getIntProperty(BatteryManager.BATTERY_PROPERTY_CHARGE_COUNTER);
        point.put("charge_uah", charge > 0 ? charge : JSONObject.NULL);
        if (android.os.Build.VERSION.SDK_INT >= 29) {
            point.put("thermal_status", getSystemService(PowerManager.class).getCurrentThermalStatus());
        }
        return point;
    }

    private void recordUnplugged(BufferedWriter writer, String phase, int sample) throws Exception {
        JSONObject point = powerSnapshot();
        if (point.getInt("plugged") != 0) throw new Exception("Power connected during battery trial.");
        if (point.optInt("thermal_status") >= 3 || point.optInt("temperature_deci_c") >= 430) {
            throw new Exception("Battery trial stopped at its thermal cutoff.");
        }
        point.put("phase", phase);
        point.put("sample", sample);
        writer.write(point.toString());
        writer.newLine();
        writer.flush();
    }

    private static String describe(Exception e) {
        String message = e.getMessage();
        return message == null || message.isEmpty()
                ? e.getClass().getSimpleName() : message;
    }
}
