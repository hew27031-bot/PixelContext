"""Chinese desktop front end for the project-local bilingual memory library."""
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import re
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import automemory as am
import capture314 as capture
import desktop314
import library314 as library
import lingua314 as lingua
import native314 as native
from vault import safe_error

INK, MUTED, TEAL = '#173648', '#516b7b', '#006e61'
BG, WHITE, LINE, MINT = '#edf3f5', '#ffffff', '#ccdbe0', '#d7f5ed'
FONT = 'Microsoft YaHei UI'
DETAIL = ('要点', '简短', '适中', '详细', '原文')
LANG = {'自动识别': 'auto', '中文': 'zh', 'English': 'en'}
ROLE = {'用户': 'user', '助手': 'assistant'}
PAGE = 40


def row(parent, *, side='top', gap=6, **kw):
    frame = tk.Frame(parent, bg=parent['bg'], **kw)
    frame.pack(side=side, fill='x', pady=gap)
    return frame


def label(parent, text='', *, color=INK, size=10, bold=False, **kw):
    return tk.Label(parent, text=text, font=(FONT, size, 'bold' if bold else 'normal'),
                    bg=parent['bg'], fg=color, anchor='w', justify='left', **kw)


def button(parent, text, fn, style='TButton', *, side='left'):
    obj = ttk.Button(parent, text=text, command=fn, style=style)
    obj.pack(side=side, padx=3)
    return obj


def combo(parent, choices, width):
    box = ttk.Combobox(parent, values=tuple(choices), width=width, state='readonly')
    box.current(0)
    box.pack(side='left', padx=(5, 16))
    return box


def scrolling(parent, cls, **kw):
    frame = tk.Frame(parent, bg=WHITE, highlightthickness=1, highlightbackground=LINE)
    frame.pack(fill='both', expand=True, pady=6)
    widget = cls(frame, **kw)
    scroll = ttk.Scrollbar(frame, orient='vertical', command=widget.yview)
    widget.configure(yscrollcommand=scroll.set)
    scroll.pack(side='right', fill='y')
    widget.pack(fill='both', expand=True)
    return widget


def text_area(parent, edit=False):
    return scrolling(parent, tk.Text, width=1, height=3, relief='flat', bg=WHITE,
                     fg=INK, padx=12, pady=10, spacing2=3, spacing3=4, wrap='word',
                     font=(FONT, 11), state='normal' if edit else 'disabled', undo=edit,
                     selectbackground=TEAL, selectforeground=WHITE)


def show(widget, text):
    widget.configure(state='normal')
    widget.delete('1.0', 'end')
    widget.insert('1.0', text)
    widget.configure(state='disabled')


def theme(win):
    win.title('PixelContext 3.19.0  ·  PXB1 本地记忆库')
    win.configure(bg=BG)
    scale = min(1.8, max(1, win.winfo_fpixels('1i') / 96))
    w = min(round(1100 * scale), win.winfo_screenwidth() - 32)
    h = min(round(740 * scale), win.winfo_screenheight() - 96)
    win.geometry(f'{w}x{h}')
    win.minsize(min(w, round(850 * scale)), min(h, round(565 * scale)))
    base = (FONT, 10)
    win.option_add('*Font', base)
    s = ttk.Style(win)
    s.theme_use('clam')
    s.configure('.', font=base, foreground=INK, background=WHITE, bordercolor=LINE)
    s.configure('TButton', padding=(12, 7), width=0, relief='flat')
    s.map('TButton', background=[('active', BG)], foreground=[('disabled', '#91a3af')])
    s.configure('Accent.TButton', foreground=WHITE, background=TEAL, bordercolor=TEAL)
    s.map('Accent.TButton', background=[('active', '#005348')])
    s.configure('Delete.TButton', foreground='#ac3636')
    s.configure('TEntry', padding=(8, 7), fieldbackground=WHITE)
    s.configure('TCombobox', padding=6)
    s.configure('TNotebook', background=BG, borderwidth=0)
    s.configure('TNotebook.Tab', padding=(20, 10), foreground=MUTED, background=BG)
    s.map('TNotebook.Tab', background=[('selected', WHITE)], foreground=[('selected', TEAL)])
    s.configure('Treeview', rowheight=round(35 * scale), borderwidth=0, fieldbackground=WHITE)
    s.configure('Treeview.Heading', background=BG, foreground=MUTED, padding=(4, 6))
    s.map('Treeview', background=[('selected', MINT)], foreground=[('selected', TEAL)])


