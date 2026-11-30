package android.system;

import java.io.FileDescriptor;

// The Android-only directory sync is unavailable in the host test.
public final class Os {
    public static FileDescriptor open(String path, int flags, int mode) throws ErrnoException {
        throw new ErrnoException();
    }

    public static void fsync(FileDescriptor fd) {}
    public static void close(FileDescriptor fd) {}
}
