package dev.cravewise.recipeqa;

import android.content.Context;
import android.os.SystemClock;
import android.system.ErrnoException;
import android.system.OsConstants;
import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.net.URI;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.CancellationException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.function.Consumer;
import javax.net.ssl.HttpsURLConnection;

/** The application owns one download, even when Android replaces the activity. */
final class ModelDownload {
    private static final URI PUBLISHER = URI.create(ModelFiles.Pin.SMALL_URL);
    private static final int MAX_REDIRECTS = 3;
    private static final long MAX_DURATION = 90L * 60 * 1000;
    private static ModelDownload instance;

    static synchronized ModelDownload get(Context context) {
        if (instance == null) instance = new ModelDownload(context);
        return instance;
    }

    final ModelFiles files;
    private final ExecutorService worker = Executors.newSingleThreadExecutor();
    private Transfer transfer;
    private boolean removing;
    private String stage = "idle", message = "";

    private static final class Transfer {
        final long started = SystemClock.elapsedRealtime();
        volatile boolean cancelled, verifying;
        volatile long received;
        boolean published;

        void check() {
            if (cancelled || SystemClock.elapsedRealtime() - started > MAX_DURATION) throw new CancellationException();
        }
    }

    private ModelDownload(Context context) {
        files = new ModelFiles(context.getNoBackupFilesDir());
        File oldCandidate = new File(context.getNoBackupFilesDir(),
                "recipe-assistant-2cd29ea31c2e3b28962f0a5c65cd8c315c3d59fdd562193e026608e94000f51f.gguf");
        worker.execute(() -> {
            try { files.discardDownload(); } catch (IOException ignored) {}
            // A retired preview model lives outside the active model paths. Retry cleanup on next launch.
            oldCandidate.delete();
        });
    }

    synchronized Map<String, Object> status(boolean supported) {
        boolean installed = files.select() != null;
        Map<String, Object> state = new HashMap<>();
        state.put("supported", supported);
        state.put("installed", installed);
        state.put("downloading", transfer != null && !removing);
        state.put("received", installed ? ModelFiles.Pin.SMALL.bytes : transfer == null ? 0L : transfer.received);
        state.put("total", ModelFiles.Pin.SMALL.bytes);
        String currentStage = stage, currentMessage = message;
        if (!supported) {
            currentStage = "unsupported";
            currentMessage = "Local answers need Android 11 or later and the ARM64 runtime.";
        } else if (removing) {
            currentStage = "removing";
            currentMessage = "Removing the local model…";
        } else if (transfer != null) {
            currentStage = transfer.cancelled ? "cancelling" : transfer.verifying ? "verifying" : "downloading";
            currentMessage = transfer.cancelled ? "Cancelling the download…"
                    : transfer.verifying ? "Checking the downloaded model…" : "Downloading the local model…";
        } else if (installed && stage.equals("idle")) {
            currentStage = "installed";
            currentMessage = "Local model installed.";
        }
        state.put("stage", currentStage);
        state.put("message", currentMessage);
        return state;
    }

    synchronized boolean start() {
        if (removing) return false;
        if (transfer != null || files.select() != null) return true;
        Transfer next = new Transfer();
        transfer = next;
        worker.execute(() -> download(next));
        return true;
    }

    synchronized void cancel() {
        if (transfer != null && !transfer.published) transfer.cancelled = true;
    }

    synchronized boolean remove(Consumer<Boolean> done) {
        if (removing) return false;
        removing = true;
        cancel();
        worker.execute(() -> {
            boolean removed = false;
            try {
                files.removeDownload();
                removed = true;
            } catch (IOException | ErrnoException ignored) {
                // The status below is safe to display.
            }
            synchronized (this) {
                removing = false;
                stage = removed ? "idle" : "error";
                message = removed ? "Local model removed." : "The phone could not remove the local model. Try again.";
            }
            done.accept(removed);
        });
        return true;
    }

    synchronized boolean mayGenerate() { return transfer == null && !removing; }

    private void download(Transfer next) {
        String failure = "The model download was interrupted. Check your connection and try again.";
        boolean installed = false;
        try {
            files.discardDownload();
            next.check();
            if (!files.hasDownloadSpace()) {
                failure = "Free at least 1.2 GB of device storage and try again.";
            } else {
                fetch(next);
                synchronized (this) {
                    next.check();
                    files.publishDownload();
                    next.published = true;
                    installed = true;
                }
                files.syncDirectory();
            }
        } catch (CancellationException ignored) {
            // A cancelled transfer cannot publish its partial file.
        } catch (ModelFiles.InvalidModel ignored) {
            failure = "The downloaded model failed verification. Try the download again.";
        } catch (Exception error) {
            Throwable cause = error;
            while (cause != null) {
                if (cause instanceof ErrnoException && ((ErrnoException) cause).errno == OsConstants.ENOSPC) {
                    failure = "The device ran out of storage. Free some space and try again.";
                    break;
                }
                cause = cause.getCause();
            }
            // Exceptions may contain signed URLs or local paths. Report only the fixed messages.
        } finally {
            try { files.discardDownload(); } catch (IOException ignored) {}
            synchronized (this) {
                transfer = null;
                if (!removing) {
                    if (installed || files.select() != null) {
                        stage = "installed";
                        message = "Local model installed.";
                    } else if (next.cancelled) {
                        stage = "cancelled";
                        message = "Model download cancelled. You can start it again.";
                    } else {
                        stage = "error";
                        message = failure;
                    }
                }
            }
        }
    }

    static boolean allowed(URI uri) {
        if (!"https".equalsIgnoreCase(uri.getScheme()) || uri.getRawUserInfo() != null
                || uri.getRawFragment() != null || (uri.getPort() != -1 && uri.getPort() != 443)) return false;
        String host = uri.getHost();
        if ("huggingface.co".equalsIgnoreCase(host))
            return PUBLISHER.getRawPath().equals(uri.getRawPath());
        return "us.aws.cdn.hf.co".equalsIgnoreCase(host) || "cas-bridge.xethub.hf.co".equalsIgnoreCase(host);
    }

    private void fetch(Transfer next) throws Exception {
        URI uri = PUBLISHER;
        for (int redirects = 0; redirects <= MAX_REDIRECTS; redirects++) {
            next.check();
            if (!allowed(uri)) throw new IOException("Unapproved model host.");
            HttpsURLConnection conn = (HttpsURLConnection) uri.toURL().openConnection();
            try {
                conn.setInstanceFollowRedirects(false);
                conn.setConnectTimeout(10_000);
                conn.setReadTimeout(10_000);
                conn.setUseCaches(false);
                conn.setRequestProperty("Accept-Encoding", "identity");
                int code = conn.getResponseCode();
                next.check();
                if (code == 301 || code == 302 || code == 303 || code == 307 || code == 308) {
                    String location = conn.getHeaderField("Location");
                    if (location == null || location.length() > 8192) throw new IOException("Invalid model redirect.");
                    uri = uri.resolve(location);
                    continue;
                }
                if (code != 200) throw new IOException("Model download failed.");
                long bytes = conn.getContentLengthLong();
                String encoding = conn.getContentEncoding();
                if ((bytes != -1 && bytes != ModelFiles.Pin.SMALL.bytes)
                        || (encoding != null && !"identity".equalsIgnoreCase(encoding)))
                    throw new ModelFiles.InvalidModel("Invalid model response.");
                try (InputStream in = conn.getInputStream()) {
                    files.writeDownload(in, next::check, value -> next.received = value, () -> next.verifying = true);
                }
                return;
            } finally { conn.disconnect(); }
        }
        throw new IOException("Too many model redirects.");
    }
}
