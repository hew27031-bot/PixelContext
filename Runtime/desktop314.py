"""Windows storage boundary for PixelContext. Never fall back to another folder."""
import ctypes
import os
from pathlib import Path
import re
import stat
import uuid

_BLOCKED = 'PixelContext memory requires an ordinary local path under the Windows Desktop/PixelContext folder.'
_DEVICE = re.compile(r'(?i)^(?:aux|con|prn|nul|com[0-9¹²³]|lpt[0-9¹²³]|conin\$|conout\$) *(?:\.|$)')


def _require(ok):
    if not ok:
        raise ValueError(_BLOCKED)


def _desktop():
    """Read the current user's actual DesktopDirectory, including redirection."""
    _require(os.name == 'nt')
    folder = ctypes.c_buffer(uuid.UUID('B4BFCC3A-DB2C-424C-B029-7FE99A87C641').bytes_le, 16)
    out = ctypes.c_void_p()
    locate = ctypes.windll.shell32.SHGetKnownFolderPath
    locate.argtypes = (ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p))
    locate.restype = ctypes.c_long
    try:
        _require(locate(folder, 0, None, ctypes.byref(out)) == 0 and out.value)
        return Path(ctypes.wstring_at(out.value))
    finally:
        if out.value:
            ctypes.windll.ole32.CoTaskMemFree(out)


def _parts(path):
    _require(path.is_absolute() and re.fullmatch('[A-Za-z]:', path.drive))
    for part in path.parts[1:]:
        _require(not part.endswith((' ', '.')) and not _DEVICE.match(part)
                 and not re.search(r'[<>:"|?*\x00-\x1f]', part))


def _walk(base, parts, *, create=False, directories=False):
    """Check the raw path one component at a time, before any resolution or mkdir."""
    current = base
    for index, part in enumerate(parts):
        current = current / part
        try:
            info = current.lstat()
        except FileNotFoundError:
            if not create:
                if directories:
                    raise
                return current.joinpath(*parts[index + 1:])
            try:
                current.mkdir()
            except FileExistsError:
                pass
            info = current.lstat()
        _require(not stat.S_ISLNK(info.st_mode)
                 and not getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)
        if not stat.S_ISDIR(info.st_mode):
            _require(not directories and index == len(parts) - 1
                     and stat.S_ISREG(info.st_mode) and info.st_nlink == 1)
    _require(current.resolve(strict=True) == current)
    return current


def local(path, *, directories=False):
    """Validate an existing local import source without authorizing writes to it."""
    target = Path(path)
    _parts(target)
    _require(ctypes.windll.kernel32.GetDriveTypeW(target.anchor) in (2, 3, 6))
    result = _walk(Path(target.anchor), target.parts[1:], directories=directories)
    if not directories:
        _require(result.is_file())
    return result


def root():
    desktop = local(_desktop(), directories=True)
    return _walk(desktop, ('PixelContext',), create=True, directories=True)


def _checked(path, create):
    target = Path(path)
    _parts(target)
    base = root()
    _require(target != base and target.is_relative_to(base))
    # Rebuild from the trusted base, even on a case-sensitive Windows directory.
    return _walk(base, target.relative_to(base).parts, create=create, directories=create)


def inside(path):
    """Return a validated descendant. The leaf or some parent folders may be new."""
    if str(path).endswith(('-journal','-wal','-shm')):
        # SQLite may have just removed a sidecar in another process. Re-run
        # the full validation, including the link checks, on every attempt.
        import time
        for delay in (.002,.005,.01):
            try:return _checked(path,False)
            except (ValueError,FileNotFoundError,PermissionError):time.sleep(delay)
    return _checked(path, False)


def directory(path):
    """Make only plain directories below the trusted root."""
    return _checked(path, True)


def home():
    override = os.environ.get('PIXEL_CONTEXT_HOME')
    folder = inside(override if override is not None else root() / 'Core')
    _require(not folder.exists() or folder.is_dir())
    return folder


def memory_temp():
    return directory(home() / 'tmp')


def sql_memory(con):
    """Avoid SQLite spilling sorts, temporary tables and VACUUM copies to %TEMP%."""
    try:
        con.execute('PRAGMA temp_store=MEMORY')
        _require(con.execute('PRAGMA temp_store').fetchone()[0] == 2)
    except Exception:
        con.close()
        raise
    return con
