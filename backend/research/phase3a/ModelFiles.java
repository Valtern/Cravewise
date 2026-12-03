package dev.cravewise.recipeqa;

import android.system.ErrnoException;
import android.system.Os;
import android.system.OsConstants;
import android.system.StructStat;
import java.io.*;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;
import java.security.MessageDigest;

final class ModelFiles {
    enum Pin {
        // Qwen/Qwen2.5-1.5B-Instruct-GGUF @ 91cad51170dc346986eccefdc2dd33a9da36ead9
        SMALL("Qwen2.5-1.5B-Instruct-Q4_K_M", 1117320736L,
                "6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e"),
        // unsloth/Qwen3-4B-Instruct-2507-GGUF @ a06e946bb6b655725eafa393f4a9745d460374c9
        LARGE("Qwen3-4B-Instruct-2507-Q4_K_M", 2497281120L,
                "3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597");

        final String name, sha;
        final long bytes;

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

    ModelFiles(File dir, File externalDir) {
        this.dir = dir;
        installed = new File(dir, "recipe-lab-model.gguf");
        legacy = new File(dir, Pin.LARGE.sha + ".gguf");
        incoming = new File(dir, "recipe-lab-model.incoming");
        checking = new File(dir, "recipe-lab-model.checking");
        external = externalDir == null ? null : new File(externalDir, "verify.gguf");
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
        Selection selected = privateModel(incoming, false);
        if (selected == null) selected = privateModel(checking, false);
        if (selected == null) selected = privateModel(installed, true);
        if (selected == null) selected = legacyModel();
        if (selected == null && external != null && external.isFile() && external.canRead())
            selected = selection(external, external.length());
        return selected;
    }

    boolean needsInstall(Selection selected) { return !installed.equals(selected.file); }

    private Selection legacyModel() {
        Selection model = privateModel(legacy, true);
        return model != null && model.pin == Pin.LARGE ? model : null;
    }

    // Publish a closed adb/run-as upload by renaming it to the private .incoming path.
    // That inode is hashed in place. The external compatibility path requires a snapshot.
    File prepare(Selection selected, LocalModel.Progress progress, Runnable check) throws Exception {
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
                    verify(in, null, selected.pin, check);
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
                        verify(in, out, selected.pin, check);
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

    private static final class InvalidModel extends IOException {
        InvalidModel(String message) { super(message); }
    }

    private static void verify(InputStream in, OutputStream out, Pin pin, Runnable check) throws Exception {
        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        byte[] buffer = new byte[1024 * 1024];
        long count = 0;
        for (int n; (n = in.read(buffer)) != -1;) {
            check.run();
            count += n;
            if (count > pin.bytes) throw new InvalidModel("Model length differs from the pin.");
            digest.update(buffer, 0, n);
            if (out != null) out.write(buffer, 0, n);
        }
        byte[] expected = new byte[32];
        for (int i = 0; i < expected.length; i++)
            expected[i] = (byte) Integer.parseInt(pin.sha.substring(2 * i, 2 * i + 2), 16);
        if (count != pin.bytes || !MessageDigest.isEqual(digest.digest(), expected))
            throw new InvalidModel("The model checksum differs from the research pin.");
    }

    private void promote(File file) throws IOException, ErrnoException {
        Files.move(file.toPath(), installed.toPath(), StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING);
        FileDescriptor fd = Os.open(dir.getPath(), OsConstants.O_RDONLY | OsConstants.O_NOFOLLOW | OsConstants.O_CLOEXEC, 0);
        try { Os.fsync(fd); } finally { Os.close(fd); }
    }
}
