"""Verified, atomic HTML updates with an optional APFS copy-on-write fast path."""
def publish(mvp,prefix,packed_bytes,suffix):
    # On APFS keep the immutable embedded Rust snapshot in shared extents.
    # Never edit the live file. Refuse to consume the reserve on other filesystems.
    import sys,shutil,os
    new=mvp.with_suffix(".html.part")
    spare=shutil.disk_usage(mvp.parent).free-105*1024**2-len(prefix)-len(suffix)
    copied=False
    if spare<len(packed_bytes) and spare>=0 and sys.platform=='darwin' and mvp.is_file():
        import ctypes
        with mvp.open('rb') as current:
            current.seek(len(prefix))
            if current.read(len(packed_bytes))==packed_bytes:
                copied=ctypes.CDLL(None).clonefile(os.fsencode(mvp),os.fsencode(new),0)==0
    if spare<len(packed_bytes) and not copied:
        raise RuntimeError('Low disk space for atomic offline rebuild')
    try:
        with new.open('r+b' if copied else 'wb') as f:
            if copied:
                if f.read(len(prefix))!=prefix:
                    f.seek(0)
                    f.write(prefix)
                f.seek(len(prefix)+len(packed_bytes))
            else:
                f.write(prefix)
                f.write(packed_bytes)
            f.write(suffix)
            f.truncate()
        with new.open('rb') as f:
            if f.read(len(prefix))!=prefix or f.read(len(packed_bytes))!=packed_bytes or f.read()!=suffix:
                raise ValueError('Snapshot verification failed')
        new.replace(mvp)
    finally:
        if new.is_file():new.unlink()
