package dev.cravewise.recipeqa;

import android.app.ActivityManager;
import android.content.Context;
import android.os.Build;
import android.os.PowerManager;
import android.os.SystemClock;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.concurrent.*;
import org.json.*;

final class LocalModel {
    static final String SHA = "3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597";
    private static final long SIZE = 2497281120L;
    private final Context context;
    private final File program, source;
    private Process active;
    private DataInputStream reader;
    private DataOutputStream writer;
    private String recipe, mode;
    private ScheduledFuture<?> idle;
    interface Progress { void show(String stage); }

    LocalModel(Context context) {
        this.context = context.getApplicationContext();
        program = new File(context.getApplicationInfo().nativeLibraryDir, "libcwanswer.so");
        File dir = context.getExternalFilesDir(null);
        source = dir == null ? null : new File(dir, "verify.gguf");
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
        if (Build.VERSION.SDK_INT < 30 || !Arrays.asList(Build.SUPPORTED_ABIS).contains("arm64-v8a")
                || !program.canExecute()) return "Local answers need Android 11 or later and the arm64 runtime.";
        if (!installed(weights()) && (source == null || !source.canRead() || source.length() != SIZE))
            return "Install the pinned 2.50 GB model to ask a question. You can still read the recipe.";
        ActivityManager.MemoryInfo mem = memory();
        boolean warm = active != null && active.isAlive();
        if (mem.lowMemory || mem.totalMem < 6000000000L || mem.availMem < (warm ? mem.threshold : 3100000000L))
            return "The model needs more free memory. Close another app or read the source steps.";
        if (hot()) return "The phone is too warm. You can read the recipe while it cools.";
        return null;
    }

