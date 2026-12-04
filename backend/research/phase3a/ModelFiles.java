package dev.cravewise.recipeqa;

import android.system.ErrnoException;
import android.system.Os;
import android.system.OsConstants;
import android.system.StructStat;
import java.io.*;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;
import java.security.MessageDigest;
import java.util.function.LongConsumer;

final class ModelFiles {
    enum Pin {
        // Qwen/Qwen2.5-1.5B-Instruct-GGUF @ 91cad51170dc346986eccefdc2dd33a9da36ead9
        SMALL("Qwen2.5-1.5B-Instruct-Q4_K_M", 1117320736L,
                "6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e"),
        CULINARY("Tony-Culinary-1.5B-Q4_K_M", 986005312L,
                "2cd29ea31c2e3b28962f0a5c65cd8c315c3d59fdd562193e026608e94000f51f"),
        // unsloth/Qwen3-4B-Instruct-2507-GGUF @ a06e946bb6b655725eafa393f4a9745d460374c9
        LARGE("Qwen3-4B-Instruct-2507-Q4_K_M", 2497281120L,
                "3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597");

        final String name, sha;
        final long bytes;

        static final String SMALL_URL = "https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/"
                + "91cad51170dc346986eccefdc2dd33a9da36ead9/qwen2.5-1.5b-instruct-q4_k_m.gguf";

        Pin(String name, long bytes, String sha) {
            this.name = name;
            this.bytes = bytes;
            this.sha = sha;
        }
    }

    static final class Selection {
        final File file;
        final Pin pin;

        Selection(File file, Pin pin) {
            this.file = file;
            this.pin = pin;
        }
    }

    private final File dir, installed, legacy, incoming, checking, external;
    private final File download, review;

    /** The app reads only its verified, private download. */
    ModelFiles(File dir) {
        this(dir, false);
    }

    ModelFiles(File dir, boolean allowReview) {
        this.dir = dir;
        installed = new File(dir, "recipe-assistant-" + Pin.SMALL.sha + ".gguf");
        review = allowReview ? new File(dir, "recipe-assistant-" + Pin.CULINARY.sha + ".gguf") : null;
        download = new File(dir, "recipe-assistant.partial");
        legacy = incoming = checking = external = null;
    }

    ModelFiles(File dir, File externalDir) {
        this.dir = dir;
        installed = new File(dir, "recipe-lab-model.gguf");
        legacy = new File(dir, Pin.LARGE.sha + ".gguf");
        incoming = new File(dir, "recipe-lab-model.incoming");
        checking = new File(dir, "recipe-lab-model.checking");
        external = externalDir == null ? null : new File(externalDir, "verify.gguf");
        download = review = null;
    }

    private static boolean privateFile(StructStat stat) {
        return OsConstants.S_ISREG(stat.st_mode) && stat.st_nlink == 1
                && stat.st_uid == android.os.Process.myUid();
    }

    private static Selection privateModel(File file, boolean readonly) {
        try {
            StructStat stat = Os.lstat(file.getPath());
            if (!privateFile(stat) || (readonly && (stat.st_mode & 0222) != 0)) return null;
            return selection(file, stat.st_size);
        } catch (ErrnoException e) { return null; }
    }

    private static Selection selection(File file, long bytes) {
        for (Pin pin : Pin.values()) if (pin.bytes == bytes) return new Selection(file, pin);
        return null;
    }

    Selection select() {
        if (download != null) {
            if (review != null) {
                Selection candidate = privateModel(review, true);
                if (candidate != null && candidate.pin == Pin.CULINARY) return candidate;
            }
            Selection selected = privateModel(installed, true);
            return selected != null && selected.pin == Pin.SMALL ? selected : null;
        }
        Selection selected = privateModel(incoming, false);
        if (selected == null) selected = privateModel(checking, false);
        if (selected == null) selected = privateModel(installed, true);
        if (selected == null) selected = legacyModel();
        if (selected == null && external != null && external.isFile() && external.canRead())
            selected = selection(external, external.length());
        return selected;
    }

    boolean needsInstall(Selection selected) { return !installed.equals(selected.file) && !selected.file.equals(review); }

    private Selection legacyModel() {
        Selection model = privateModel(legacy, true);
        return model != null && model.pin == Pin.LARGE ? model : null;
    }

