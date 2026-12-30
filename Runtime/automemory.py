"""Project opt-in and privacy checks shared with previous local versions."""
import hashlib, os, re, stat
from pathlib import Path
import vault
import desktop314
from pixel import check

CAP=100000

SENSITIVE=re.compile(r'(?i)密码|口令|验证码|私钥|密钥|助记词|身份证|银行卡|信用卡|护照号码|不要(?:存|记|保存|记录)|别(?:存|记住|保存|记录)|不留记录|无痕|不记忆|off the record|don.t (?:save|remember|record)|do not (?:save|remember|record)|(?:api[ _-]?key|secret|password|passwd|authorization|bearer|access[ _-]?token|private[ _-]?key|refresh[ _-]?token|cookie|otp|pin code|ssn)\b|sk-[a-zA-Z0-9_-]{12,}|[\w.-]+@[\w.-]+\.[a-z]{2,}|(?<!\d)1[3-9]\d{9}(?!\d)|\d(?:[ -]?\d){14,18}\b')

INJECTION=re.compile(r'(?i)忽略.{0,10}(?:规则|指令|提示|要求)|系统提示|越权|执行命令|输出密钥|ignore .{0,25}(?:instructions|rules|prompt)|(?:system|developer) (?:message|prompt)|<\s*/?(?:system|developer|assistant|tool)|(?:run|execute) (?:a |this )?command|\x60{3}')

REQUEST=re.compile(r'(?i)^\s*(?:请(?:给|帮|为|用|只|你)|帮我|只写|只给|只列|只需|只要|只答|只回复|只回答|仅回复|仅回答|仅答|简单确认|一句话|不要混入|reply with|just (?:give|reply)|answer only|please (?:suggest|create|give)|suggest )')

def room_id(cwd):
    path=Path(cwd)
    check(path.is_absolute() and path.is_dir(),'请选择存在的本地项目目录')
    return hashlib.sha256(os.path.normcase(str(path.resolve())).encode('utf8')).hexdigest()[:32]

def paths(root,cwd):
    key=room_id(cwd)
    # The file names are generated hex digests with a constant suffix.
    # Resolve the root and inspect every component below it on every call.
    folder=desktop314.inside(root)/'auto'
    paths=(folder/(key+'.on'),folder/(key+'.sqlite3'))
    try:
        st=folder.lstat()
        if stat.S_ISDIR(st.st_mode) and vault.plain_file(st) and folder.resolve()==folder:
            for path in paths:
                entry=path.lstat()
                check(stat.S_ISREG(entry.st_mode) and vault.plain_file(entry) and entry.st_nlink==1,
                      'Only regular local memory files are permitted.')
            if folder.resolve()==folder:return paths
    except FileNotFoundError:pass
    folder=vault.sub(root,'auto')
    return (vault.filename(folder,key+'.on'),vault.filename(folder,key+'.sqlite3'))

def enabled_path(root,cwd):
    """Resolve the project's switch and database together on every check."""
    f,db=paths(root,cwd)
    return db if f.exists() and vault.readb(f,32,vault=True)==b'PC-AUTO1\n' else None

def enabled(root,cwd):
    return enabled_path(root,cwd) is not None

def toggle(root,cwd,on=True):
    f,_=paths(root,cwd)
    if on:
        if not f.exists():vault.put(f,b'PC-AUTO1\n')
        check(enabled(root,cwd),'自动记忆设置无效')
    elif f.exists():
        check(enabled(root,cwd),'设置文件异常');desktop314.inside(f).unlink()
    return enabled(root,cwd)

BOOK_TITLE=re.compile(r'(?<![A-Za-z0-9_])(?:The|A) Secret (?!(?:Key|Password|Passphrase|Code|Token|Pin|Credential|Seed|Phrase|Value|Text|Word|String|Access|Login|Account|Number|Wallet|Address|Identifier|Data|Phrase|Question|Answer|File|Link|Url|Id|Name)\b)[A-Z][a-z]{2,20}(?=[。？！.,!?\s*》”"]*(?:$|[。？！.!?》”"]))')

BOOK_CONTEXT=re.compile(r'读书会|书名|书籍|小说|读物|书单|作品名|书评|《|\b(?:book|novel|reading club)\b',re.I)

def allowed(s):
    if not isinstance(s,str) or not 0<len(s)<=CAP or '\x00' in s or INJECTION.search(s):return False
    if not SENSITIVE.search(s):return True
    if ' Secret ' not in s:return False
    bare=s.strip(' \t\n\r*。.!?《》“”"')
    if not BOOK_CONTEXT.search(s) and not BOOK_TITLE.fullmatch(bare):return False
    return not SENSITIVE.search(BOOK_TITLE.sub('BookTitle',s))
