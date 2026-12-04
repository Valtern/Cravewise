package dev.cravewise.recipeqa;

import android.content.Context;
import android.content.ContentResolver;
import android.net.Uri;
import android.os.CancellationSignal;
import android.os.ParcelFileDescriptor;
import android.system.Os;
import android.os.SystemClock;
import android.system.ErrnoException;
import android.system.OsConstants;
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
    private final boolean allowReview;
    private final ContentResolver resolver;
    private final ExecutorService worker = Executors.newSingleThreadExecutor();
    private Transfer transfer;
    private boolean removing;
    private String stage = "idle", message = "";

    private static final class Transfer {
        final Uri source;
        final ModelFiles.Pin pin;
        final CancellationSignal signal = new CancellationSignal();

        Transfer(Uri source) {
            this.source = source;
            pin = source == null ? ModelFiles.Pin.SMALL : ModelFiles.Pin.CULINARY;
        }
        final long started = SystemClock.elapsedRealtime();
        volatile boolean cancelled, verifying;
        volatile long received;
        boolean published;

        void check() {
            if (cancelled || SystemClock.elapsedRealtime() - started > MAX_DURATION) throw new CancellationException();
        }
    }

    private ModelDownload(Context context) {
        allowReview = (context.getApplicationInfo().flags & android.content.pm.ApplicationInfo.FLAG_DEBUGGABLE) != 0;
        resolver = context.getApplicationContext().getContentResolver();
        files = new ModelFiles(context.getNoBackupFilesDir(), allowReview);
        worker.execute(() -> {
            try { files.discardDownload(); } catch (IOException ignored) {}
        });
    }

    synchronized Map<String, Object> status(boolean supported) {
        ModelFiles.Selection selected = files.select();
        boolean installed = selected != null;
        long total = installed ? selected.pin.bytes : transfer == null ? ModelFiles.Pin.SMALL.bytes : transfer.pin.bytes;
        Map<String, Object> state = new HashMap<>();
        state.put("supported", supported);
        state.put("installed", installed);
        state.put("downloading", transfer != null && !removing);
        state.put("received", installed ? total : transfer == null ? 0L : transfer.received);
        state.put("total", total);
        state.put("canImportReview", supported && canImport());
        state.put("reviewModel", installed && selected.pin == ModelFiles.Pin.CULINARY);
        String currentStage = stage, currentMessage = message;
        if (!supported) {
            currentStage = "unsupported";
            currentMessage = "Local answers need Android 11 or later and the ARM64 runtime.";
        } else if (removing) {
            currentStage = "removing";
            currentMessage = "Removing the local model…";
        } else if (transfer != null) {
            currentStage = transfer.cancelled ? "cancelling" : transfer.verifying ? "verifying" : transfer.source != null ? "importing" : "downloading";
            currentMessage = transfer.cancelled ? "Cancelling the download…"
                    : transfer.verifying ? "Checking the model…" : transfer.source != null ? "Importing the review model…" : "Downloading the local model…";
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
        startTransfer(null);
        return true;
    }

    synchronized boolean canImport() {
        return allowReview && !removing && transfer == null && files.select() == null;
    }

    synchronized boolean importReview(Uri uri) {
        if (!canImport() || uri == null || !"content".equals(uri.getScheme())) return false;
        startTransfer(uri);
        return true;
    }

    private void startTransfer(Uri uri) {
        Transfer next = new Transfer(uri);
        transfer = next;
        worker.execute(() -> download(next));
    }

    synchronized void cancel() {
        if (transfer != null && !transfer.published) {
            transfer.cancelled = true;
            transfer.signal.cancel();
        }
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
        String failure = next.source == null ? "The model download was interrupted. Check your connection and try again."
                : "Could not read the review file. Choose the model saved on this device.";
        boolean installed = false;
        try {
            files.discardDownload();
            next.check();
            if (!files.hasDownloadSpace(next.pin)) {
                failure = "Free at least 1.2 GB of device storage and try again.";
            } else {
                if (next.source == null) fetch(next);
                else readReview(next);
                synchronized (this) {
                    next.check();
                    files.publishDownload(next.pin);
                    next.published = true;
                    installed = true;
                }
                files.syncDirectory();
            }
        } catch (CancellationException ignored) {
            // A cancelled transfer cannot publish its partial file.
        } catch (ModelFiles.InvalidModel ignored) {
            failure = next.source == null ? "The downloaded model failed verification. Try the download again."
                    : "This file does not match the culinary review model. Choose the 986 MB review file.";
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
                        message = next.source == null ? "Model download cancelled. You can start it again." : "Model import cancelled.";
                    } else {
                        stage = "error";
                        message = failure;
                    }
                }
            }
        }
    }

    private void readReview(Transfer next) throws Exception {
        // Local, seekable documents have a known length and support bounded, cancellable copying.
        try (ParcelFileDescriptor fd = resolver.openFileDescriptor(next.source, "r", next.signal)) {
            if (fd == null || !OsConstants.S_ISREG(Os.fstat(fd.getFileDescriptor()).st_mode)
                    || fd.getStatSize() != next.pin.bytes) throw new ModelFiles.InvalidModel("Unexpected document size.");
            try (InputStream in = new ParcelFileDescriptor.AutoCloseInputStream(fd)) {
                files.writeDownload(in, next.pin, next::check, value -> next.received = value, () -> next.verifying = true);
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
                    files.writeDownload(in, next.pin, next::check, value -> next.received = value, () -> next.verifying = true);
                }
                return;
            } finally { conn.disconnect(); }
        }
        throw new IOException("Too many model redirects.");
    }
}