    // Publish a closed adb/run-as upload by renaming it to the private .incoming path.
    // That inode is hashed in place. The external compatibility path requires a snapshot.
    File prepare(Selection selected, LocalModel.Progress progress, Runnable check) throws Exception {
        if (download != null) {
            check.run();
            Selection current = select();
            if (current == null || current.pin != selected.pin) throw new IOException("The installed model changed. Ask again.");
            return current.file;
        }
        synchronized (ModelFiles.class) {
            check.run();
            File partial = new File(dir, "recipe-lab-import.partial");
            Files.deleteIfExists(partial.toPath());
            if (privateModel(installed, true) == null && legacyModel() != null)
                promote(legacy);
            if (selected.file.equals(legacy) || selected.file.equals(installed)) {
                Selection current = privateModel(installed, true);
                if (current == null || current.pin != selected.pin) throw new IOException("The installed model changed. Ask again.");
                return installed;
            }
            progress.show("Checking the model on this phone…");
            if (selected.file.equals(incoming) || selected.file.equals(checking)) {
                // A concurrent USB installer may publish a new incoming file at any
                // time. Claim this closed file before hashing and promoting it.
                if (selected.file.equals(incoming))
                    Files.move(incoming.toPath(), checking.toPath(), StandardCopyOption.ATOMIC_MOVE,
                            StandardCopyOption.REPLACE_EXISTING);
                FileDescriptor fd = Os.open(checking.getPath(), OsConstants.O_RDONLY | OsConstants.O_NOFOLLOW
                        | OsConstants.O_NONBLOCK | OsConstants.O_CLOEXEC, 0);
                try (InputStream in = new FileInputStream(fd)) {
                    StructStat before = Os.fstat(fd);
                    if (!privateFile(before) || before.st_size != selected.pin.bytes)
                        throw new IOException("The staged model changed. Stage the complete file again.");
                    Os.fchmod(fd, 0400);
                    verify(in, null, selected.pin, check, bytes -> {});
                    StructStat after = Os.lstat(checking.getPath());
                    if (!privateFile(after) || before.st_ino != after.st_ino || before.st_dev != after.st_dev
                            || before.st_size != after.st_size || before.st_mtime != after.st_mtime)
                        throw new IOException("The staged model changed during verification.");
                    Os.fsync(fd);
                    check.run();
                    promote(checking);
                } catch (InvalidModel e) {
                    Files.deleteIfExists(checking.toPath());
                    throw e;
                } finally { if (fd.valid()) Os.close(fd); }
            } else {
                if (dir.getUsableSpace() < selected.pin.bytes + 16L * 1024 * 1024)
                    throw new IOException("Free model storage or stage the file directly in the app’s private directory.");
                Files.createFile(partial.toPath());
                try {
                    try (InputStream in = new FileInputStream(selected.file); FileOutputStream out = new FileOutputStream(partial)) {
                        verify(in, out, selected.pin, check, bytes -> {});
                        Os.fchmod(out.getFD(), 0400);
                        out.getFD().sync();
                    }
                    check.run();
                    promote(partial);
                } finally { Files.deleteIfExists(partial.toPath()); }
            }
            return installed;
        }
    }

    static final class InvalidModel extends IOException {
        InvalidModel(String message) { super(message); }
    }

    private static void verify(InputStream in, OutputStream out, Pin pin, Runnable check, LongConsumer progress)
            throws Exception {
        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        byte[] buffer = new byte[1024 * 1024];
        long count = 0;
        for (int n; (n = in.read(buffer)) != -1;) {
            check.run();
            count += n;
            if (count > pin.bytes) throw new InvalidModel("Model length differs from the pin.");
            digest.update(buffer, 0, n);
            if (out != null) out.write(buffer, 0, n);
            progress.accept(count);
        }
        byte[] expected = new byte[32];
        for (int i = 0; i < expected.length; i++)
            expected[i] = (byte) Integer.parseInt(pin.sha.substring(2 * i, 2 * i + 2), 16);
        if (count != pin.bytes || !MessageDigest.isEqual(digest.digest(), expected))
            throw new InvalidModel("The model checksum differs from the research pin.");
    }

    boolean hasDownloadSpace(Pin pin) {
        return dir.getUsableSpace() >= pin.bytes + 32L * 1024 * 1024;
    }

    void writeDownload(InputStream in, Pin pin, Runnable check, LongConsumer progress, Runnable verifying) throws Exception {
        FileDescriptor fd = Os.open(download.getPath(), OsConstants.O_CREAT | OsConstants.O_EXCL
                | OsConstants.O_WRONLY | OsConstants.O_NOFOLLOW | OsConstants.O_CLOEXEC, 0600);
        try {
            // FileOutputStream(FileDescriptor) leaves the supplied descriptor owned by this method.
            try (FileOutputStream out = new FileOutputStream(fd)) {
                verify(in, out, pin, check, progress);
                verifying.run();
                Os.fchmod(fd, 0400);
                Os.fsync(fd);
            }
        } finally { if (fd.valid()) Os.close(fd); }
    }

    void publishDownload(Pin pin) throws IOException {
        File destination = pin == Pin.SMALL ? installed : pin == Pin.CULINARY ? review : null;
        Selection partial = privateModel(download, true);
        if (destination == null || partial == null || partial.pin != pin) throw new InvalidModel("Incomplete model file.");
        Files.move(download.toPath(), destination.toPath(), StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING);
    }

    void discardDownload() throws IOException {
        deleteIfPresent(download);
    }

    void removeDownload() throws IOException, ErrnoException {
        discardDownload();
        boolean deleted = deleteIfPresent(installed);
        if (review != null) deleted |= deleteIfPresent(review);
        if (deleted) syncDirectory();
    }

    private static boolean deleteIfPresent(File file) throws IOException {
        if (file.delete()) return true;
        if (file.exists()) throw new IOException("Could not remove the model file.");
        return false;
    }

    private void promote(File file) throws IOException, ErrnoException {
        moveToInstalled(file);
        syncDirectory();
    }

    private void moveToInstalled(File file) throws IOException {
        Files.move(file.toPath(), installed.toPath(), StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING);
    }

    void syncDirectory() throws ErrnoException {
        FileDescriptor fd = Os.open(dir.getPath(), OsConstants.O_RDONLY | OsConstants.O_NOFOLLOW | OsConstants.O_CLOEXEC, 0);
        try { Os.fsync(fd); } finally { Os.close(fd); }
    }
}
