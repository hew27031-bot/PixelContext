"""Bounded file operations and desktop error messages."""
import os, re, tempfile, stat
from pathlib import Path
import pixel as px
import desktop314

def plain_file(st):
    return not (getattr(st,'st_file_attributes',0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)

def readb(file,n,*,vault=False):
    path=desktop314.inside(file) if vault else Path(file)
    if vault:
        st=path.lstat()
        px.check(stat.S_ISREG(st.st_mode) and plain_file(st) and st.st_nlink==1,'只允许本机普通文件，不支持链接')
    with path.open('rb') as f:
        if vault:
            opened=os.fstat(f.fileno())
            px.check(os.path.samestat(st,opened) and opened.st_nlink==1,'读取时文件已变化')
        raw=f.read(n+1)
    px.check(len(raw)<=n,'文件超出大小限制')
    return raw

def put_chunks(file,chunks):
    dest=desktop314.inside(file)
    stage=None
    try:
        with tempfile.NamedTemporaryFile(dir=dest.parent,delete=False) as tmp:
            stage=Path(tmp.name)
            for data in chunks:tmp.write(data)
            tmp.flush();os.fsync(tmp.fileno())
        desktop314.inside(stage)
        desktop314.inside(dest)
        if os.name=='nt':os.rename(stage,dest)
        else:os.link(stage,dest)
    except FileExistsError as ex:
        raise ValueError('文件已存在，请换个文件名，不会覆盖原文件') from ex
    finally:
        if stage is not None:desktop314.inside(stage).unlink(missing_ok=True)

def put(file,data):
    put_chunks(file,(data,))

def sub(root,group):
    px.check(group in ('incoming','archives','history','restored','colors','auto','chat','bridge','hybrid'),'未知目录')
    return desktop314.directory(desktop314.inside(root)/group)

def filename(d,s):
    px.check(isinstance(s,str) and re.fullmatch(r'[\w-][\w .-]{0,130}',s) and not s.endswith((' ','.')) and
             not re.match(r'(?i)^(aux|con|prn|nul|com[0-9¹²³]|lpt[0-9¹²³]) *(?:\.|$)',s),'不允许的文件名')
    return desktop314.inside(d/s)

def safe_error(ex):
    if isinstance(ex,UnicodeError):return '需要有效的 UTF-8 文本'
    if isinstance(ex,FileNotFoundError):return '找不到指定文件'
    if isinstance(ex,OSError):return '本地文件读写失败，请检查路径、权限和可用空间'
    if isinstance(ex,ValueError):return str(ex)[:180]
    return '无法处理请求，请检查文件完整性及参数'
