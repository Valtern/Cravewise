package dev.cravewise.recipeqa;

import android.app.ActivityManager;
import android.content.Context;
import android.os.Build;
import android.os.PowerManager;
import android.os.SystemClock;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.Iterator;
import java.util.concurrent.*;
import org.json.*;

final class LocalModel {
    private static final long HEADROOM = 256L * 1024 * 1024;
    private static final String MODE = "compact";
    private static final int ADVICE = 0x100, CONVERSATION = 0x200;
    private static final int TRADITIONAL = 0x400, SIMPLIFIED = 0x800;
    private final Context context;
    private final File program;
    private final ModelFiles models;
    private Session active;
    private ScheduledFuture<?> idle, guard;
    private long generation;
    interface Progress { void show(String stage); }

    private static final class Session {
        final Process child;
        final DataInputStream reader;
        final DataOutputStream writer;
        final String prefix;
        final ModelFiles.Pin pin;

        Session(Process child, String prefix, ModelFiles.Pin pin) {
            this.child = child;
            this.prefix = prefix;
            this.pin = pin;
            reader = new DataInputStream(new BufferedInputStream(child.getInputStream()));
            writer = new DataOutputStream(new BufferedOutputStream(child.getOutputStream()));
        }
    }

    LocalModel(Context context) {
        this(context, new ModelFiles(context.getNoBackupFilesDir(), context.getExternalFilesDir(null)));
    }

    LocalModel(Context context, ModelFiles models) {
        this.context = context.getApplicationContext();
        program = new File(context.getApplicationInfo().nativeLibraryDir, "libcwanswer.so");
        this.models = models;
    }

    boolean supported() {
        return Build.VERSION.SDK_INT >= 30 && android.os.Process.is64Bit()
                && Arrays.asList(Build.SUPPORTED_ABIS).contains("arm64-v8a") && program.canExecute();
    }

    private ActivityManager.MemoryInfo memory() {
        ActivityManager.MemoryInfo info = new ActivityManager.MemoryInfo();
        context.getSystemService(ActivityManager.class).getMemoryInfo(info);
        return info;
    }

    private boolean hot() {
        return Build.VERSION.SDK_INT >= 29 && context.getSystemService(PowerManager.class)
                .getCurrentThermalStatus() >= PowerManager.THERMAL_STATUS_SEVERE;
    }

    synchronized String unavailable() {
        ModelFiles.Selection selected = models.select();
        return unavailable(selected, warm(selected) && !models.needsInstall(selected));
    }

    private boolean warm(ModelFiles.Selection selected) {
        return selected != null && active != null && active.pin == selected.pin && active.child.isAlive();
    }

    private String unavailable(ModelFiles.Selection selected, boolean warm) {
        if (!supported()) return "Local answers need Android 11 or later and the arm64 runtime.";
        if (selected == null) return "Install the pinned 1.12 GB model to ask a question. You can still read the recipe.";
        ActivityManager.MemoryInfo mem = memory();
        long required = warm ? mem.threshold : mem.threshold + selected.pin.bytes + HEADROOM;
        if (mem.lowMemory || mem.availMem < required)
            return "The model needs more free memory. Close another app or read the source steps.";
        if (hot()) return "The phone is too warm. You can read the recipe while it cools.";
        return null;
    }

    synchronized void cancel() {
        ++generation;
        release();
    }

    private void release() {
        if (idle != null) idle.cancel(false);
        if (guard != null) guard.cancel(false);
        if (active != null) active.child.destroyForcibly();
        active = null;
        idle = guard = null;
    }

    static String read(InputStream input, int limit) throws IOException {
        try (InputStream stream = input; ByteArrayOutputStream bytes = new ByteArrayOutputStream()) {
            byte[] chunk = new byte[8192];
            int n;
            while ((n = stream.read(chunk)) != -1) {
                if (bytes.size() + n > limit) throw new IOException("Input exceeds limit");
                bytes.write(chunk, 0, n);
            }
            return bytes.toString("UTF-8");
        }
    }

    private synchronized void check(long ticket) {
        if (ticket != generation || Thread.currentThread().isInterrupted()) throw new CancellationException();
    }

    private static void frame(DataOutputStream out, String text, int limit) throws IOException {
        byte[] data = text.getBytes(StandardCharsets.UTF_8);
        if (data.length > limit) throw new IOException("Recipe text exceeds the local context limit.");
        out.writeInt(data.length);
        out.write(data);
    }