class Studio:
    def __init__(self, win, project, smoke=False):
        self.win = win
        theme(win)
        self.paths = ()
        self.project = Path(project or Path.cwd()).expanduser().absolute()
        self.home = None if smoke else desktop314.home()
        self.status = tk.StringVar(value='输入关键词查找记忆，或选择「写入记忆」开始记录。')
        self.folder = tk.StringVar(value=str(self.project))
        self.summary = tk.StringVar()
        self.auto_text = tk.StringVar()
        self.capture_text = tk.StringVar()
        self.completed = tk.BooleanVar()
        self.settings = {k: cls() for k, cls in (('level', tk.IntVar), ('search', tk.IntVar),
                                                ('images', tk.BooleanVar), ('videos', tk.BooleanVar))}
        self.tags = tuple(lingua.tag_list())
        self.header('桌面 / PixelContext' if smoke else str(desktop314.root()))
        self.book = ttk.Notebook(win)
        self.book.pack(fill='both', expand=True, padx=18, pady=(3, 0))
        self.pages = []
        for name, build in [('查找记忆', self.find_page), ('写入记忆', self.write_page),
                            ('标签与色号', self.color_page), ('项目设置', self.options_page)]:
            page = tk.Frame(self.book, bg=WHITE, padx=18, pady=10)
            self.book.add(page, text=name)
            self.pages.append(page)
            build(page)
        self.clear_search()
        if smoke:
            self.sync(dict(level=5, search=3, images=False, videos=False), False)
        else:
            self.load_project(self.project)
        win.protocol('WM_DELETE_WINDOW', self.close)
        win.bind('<Control-f>', lambda _: self.focus_page(0, self.query))
        win.bind('<Control-n>', lambda _: self.focus_page(1, self.editor))
        self.query.focus_set()

    def header(self, storage):
        head = row(self.win, gap=0, padx=20, pady=12)
        head.configure(bg=INK)
        icon = tk.Canvas(head, width=31, height=31, highlightthickness=0, bg=INK)
        icon.pack(side='left', padx=(0, 10))
        for i, color in enumerate(['#61ddbe', '#90d8ef', '#ffce76', '#ecf8fb']):
            x, y = (i % 2) * 17, (i // 2) * 17
            icon.create_rectangle(x, y, x + 13, y + 13, fill=color, outline='')
        label(head, 'PixelContext', color=WHITE, size=16, bold=True).pack(side='left')
        label(head, '本地记忆库', color='#b7d6e4').pack(side='left', padx=15)
        label(head, textvariable=self.summary, color='#91f1d7').pack(side='right')
        project = row(self.win, gap=9, padx=18)
        label(project, '当前项目', bold=True).pack(side='left', padx=(0, 10))
        button(project, '切换项目…', self.choose, side='right')
        self.location = ttk.Entry(project, textvariable=self.folder, state='readonly', width=1)
        self.location.pack(fill='x', expand=True, side='left', padx=(0, 8))
        foot = row(self.win, side='bottom', gap=8, padx=18)
        label(foot, '存储位置  ' + storage, color=MUTED, size=9).pack(side='right')
        label(foot, textvariable=self.status, color=TEAL, width=1, size=9).pack(side='left', fill='x', expand=True)

    def execute(self, note, operation):
        """Keep the window repainting during large reads and media copies."""
        self.status.set(note)
        self.win.update_idletasks()
        focus = self.win.focus_get()
        self.win.attributes('-disabled', True)
        try:
            with ThreadPoolExecutor(max_workers=1) as pool:
                task = pool.submit(operation)
                self.win.after(10, self.poll, task)
                self.win.wait_variable(self.completed)
                return task.result()
        finally:
            self.win.attributes('-disabled', False)
            if focus:
                focus.focus_set()

    def poll(self, task):
        if task.done():
            self.completed.set(True)
        else:
            self.win.after(35, self.poll, task)

    def focus_page(self, idx, widget):
        self.book.select(idx)
        widget.focus_set()
        return 'break'

    def confirm_discard(self):
        return not (self.paths or self.editor.get('1.0', 'end-1c') or self.tag_input.get()
                    or self.current() != self.applied) or messagebox.askyesno(
            '放弃未保存的修改？', '未保存的草稿、附件选择与设置将丢失。仍要继续吗？',
            parent=self.win, default='no')

    def close(self):
        if self.confirm_discard():
            self.win.destroy()

    def choose(self):
        path = filedialog.askdirectory(parent=self.win, title='选择要单独管理记忆的本地项目',
                                       mustexist=True, initialdir=self.project)
        if path and Path(path) != self.project and self.confirm_discard():
            self.load_project(Path(path))
            self.status.set('已切换项目。仅查找此文件夹对应的记忆。')
            self.focus_page(0, self.query)

    def load_project(self, project):
        project = desktop314.local(project, directories=True)
        options = capture.settings(self.home, project)
        active = am.enabled(self.home, project)
        self.project = project
        self.folder.set(str(project))
        self.location.xview_moveto(1)
        self.sync(options, active)
        self.clear_search()
        self.clear_editor()
        self.term.delete(0, 'end')
        self.clear_color()
        self.tag_list.selection_clear(0, 'end')

    # Find, compare the retrieved evidence with the stored text, and manage visibility.
    def find_page(self, page):
        bar = row(page)
        label(bar, '关键词或问题', bold=True).pack(side='left')
        self.query = ttk.Entry(bar, width=1)
        self.query.pack(side='left', fill='x', expand=True, padx=10)
        self.query.bind('<Return>', lambda _: self.find())
        button(bar, '查找', self.find, 'Accent.TButton')
        button(bar, '最近记录', lambda: self.browse('active'))
        button(bar, '已搁置', lambda: self.browse('shelved'))
        split = tk.Frame(page, bg=WHITE)
        split.pack(fill='both', expand=True, pady=(6, 0))
        split.columnconfigure(0, weight=4, uniform='results')
        split.columnconfigure(1, weight=6, uniform='results')
        split.rowconfigure(0, weight=1)
        left, right = tk.Frame(split, bg=WHITE), tk.Frame(split, bg=WHITE)
        left.grid(row=0, column=0, sticky='nsew', padx=(0, 14))
        right.grid(row=0, column=1, sticky='nsew')
        self.count = label(left, bold=True)
        self.count.pack(fill='x')
        self.listing = scrolling(left, ttk.Treeview, columns=('num', 'text'), height=3,
                                 show='headings', selectmode='browse')
        self.listing.heading('num', text='序号')
        self.listing.column('num', width=58, anchor='center', stretch=False)
        self.listing.heading('text', text='记录预览', anchor='w')
        self.listing.column('text', width=120)
        self.listing.bind('<<TreeviewSelect>>', self.select)
        turn = row(left)
        self.prev = button(turn, '上一页', lambda: self.browse(self.mode, self.offset - PAGE))
        self.next = button(turn, '下一页', lambda: self.browse(self.mode, self.offset + PAGE))
        self.detail = label(right, width=1, bold=True)
        self.detail.pack(fill='x')
        self.reader = text_area(right)
        self.reader.tag_configure('evidence', background='#fff0b8', foreground=INK)
        actions = row(right)
        self.read_button = button(actions, '核对全文', self.read, 'Accent.TButton')
        self.shelf = button(actions, '搁置', lambda: self.change(self.action))
        self.remove = button(actions, '删除', lambda: self.change('delete'), 'Delete.TButton', side='right')

    def clear_search(self):
        self.query.delete(0, 'end')
        self.results([], 'empty')
        show(self.reader, '输入关键词后按 Enter 查找项目记忆。\n\n'
             '点「最近记录」浏览已保存的内容。选中记录后，点「核对全文」查看库中保存的完整文本和附件清单。')

    def results(self, rows, mode, offset=0):
        self.mode, self.offset, self.rows = mode, offset, rows[:PAGE]
        self.listing.delete(*self.listing.get_children())
        names = {'empty': '查找结果', 'search': '匹配记录', 'active': '最近记录', 'shelved': '已搁置'}
        self.count.configure(text=f'{names[mode]}   ·   {len(self.rows)} 条')
        self.prev.configure(state='normal' if offset else 'disabled')
        self.next.configure(state='normal' if len(rows) > PAGE else 'disabled')
        self.action = 'restore' if mode == 'shelved' else 'shelve'
        self.shelf.configure(text='恢复' if mode == 'shelved' else '搁置')
        for i, record in enumerate(self.rows):
            preview = ' '.join(record['text'][:160].split())
            self.listing.insert('', 'end', iid=str(i), values=(offset + i + 1, preview))
        self.select()
        if self.rows:
            self.listing.selection_set('0')
            self.listing.focus('0')
            self.select()

    def selected(self):
        sel = self.listing.selection()
        return self.rows[int(sel[0])] if sel else None

    def select(self, event=None):
        record = self.selected()
        # Selection notifications are queued. A late duplicate must not replace
        # the full text just loaded for this row with its short preview.
        if event is not None and self.shown is record:
            return
        self.shown = record
        for b in (self.remove, self.read_button, self.shelf):
            b.configure(state='normal' if record else 'disabled')
        if not record:
            self.detail.configure(text='记录内容')
            show(self.reader, '这里暂无记录。')
            return
        title = '检索证据' if self.mode == 'search' else '记录预览'
        if 'score' in record:
            title += f"    ·    匹配分 {record['score']:.2f}"
        self.detail.configure(text=title)
        show(self.reader, self.metadata(record) + record['text'])

    @staticmethod
    def metadata(record):
        tags = '、'.join(record.get('tags', [])) or '无'
        role = '助手' if record.get('role') == 'assistant' else '用户'
        span = f"   ·   字符范围 [{record['start']}, {record['end']})" if 'start' in record else ''
        return f"编号  {record['id']}\n来源  {role}{span}\n标签  {tags}\n\n"

    def find(self):
        q = self.query.get().strip()
        if not q:
            self.status.set('请输入关键词或问题，也可以直接浏览「最近记录」。')
            self.query.focus_set()
            return
        self.results([], 'search')
        answer = self.execute('正在核对本地证据…', lambda: native.recall(self.home, self.project, q))
        self.results(answer['results'], 'search')
        if answer.get('skipped'):
            show(self.reader, '检索内容超长或触发隐私规则，请修改后再试。')
            self.status.set('本次检索已跳过。')
            return
        if not self.rows:
            show(self.reader, answer.get('text') or '没有找到匹配记录。试试其他关键词或调高检索档位。')
        self.status.set(f'找到 {len(self.rows)} 条匹配记录。')

    def browse(self, state, offset=0):
        self.clear_search()
        records = self.execute('正在加载记录…', lambda: library.listing(
            self.home, self.project, state=state, limit=PAGE + 1, offset=offset))
        self.results(records, state, offset)
        self.status.set('已搁置的记录不会参与检索。' if state == 'shelved' else '按保存时间从新到旧排列。')

    def read(self):
        evidence = self.selected()
        ident = evidence['id']
        record, files = self.execute('正在校验已存文本…', lambda: (
            library.read(self.home, self.project, ident), capture.list_media(self.home, self.project, ident)))
        self.full_text(record, files, evidence)

    def full_text(self, record, files, evidence=None):
        body = record['text']
        header = self.metadata(record)
        extra = ''.join(f"\n\n附件  {m['name']}  ·  {m['bytes']:,} 字节\n{m['path']}" for m in files)
        if evidence and 'start' in evidence and 'end' in evidence:
            start, end = evidence['start'], evidence['end']
            if not (0 <= start < end <= len(body) and body[start:end] == evidence['text']):
                raise ValueError('检索片段与记录不符，请重新查找。')
            # Mark by insertion because Windows Tk and Python count non-BMP
            # characters differently.
            show(self.reader, header + body[:start])
            self.reader.configure(state='normal')
            self.reader.insert('end', body[start:end], 'evidence')
            self.reader.insert('end', body[end:] + extra, ())
            self.reader.see('evidence.first')
            self.reader.configure(state='disabled')
            self.status.set('已逐字核对检索片段，黄色底纹标出了片段在全文中的位置。')
        else:
            show(self.reader, header + body + extra)
            self.status.set('已读取库中保存的完整文本。')
        self.detail.configure(text=f"已存全文   ·   记录 {record['level']} 档   ·   {len(files)} 个附件")

    def change(self, action):
        ident = self.selected()['id']
        verb = {'shelve': '搁置', 'restore': '恢复', 'delete': '删除'}[action]
        if action == 'delete' and not messagebox.askyesno(
            '永久删除记录？', f'当前项目中的记录 {ident} 将被删除，无法撤销。', parent=self.win, default='no'):
            return
        self.execute(f'正在{verb}…', lambda: native.change(self.home, self.project, ident, action))
        if self.mode in ('active', 'shelved'):
            offset = self.offset - PAGE if self.offset and len(self.rows) == 1 else self.offset
            self.browse(self.mode, offset)
        else:
            self.results([r for r in self.rows if r['id'] != ident], self.mode)
        self.status.set(f'记录已{verb}。')

    # Manual entry. Neither opening this page nor saving a record enables the hook.
    def write_page(self, page):
        bar = row(page)
        label(bar, '来源', bold=True).pack(side='left')
        self.role = combo(bar, ROLE, 7)
        label(bar, '语言', bold=True).pack(side='left')
        self.lang = combo(bar, LANG, 11)
        button(bar, '保存记忆   Ctrl+Enter', self.save, 'Accent.TButton', side='right')
        label(page, textvariable=self.capture_text, color=TEAL).pack(fill='x', pady=(6, 0))
        self.editor = text_area(page, edit=True)
        self.editor.bind('<Control-Return>', self.save)
        tag = row(page)
        label(tag, '标签', bold=True).pack(side='left')
        self.tag_input = ttk.Entry(tag, width=10)
        self.tag_input.pack(side='left', fill='x', expand=True, padx=8)
        label(tag, '可留空，多个标签用逗号隔开').pack(side='left')
        self.tag_picker = combo(tag, self.tags, 12)
        button(tag, '添加标签', lambda: self.add_tag(self.tag_picker.get()))
        attach = row(page)
        button(attach, '选择附件…', self.choose_files)
        button(attach, '清空附件', lambda: self.set_files(()))
        self.file_note = label(attach, color=MUTED, width=1)
        self.file_note.pack(side='left', fill='x', expand=True, padx=9)

    def clear_editor(self):
        self.editor.delete('1.0', 'end')
        self.editor.edit_reset()
        self.tag_input.delete(0, 'end')
        self.tag_picker.current(0)
        self.role.current(0)
        self.lang.current(0)
        self.set_files(())

    def add_tag(self, tag):
        if tag:
            self.tag_input.insert('end', ('，' if self.tag_input.get() else '') + tag)
            self.focus_page(1, self.editor)

    def set_files(self, paths):
        self.paths = paths
        note = f'{len(paths)} 个附件    ' + '、'.join(Path(p).name for p in paths) if paths else '尚未选择附件'
        self.file_note.configure(text=note)

    def choose_files(self):
        types = []
        for key, name, ext in [('images', '图片', capture.IMAGES), ('videos', '视频', capture.VIDEOS)]:
            if self.applied[key]:
                types.append((name, tuple('*' + e for e in sorted(ext))))
        if not types:
            self.book.select(3)
            self.status.set('请先勾选要保存的附件类型并应用设置。')
            return
        files = filedialog.askopenfilenames(parent=self.win, title='选择本地图片或视频', filetypes=types)
        if files:
            paths = tuple(dict.fromkeys((*self.paths, *files)))
            if len(paths) > capture.RECORD_LIMIT:
                raise ValueError(f'每条记忆最多添加 {capture.RECORD_LIMIT} 个附件。')
            self.set_files(paths)

    def save(self, event=None):
        text = self.editor.get('1.0', 'end-1c')
        if not text.strip():
            self.editor.focus_set()
            self.status.set('请输入或粘贴要保存的文字。')
            return 'break'
        if self.current() != self.applied:
            self.book.select(3)
            self.status.set('有尚未应用的设置。请先应用或撤回修改。')
            return 'break'
        actual = capture.settings(self.home, self.project)
        if actual != self.applied:
            self.sync(actual, am.enabled(self.home, self.project))
            self.status.set('项目设置已在其他窗口修改。请核对最新档位后重新保存。')
            return 'break'
        tags = [t for t in re.split(r'[\s,，、]+', self.tag_input.get()) if t]
        role, lang = ROLE[self.role.get()], LANG[self.lang.get()]
        paths = self.paths
        for path in paths:
            ext = Path(path).suffix.lower()
            if not ((ext in capture.IMAGES and self.applied['images']) or
                    (ext in capture.VIDEOS and self.applied['videos'])):
                raise ValueError('含未启用或不支持的附件类型。请调整设置或重新选择文件。')
        saved = self.execute('正在保存文字和附件…', lambda: native.remember(
            self.home, self.project, text, role=role, tags=tags, lang=lang, paths=paths))
        if saved.get('skipped') or not saved.get('id'):
            self.status.set('未保存。' + saved.get('reason', '请检查记录内容。'))
            self.editor.focus_set()
            return 'break'
        self.clear_editor()
        self.clear_search()
        self.book.select(0)
        self.status.set(f"已保存 {saved['bytes']:,} 字节。可在「最近记录」查看。")
        record = library.read(self.home, self.project, saved['id'])
        self.results([record], 'active')
        self.full_text(record, saved['media'])
        count = len(saved['media'])
        what = '选段' if saved.get('condensed') else '全文'
        media_info = f"，已存附件 {count}/{len(paths)} 个" if paths else ''
        self.status.set(f"已保存{what}，像素档案 {saved['bytes']:,} 字节{media_info}。")
        if count < len(paths):
            messagebox.showwarning('部分附件未单独保存',
                                   '文字已保存。重复、超限或格式不符的附件可能被跳过，请核对附件清单。', parent=self.win)
        return 'break'

    def color_page(self, page):
        left = tk.Frame(page, bg=WHITE)
        left.pack(side='left', fill='y', padx=(0, 26))
        label(left, '固定标签', bold=True).pack(fill='x', pady=8)
        self.tag_list = scrolling(left, tk.Listbox, exportselection=False, relief='flat',
                                  width=24, height=3, activestyle='none', fg=INK,
                                  selectbackground=MINT, selectforeground=TEAL)
        self.tag_list.insert('end', *self.tags)
        self.tag_list.bind('<<ListboxSelect>>', self.pick_tag)
        button(row(left), '添加到写入页', self.use_tag)
        right = tk.Frame(page, bg=WHITE)
        right.pack(side='left', fill='both', expand=True)
        label(right, '查找词语、字符或标签的色号', bold=True).pack(fill='x', pady=(8, 0))
        bar = row(right)
        self.color_lang = combo(bar, ('中文', 'English'), 9)
        self.term = ttk.Entry(bar, width=1)
        self.term.pack(side='left', fill='x', expand=True, padx=(0, 6))
        self.term.bind('<Return>', lambda _: self.lookup())
        button(bar, '查色号', self.lookup, 'Accent.TButton')
        self.swatch = tk.Frame(right, height=75, bg=BG, highlightbackground=LINE, highlightthickness=1)
        self.swatch.pack(fill='x', pady=(14, 4))
        self.color_info = text_area(right)
        self.clear_color()

    def pick_tag(self, event=None):
        selected = self.tag_list.curselection()
        if selected:
            self.term.delete(0, 'end')
            self.term.insert(0, self.tags[selected[0]])
            self.lookup()

    def use_tag(self):
        selected = self.tag_list.curselection()
        if selected:
            self.add_tag(self.tags[selected[0]])
        else:
            self.status.set('请先选中一个固定标签。')

    def clear_color(self):
        self.swatch.configure(bg=BG)
        show(self.color_info, '在左侧选择标签，或输入一个词语、字符或完整句子。\n\n固定标签后可加数字，例如「项目1」。')

    def lookup(self):
        self.clear_color()
        term = self.term.get()
        if not term:
            return
        result = lingua.codebook(term, LANG[self.color_lang.get()])
        if not result['found']:
            show(self.color_info, '未找到独立色号。可以尝试单个词或字，或切换语言。')
            return
        kinds = {'tag': '标签', 'digit': '数字', 'letter': '字母', 'scalar': '字符',
                 'sentence': '句子', 'word': '词语', 'universal': '通用'}
        rgb = result['rgb']
        self.swatch.configure(bg=rgb)
        triplet = ', '.join(map(str, bytes.fromhex(rgb[1:])))
        content = [f"{term}    ·    {kinds[result['kind']]}", f"色号  {rgb}    RGB ({triplet})"]
        if result.get('tag_rgb'):
            content.append('标签色号  ' + result['tag_rgb'])
        if result.get('pixels'):
            content.append('像素序列  ' + '  '.join(result['pixels']))
        content.append(f"语言切换色  {result['switch']}    {result['lang']}")
        show(self.color_info, '\n\n'.join(content))

    def options_page(self, page):
        for key, title, items, hint in [
            ('level', '记录详略', DETAIL, '仅影响新记录。1–4 档可能只保留选段，5 档保存原文。'),
            ('search', '检索档位', ('1', '2', '3', '4', '5'), '档位越高，检索范围越大，可能需要更多时间。')
        ]:
            group = row(page, gap=8)
            label(group, title, bold=True, width=10).pack(side='left')
            for i, item in enumerate(items, 1):
                name = f'{i}  {item}' if key == 'level' else item
                ttk.Radiobutton(group, text=name, variable=self.settings[key],
                                value=i, width=10).pack(side='left', padx=4)
            label(page, hint, color=MUTED, size=9).pack(fill='x', padx=(85, 0))
        files = row(page, gap=12)
        label(files, '保存附件', bold=True, width=10).pack(side='left')
        for key, name in [('images', '图片  ·  每张最多 32 MiB'), ('videos', '视频  ·  每个最多 512 MiB')]:
            ttk.Checkbutton(files, text=name, variable=self.settings[key]).pack(side='left', padx=(4, 24))
        label(page, '仅接收明确提供的文件。每条最多 16 个附件，每个项目最多 2 GiB。', size=9,
              color=MUTED).pack(fill='x', padx=(85, 0))
        actions = row(page, gap=12)
        button(actions, '应用到当前项目', self.apply, 'Accent.TButton')
        button(actions, '撤回修改', lambda: self.sync(self.applied, self.active))
        ttk.Separator(page).pack(fill='x', pady=6)
        auto = row(page)
        label(auto, textvariable=self.auto_text, bold=True).pack(side='left', padx=(0, 18))
        self.toggle = button(auto, '开启自动记忆', self.toggle_auto)
        label(page, '仅在已接入 PixelContext 的宿主中生效。关闭后保留已有记录。', color=MUTED, size=9).pack(fill='x')

    def current(self):
        return {key: var.get() for key, var in self.settings.items()}

    def sync(self, prefs, active):
        self.applied = prefs
        for key, var in self.settings.items():
            var.set(prefs[key])
        level = prefs['level']
        hint = '保存完整原文' if level == 5 else '仅保留选段，需要保存原文请改为 5 档'
        self.capture_text.set(f'记录 {level} 档  ·  {DETAIL[level-1]}    {hint}')
        self.show_auto(active)

    def show_auto(self, active):
        self.active = active
        self.auto_text.set('自动记忆已开启' if active else '自动记忆已关闭')
        self.toggle.configure(text='关闭自动记忆' if active else '开启自动记忆')
        self.summary.set(f"记录 {self.applied['level']} 档    /    检索 {self.applied['search']} 档    /    {self.auto_text.get()}")

    def apply(self):
        prefs = capture.configure(self.home, self.project, **self.current())
        self.sync(prefs, am.enabled(self.home, self.project))
        self.status.set('设置已应用。自动记忆开关单独生效。')

    def toggle_auto(self):
        on = not self.active
        if on and not messagebox.askyesno('为此项目开启自动记忆？',
            f'{self.project}\n\n接入的宿主可自动保存对话并在检索时读取相关记忆。'
            '请确认项目与已应用的记录档位。', parent=self.win, default='no'):
            return
        self.show_auto(am.toggle(self.home, self.project, on))
        self.status.set(self.auto_text.get())


def gui(project=None, smoke=False):
    if os.name == 'nt':
        import ctypes
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except (AttributeError, OSError):
            pass
    win = tk.Tk()
    win.withdraw()
    try:
        app = Studio(win, project, smoke)
        if smoke:
            for page in app.pages:
                app.book.select(page)
                win.update_idletasks()
            return
        def error(kind, exc, trace):
            app.status.set('操作未完成，请检查输入与本地文件。')
            messagebox.showerror('操作未完成', safe_error(exc), parent=win)
        win.report_callback_exception = error
        win.deiconify()
        win.mainloop()
    finally:
        try:
            win.destroy()
        except tk.TclError:
            pass
