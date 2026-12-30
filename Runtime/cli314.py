"""Offline desktop entry points for the fixed native pixel format."""
import argparse,json,sys,uuid
from pathlib import Path
import desktop314 as desk, native314 as native, library314 as lib, capture314 as cap, lingua314 as px

def run(argv):
    cli=argparse.ArgumentParser(prog='PixelContext '+argv[0])
    cli.add_argument('--project',type=Path,default=Path.cwd())
    if argv[0]=='studio':
        import studio314
        cli.add_argument('--smoke',action='store_true')
        a=cli.parse_args(argv[1:])
        return studio314.gui(a.project.absolute(),smoke=a.smoke)
    sub=cli.add_subparsers(dest='op',required=True)
    t=sub.add_parser('settings')
    for key in ('level','search'):t.add_argument('--'+key,choices=range(1,6),type=int)
    for key in ('images','videos'):t.add_argument('--'+key,choices=['on','off'])
    t=sub.add_parser('color');t.add_argument('term');t.add_argument('--lang',default='zh')
    for cmd in ('languages','tags','stats','list','shelved','migrate314','migrate315','migrate317','migrate318'):sub.add_parser(cmd)
    t=sub.add_parser('auto');t.add_argument('state',choices=['on','off'])
    t=sub.add_parser('search');t.add_argument('query');t.add_argument('--level',type=int,choices=range(1,6))
    for cmd in ('save','encode'):
        t=sub.add_parser(cmd)
        t.add_argument('--text',help='Omit to read UTF-8 stdin.')
        t.add_argument('--tag',action='append',default=[])
        t.add_argument('--lang',default='auto')
        if cmd=='save':t.add_argument('--media',type=Path,action='append',default=[])
    for cmd in ('inspect','decode'):
        t=sub.add_parser(cmd);t.add_argument('png',type=Path)
    for cmd in ('open','export','shelve','restore','delete'):
        t=sub.add_parser(cmd);t.add_argument('id')
    a=cli.parse_args(argv[1:])
    project=a.project.absolute()
    root=desk.home()
    op=a.op
    def exported(png):
        import vault
        name=desk.directory(root/'exports')/(uuid.uuid4().hex+'.png')
        vault.put(name,png)
        return dict(path=str(name),**px.inspect(png))
    if op=='color':res=px.codebook(a.term,a.lang)
    elif op=='languages':res=px.languages()
    elif op=='migrate318':res=dict(copied=lib.migrate318(root,project),format='PXB1')
    elif op=='migrate317':res=dict(copied=lib.migrate317(root,project),format='PXB1')
    elif op=='migrate315':res=dict(copied=lib.migrate315(root,project),format='PXB1')
    elif op=='migrate314':res=dict(copied=lib.migrate314(root,project),format='PXB1')
    elif op=='tags':res=px.tag_list()
    elif op=='auto':
        import automemory
        res=dict(enabled=automemory.toggle(root,project,a.state=='on'))
    elif op=='settings':
        flags={k:getattr(a,k)=='on' for k in ('images','videos') if getattr(a,k) is not None}
        res=cap.configure(root,project,level=a.level,search=a.search,**flags)
    elif op in ('save','encode'):
        text=a.text if a.text is not None else sys.stdin.buffer.read(8_000_001).decode('utf8')
        if len(text.encode())>8_000_000:raise ValueError('输入过长')
        if op=='encode':res=exported(px.encode(text,lang=a.lang,tags=a.tag))
        else:res=native.remember(root,project,text,tags=a.tag,lang=a.lang,paths=a.media)
    elif op in ('decode','inspect'):
        import vault
        data=vault.readb(a.png,32<<20)
        res=px.inspect(data) if op=='inspect' else dict(text=px.decode(data))
    elif op=='search':res=native.recall(root,project,a.query,level=a.level)
    elif op=='open':
        res=lib.read(root,project,a.id)
        res['media']=cap.list_media(root,project,a.id)
    elif op=='export':res=exported(lib.export_png(root,project,a.id))
    elif op=='stats':res=dict(root=str(root),library=lib.stats(root,project),media=cap.media_stats(root,project))
    elif op in ('list','shelved'):res=lib.listing(root,project,state='active' if op=='list' else 'shelved')
    else:res=native.change(root,project,a.id,op)
    print(json.dumps(res,ensure_ascii=False,allow_nan=False))
