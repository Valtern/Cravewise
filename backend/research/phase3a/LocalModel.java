package dev.cravewise.recipeqa;

import android.app.ActivityManager;
import android.content.Context;
import android.os.Build;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;
import org.json.JSONObject;

final class LocalModel {
    static final String SHA = "3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597";
    private final Context context;
    private final File program, model;
    private Process active;

    LocalModel(Context context) {
        this.context = context;
        program = new File(context.getApplicationInfo().nativeLibraryDir, "libcwanswer.so");
        File dir = context.getExternalFilesDir(null);
        model = dir == null ? null : new File(dir, "verify.gguf");
    }

    String unavailable() {
        if (Build.VERSION.SDK_INT < 30)
            return "On-device answers require Android 11 or later for app-isolated model storage.";
        if (!Arrays.asList(Build.SUPPORTED_ABIS).contains("arm64-v8a") || !program.canExecute())
            return "On-device answers require the arm64 research runtime.";
        if (model == null || !model.canRead() || model.length() != 2497281120L)
            return "The pinned 2.50 GB model is missing or incomplete. Cooking instructions are available below.";
        ActivityManager.MemoryInfo mem = new ActivityManager.MemoryInfo();
        context.getSystemService(ActivityManager.class).getMemoryInfo(mem);
        if (mem.lowMemory || mem.totalMem < 6000000000L || mem.availMem < 3100000000L)
            return "There is too little available memory for the local model. Close other apps or use the recipe below.";
        if (Build.VERSION.SDK_INT >= 29 && context.getSystemService(android.os.PowerManager.class)
                .getCurrentThermalStatus() >= android.os.PowerManager.THERMAL_STATUS_SEVERE)
            return "The phone is too warm for local generation. The recipe is available below.";
        return null;
    }

    synchronized void cancel() {
        if (active != null) active.destroyForcibly();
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

    private void verify() throws Exception {
        MessageDigest hash = MessageDigest.getInstance("SHA-256");
        try (InputStream stream = new FileInputStream(model)) {
            byte[] buffer = new byte[1024 * 1024];
            int n;
            while ((n = stream.read(buffer)) != -1) {
                if (Thread.currentThread().isInterrupted()) throw new InterruptedException();
                hash.update(buffer, 0, n);
            }
        }
        StringBuilder hex = new StringBuilder();
        for (byte b : hash.digest()) hex.append(String.format(java.util.Locale.ROOT, "%02x", b));
        if (!SHA.contentEquals(hex)) throw new IOException("The model checksum differs from the research pin.");
    }

    JSONObject generate(JSONObject prompt, ScheduledExecutorService timer) throws Exception {
        byte[] data = prompt.toString().getBytes(StandardCharsets.UTF_8);
        if (data.length > 24576 || RecipeAnswer.DIRECTIVE.matcher(prompt.toString()).find())
            throw new IOException("Unsupported evidence");
        String capability = unavailable();
        if (capability != null) throw new IOException(capability);
        long start = android.os.SystemClock.elapsedRealtime();
        verify();
        ActivityManager.MemoryInfo memory = new ActivityManager.MemoryInfo();
        context.getSystemService(ActivityManager.class).getMemoryInfo(memory);
        // The Galaxy used about 5.1 GiB with repacked weights and 2.7 GiB without them.
        String mode = memory.totalMem >= 10L * 1024 * 1024 * 1024 && memory.availMem >= 5600000000L
                ? "repack" : "compact";
        ProcessBuilder builder = new ProcessBuilder(program.getPath(), model.getPath(), mode);
        builder.environment().put("LD_LIBRARY_PATH", program.getParent());
        builder.redirectError(new File("/dev/null"));
        Process child;
        synchronized (this) {
            if (Thread.currentThread().isInterrupted()) throw new InterruptedException();
            active = child = builder.start();
        }
        ScheduledFuture<?> deadline = timer.schedule(child::destroyForcibly, 90, TimeUnit.SECONDS);
        try {
            try (OutputStream stdin = child.getOutputStream()) { stdin.write(data); }
            String output = read(child.getInputStream(), 8192);
            if (child.waitFor() != 0) throw new IOException("Local inference did not complete.");
            int newline = output.indexOf('\n');
            if (newline < 0) throw new IOException("Missing inference result");
            return new JSONObject(output.substring(0, newline)).put("raw", output.substring(newline + 1).trim())
                    .put("memory_mode", mode).put("wall_ms", android.os.SystemClock.elapsedRealtime() - start);
        } finally {
            deadline.cancel(false);
            child.destroyForcibly();
            synchronized (this) { active = null; }
        }
    }
}
