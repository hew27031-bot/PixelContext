"""Read SQLite's header generation through a nonlocking shared handle.
The owner holds the snapshot lock while sampling; neither user deletions nor
SQLite's own rollback journal transactions are blocked by this handle.
"""
import sys,os
import delta318

if os.name=='nt':
    from ctypes import WinDLL,c_void_p,c_wchar_p,c_uint32
    from msvcrt import open_osfhandle
    _api=WinDLL('kernel32',use_last_error=True)
    _open=_api.CreateFileW
    _open.restype=c_void_p
    _open.argtypes=(c_wchar_p,c_uint32,c_uint32,c_void_p,c_uint32,c_uint32,c_void_p)
    _close=_api.CloseHandle
    _close.argtypes=[c_void_p]
    _close.restype=c_uint32

class Watch:
    def __init__(self,path):
        self.path=path
        self.stream=None
        if os.name=='nt':
            # OPEN_EXISTING, share read/write/delete, OPEN_REPARSE_POINT.
            handle=_open(path,0x80000000,7,None,3,0x00200000,None)
            if handle and handle!=c_void_p(-1).value:
                try:fd=open_osfhandle(handle,os.O_RDONLY|os.O_BINARY)
                except OSError:_close(handle)
                else:
                    try:self.stream=os.fdopen(fd,'rb',buffering=0)
                    except Exception:
                        os.close(fd)
                        raise
    def version(self):
        if self.stream is None:return delta318.generation(self.path)
        self.stream.seek(24)
        b=self.stream.read(4)
        if len(b)!=4:raise ValueError('Invalid SQLite change counter')
        return int.from_bytes(b,'big')
    def close(self):
        if self.stream is not None:self.stream.close()
    def __del__(self):
        self.close()