    // Each caller serializes turns on one worker. Cancellation never takes a lock held
    // during hashing, prompt evaluation, or a blocking pipe read.
    JSONObject generate(String recipe, JSONArray history, String q, ScheduledExecutorService timer,
                        Progress progress) throws Exception {
        long start = SystemClock.elapsedRealtime();
        if (history.length() > 4 || q.length() > 24576) throw new IOException("Local prompt exceeds its limit.");
        if (RecipeAnswer.directive(recipe) || RecipeAnswer.directive(q))
            throw new IOException("Unsupported instructions in recipe text.");
        int turnMode = 0;
        int languageFlag = 0;
        String question = q;
        String reference = "";
        if (q.trim().startsWith("{")) {
            JSONObject input = new JSONObject(q);
            if (input.has("mode")) {
                Object mode = input.remove("mode");
                if ("advice".equals(mode)) turnMode = ADVICE;
                else if ("conversation".equals(mode)) turnMode = CONVERSATION;
                else if (!"grounded".equals(mode)) throw new IOException("Invalid local answer mode.");
                question = input.toString();
            }
            if (turnMode != 0) {
                if (input.has("language")) {
                    Object language = input.get("language");
                    if ("zh-Hant".equals(language)) languageFlag = TRADITIONAL;
                    else if ("zh-Hans".equals(language)) languageFlag = SIMPLIFIED;
                    else throw new IOException("Invalid local answer language.");
                }
                Object current = input.opt("current_question");
                if (!(current instanceof String) || ((String) current).trim().isEmpty())
                    throw new IOException("A current question is required.");
                question = (String) current;
                JSONObject context = new JSONObject();
                JSONObject limits = input.optJSONObject("applied_limits");
                if (limits != null) context.put("applied_limits", limits);
                String guide = input.optString("cooking_reference", "");
                if (!guide.isEmpty()) context.put("cooking_reference", guide);
                String earlier = input.optString("previous_cooking_question", "");
                if (!earlier.isEmpty() && earlier.length() <= 300) context.put("previous_question", earlier);
                JSONArray ingredients = input.optJSONArray("relevant_ingredients");
                if (ingredients != null && ingredients.length() != 0) context.put("ingredients", ingredients);
                JSONObject passages = input.optJSONObject("relevant_passages");
                if (passages != null && passages.length() != 0) {
                    JSONArray excerpts = new JSONArray();
                    for (Iterator<String> ids = passages.keys(); ids.hasNext();)
                        excerpts.put(passages.getString(ids.next()));
                    context.put("recipe_excerpts", excerpts);
                }
                if (context.length() != 0) {
                    String serialized = context.toString();
                    if (serialized.getBytes(StandardCharsets.UTF_8).length <= 8192) reference = serialized;
                }
            }
        }
        String prefix = JSONObject.quote(recipe);
        ModelFiles.Selection selected = models.select();
        final long ticket;
        final boolean cold;
        synchronized (this) {
            if (Thread.currentThread().isInterrupted()) throw new InterruptedException();
            cold = !warm(selected) || !prefix.equals(active.prefix) || models.needsInstall(selected);
            if (cold) release();
            String reason = unavailable(selected, !cold);
            if (reason != null) { cancel(); throw new IOException(reason); }
            if (idle != null) idle.cancel(false);
            idle = null;
            ticket = ++generation;
        }
        long verifiedMs = 0;
        ScheduledFuture<?> deadline = null;
        try {
            final Session session;
            if (cold) {
                File weights = models.prepare(selected, progress, () -> check(ticket));
                verifiedMs = SystemClock.elapsedRealtime() - start;
                progress.show("Opening the local model…");
                ProcessBuilder builder = new ProcessBuilder(program.getPath(), weights.getPath(), MODE);
                builder.environment().put("LD_LIBRARY_PATH", program.getParent());
                builder.environment().remove("GGML_BACKEND_PATH");
                builder.redirectError(new File("/dev/null"));
                synchronized (this) {
                    check(ticket);
                    String reason = unavailable(selected, false);
                    if (reason != null) throw new IOException(reason);
                    active = new Session(builder.start(), prefix, selected.pin);
                    final Session started = active;
                    guard = timer.scheduleWithFixedDelay(() -> {
                        ActivityManager.MemoryInfo mem = memory();
                        if (hot() || mem.lowMemory || mem.availMem < mem.threshold) {
                            synchronized (LocalModel.this) { if (active == started) cancel(); }
                        }
                    }, 2, 2, TimeUnit.SECONDS);
                }
            }
            synchronized (this) {
                check(ticket);
                session = active;
            }
            deadline = timer.schedule(() -> {
                synchronized (LocalModel.this) { if (generation == ticket && idle == null) cancel(); }
            }, 90, TimeUnit.SECONDS);
            DataOutputStream writer = session.writer;
            DataInputStream reader = session.reader;
            if (cold) frame(writer, prefix, 24576);
            writer.writeInt(turnMode | languageFlag | history.length());
            for (int i = 0; i < history.length(); i++) {
                JSONObject turn = history.getJSONObject(i);
                frame(writer, turn.getString("question"), 1200);
                frame(writer, turn.getString("shown"), 8192);
            }
            if (turnMode != 0) frame(writer, reference, 8192);
            frame(writer, question, 8192);
            writer.flush();
            String line = reader.readLine();
            if ("TOO_LONG".equals(line)) throw new IOException(turnMode == 0
                    ? "This recipe exceeds the model's context. Open its source steps."
                    : "This question exceeds the model's context. Try a shorter question.");
            if (!"READ".equals(line)) throw new IOException("The local model could not open this recipe.");
            progress.show(turnMode == 0 ? "Reading the recipe and your question…" : "Reading your question…");
            if (!"WRITE".equals(reader.readLine())) throw new IOException("Recipe reading was interrupted.");
            long first = SystemClock.elapsedRealtime() - start;
            progress.show(turnMode == 0 ? "Writing a cited answer…" : "Writing an answer…");
            line = reader.readLine();
            if (line == null) throw new IOException("Local generation was interrupted.");
            JSONObject result = new JSONObject(line);
            int length = result.getInt("bytes");
            if (length <= 0 || length > 8192) throw new IOException("Invalid answer length.");
            byte[] raw = new byte[length];
            reader.readFully(raw);
            synchronized (this) {
                check(ticket);
                idle = timer.schedule(() -> {
                    synchronized (LocalModel.this) { if (generation == ticket) cancel(); }
                }, 120, TimeUnit.SECONDS);
            }
            return result.put("raw", new String(raw, StandardCharsets.UTF_8)).put("memory_mode", MODE)
                .put("model", session.pin.name)
                .put("prepare_ms", verifiedMs).put("first_token_wall_ms", first)
                .put("wall_ms", SystemClock.elapsedRealtime() - start);
        } catch (Exception e) {
            synchronized (this) { if (generation == ticket) cancel(); }
            throw e;
        } finally { if (deadline != null) deadline.cancel(false); }
    }
}