    synchronized void cancel() {
        if (idle != null) idle.cancel(false);
        if (active != null) active.destroyForcibly();
        active = null;
        recipe = null;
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

    private File weights() {
        return new File(context.getNoBackupFilesDir(), SHA + ".gguf");
    }

    // The only writer of this app-private path is the verified import below. The
    // external staging file may change at any time, including during the copy.
    private static boolean installed(File file) {
        return file.isFile() && file.length() == SIZE && !file.canWrite();
    }

    private static synchronized File snapshot(File source, File destination, Progress progress) throws Exception {
        if (installed(destination)) return destination;
        File cache = destination.getParentFile();
        File file = new File(cache, "recipe-lab-import.partial");
        if (file.exists() && !file.delete()) throw new IOException("Cannot clear an interrupted model import.");
        if (cache.getUsableSpace() < SIZE + 128L * 1024 * 1024)
            throw new IOException("Free 2.7 GB for the read-only model copy.");
        progress.show("Checking the model on this phone…");
        MessageDigest hash = MessageDigest.getInstance("SHA-256");
        long count = 0;
        try {
            try (InputStream in = new FileInputStream(source); FileOutputStream out = new FileOutputStream(file)) {
                byte[] buffer = new byte[1024 * 1024];
                int n;
                while ((n = in.read(buffer)) != -1) {
                    if (Thread.currentThread().isInterrupted()) throw new InterruptedException();
                    count += n;
                    if (count > SIZE) throw new IOException("Model length differs from the pin.");
                    hash.update(buffer, 0, n);
                    out.write(buffer, 0, n);
                }
                out.getFD().sync();
            }
            StringBuilder hex = new StringBuilder();
            for (byte b : hash.digest()) hex.append(String.format(java.util.Locale.ROOT, "%02x", b));
            if (count != SIZE || !SHA.contentEquals(hex)) throw new IOException("The model checksum differs from the research pin.");
            if (!file.setReadOnly()) throw new IOException("Cannot protect the model copy.");
            java.nio.file.Files.move(file.toPath(), destination.toPath(),
                    java.nio.file.StandardCopyOption.ATOMIC_MOVE, java.nio.file.StandardCopyOption.REPLACE_EXISTING);
            return destination;
        } finally { file.delete(); }
    }

    private static void frame(DataOutputStream out, String text, int limit) throws IOException {
        byte[] data = text.getBytes(StandardCharsets.UTF_8);
        if (data.length > limit) throw new IOException("Recipe text exceeds the local context limit.");
        out.writeInt(data.length);
        out.write(data);
    }

    // Each caller serializes turns on one worker. Cancellation never takes a lock held
    // during hashing, prompt evaluation, or a blocking pipe read.
    JSONObject generate(JSONObject evidence, JSONArray history, String q, ScheduledExecutorService timer,
                        Progress progress) throws Exception {
        long start = SystemClock.elapsedRealtime();
        String prefix = evidence.toString();
        if (RecipeAnswer.DIRECTIVE.matcher(prefix).find() || RecipeAnswer.DIRECTIVE.matcher(q).find())
            throw new IOException("Unsupported instructions in recipe text.");
        String reason = unavailable();
        if (reason != null) { cancel(); throw new IOException(reason); }
        boolean cold;
        synchronized (this) {
            if (idle != null) idle.cancel(false);
            cold = active == null || !active.isAlive() || !prefix.equals(recipe);
            if (cold) cancel();
        }
        long verifiedMs = 0;
        if (cold) {
            File weights = snapshot(source, weights(), progress);
            verifiedMs = SystemClock.elapsedRealtime() - start;
            progress.show("Opening the local model…");
            ActivityManager.MemoryInfo mem = memory();
            mode = mem.totalMem >= 10L * 1024 * 1024 * 1024 && mem.availMem >= 5600000000L ? "repack" : "compact";
            ProcessBuilder builder = new ProcessBuilder(program.getPath(), weights.getPath(), mode);
            builder.environment().put("LD_LIBRARY_PATH", program.getParent());
            builder.redirectError(new File("/dev/null"));
            synchronized (this) {
                if (Thread.currentThread().isInterrupted()) throw new InterruptedException();
                active = builder.start();
                reader = new DataInputStream(new BufferedInputStream(active.getInputStream()));
                writer = new DataOutputStream(new BufferedOutputStream(active.getOutputStream()));
                recipe = prefix;
            }
        }
        final Process child;
        synchronized (this) {
            child = active;
            if (child == null || Thread.currentThread().isInterrupted()) throw new InterruptedException();
        }
        ScheduledFuture<?> deadline = timer.schedule(child::destroyForcibly, 90, TimeUnit.SECONDS);
        ScheduledFuture<?> guard = timer.scheduleWithFixedDelay(() -> {
            if (hot() || memory().lowMemory) child.destroyForcibly();
        }, 2, 2, TimeUnit.SECONDS);
        try {
            if (cold) frame(writer, prefix, 24576);
            writer.writeInt(history.length());
            for (int i = 0; i < history.length(); i++) {
                JSONObject turn = history.getJSONObject(i);
                frame(writer, turn.getString("question"), 1200);
                frame(writer, turn.getString("shown"), 8192);
            }
            frame(writer, q, 8192);
            writer.flush();
            String line = reader.readLine();
            if ("TOO_LONG".equals(line)) throw new IOException("This recipe exceeds the model's context. Open its source steps.");
            if (!"READ".equals(line)) throw new IOException("The local model could not open this recipe.");
            progress.show("Reading the recipe and your question…");
            if (!"WRITE".equals(reader.readLine())) throw new IOException("Recipe reading was interrupted.");
            long first = SystemClock.elapsedRealtime() - start;
            progress.show("Writing a cited answer…");
            line = reader.readLine();
            if (line == null) throw new IOException("Local generation was interrupted.");
            JSONObject result = new JSONObject(line);
            int length = result.getInt("bytes");
            if (length <= 0 || length > 8192) throw new IOException("Invalid answer length.");
            byte[] raw = new byte[length];
            reader.readFully(raw);
            synchronized (this) {
                if (active != child) throw new InterruptedException();
                idle = timer.schedule(() -> {
                    synchronized (LocalModel.this) { if (active == child) cancel(); }
                }, 120, TimeUnit.SECONDS);
            }
            return result.put("raw", new String(raw, StandardCharsets.UTF_8)).put("memory_mode", mode)
                .put("prepare_ms", verifiedMs).put("first_token_wall_ms", first)
                .put("wall_ms", SystemClock.elapsedRealtime() - start);
        } catch (Exception e) {
            cancel();
            throw e;
        } finally { deadline.cancel(false); guard.cancel(false); }
    }
}
