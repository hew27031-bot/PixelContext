"""Project-scoped local operations for the PixelContext 3.19 stdio adapter.

The host process chooses a single directory before serving requests. Chinese,
English and mixed text use the same native binary store. No browser transport,
media path, local directory or enable switch is exposed as a tool argument.
"""
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re

import automemory as am
import capture314
import coverage311
import desktop314
import english28
import evidence30
import intent311
import native314
import store30

VERSION = '3.19.0'
BUDGET = (0, 1700, 2700, 3900, 5500, 7900)
LEVELS = ('', '精确', '邻近', '关联', '扩展', '全库')
LIMIT = (0, 2, 5, 12, 24, 48)


class Invalid(ValueError):
    pass


def require(ok):
    if not ok:
        raise Invalid('Unavailable project or invalid request.')


def selected(n):
    require(type(n) is int and 1 <= n <= 5)
    return n


def local_project(raw):
    """Check unexpanded components before following any path."""
    require('PIXEL_CONTEXT_HOME' not in os.environ)
    if raw is None:
        raw = Path.cwd()
    require(isinstance(raw, (str, Path)) and str(raw).strip())
    path = Path(raw)
    require('..' not in path.parts)
    if not path.is_absolute():
        require(not path.anchor)
        path = Path.cwd() / path
    require(path != Path(path.anchor))
    return desktop314.local(path, directories=True)


@dataclass(frozen=True)
class Project:
    path: Path
    identity: tuple
    label: str
    writable: bool

    @classmethod
    def bind(cls, raw=None):
        path = local_project(raw)
        info = path.stat()
        return cls(path, (info.st_dev, info.st_ino), 'local-' + am.room_id(path)[:12],
                   os.environ.get('PC_ALLOW_RECORD') == '1')

    def _location(self):
        # Recheck links, directory replacement and environment overrides on
        # every operation. Never fall back to a different vault or project.
        project = local_project(self.path)
        info = project.stat()
        require((info.st_dev, info.st_ino) == self.identity)
        vault = desktop314.home()
        require(vault == desktop314.root() / 'Core')
        return vault, project

    def _allow_write(self):
        require(self.writable and os.environ.get('PC_ALLOW_RECORD') == '1')

    def enable(self):
        """CLI only. Stdio requests cannot opt a project in."""
        self._allow_write()
        vault, project = self._location()
        require(am.toggle(vault, project, on=True))

    def room(self):
        vault, project = self._location()
        # am.enabled can create its auto directory. Check existence first,
        # so a disabled project never acquires an activation file or store.
        require(desktop314.inside(vault / 'auto').is_dir())
        require(am.enabled(vault, project))
        return vault, project

    def preferences(self, *, search=None):
        if search is not None:
            self._allow_write()
            selected(search)
        vault, project = self.room()
        if search is None:
            settings = capture314.settings(vault, project)
        else:
            settings = capture314.configure(vault, project, search=search)
        level = selected(settings['search'])
        return dict(level=level, scope=LEVELS[level], recordLevel=selected(settings['level']))

    def remember(self, text):
        self._allow_write()
        original = valid(text, 4000)
        if english28.supported(original):
            require(store30.qualified(original) == original)
        else:
            require(not (native314.ASK.search(original.strip()) or am.REQUEST.match(original)
                         or re.search(r'^\s*(?:请问|请(?:查询|写|回答|查找|列出)|提问|如何|为什么|能否)|[吗么呢][。！]?\s*$', original)))
        require(not intent311.blocked(original))
        vault, project = self.room()
        result = native314.remember(vault, project, original, role='user')
        require(result.get('id'))
        return dict(saved=True, shortened=result.get('condensed', False))

    def search(self, text, level=None):
        level = selected(level) if level is not None else self.preferences()['level']
        raw = valid(text, 1200)
        require(not intent311.blocked(raw) and not evidence30.CHAT.search(raw))
        vault, project = self.room()
        result = native314.recall(vault, project, raw, level=level, limit=LIMIT[level])
        sources = []
        warning = ''
        for row in result['results']:
            if row['role'] != 'user' or native314.private(row['text']):
                continue
            source = dict(ref=row['id'], spans=[[row['start'], row['text']]], lang=row['lang'])
            if len(json.dumps(sources + [source], ensure_ascii=False,
                              separators=(',', ':')).encode('utf8')) > BUDGET[level]:
                warning = 'Some evidence exceeded the return budget.'
                break
            sources.append(source)
        if sources and english28.supported(raw):
            refs = [dict(text=body, mid=src['ref'], start=start, end=start + len(body))
                    for src in sources for start, body in src['spans']]
            state, why = coverage311.review(intent311.query(raw), refs)
            if state == 'missing':
                sources = []
            if state != 'ok':
                warning = why or 'Verify the requested field before relying on this passage.'
        require(self.room() == (vault, project))
        return dict(level=level, sources=sources, warning=warning)


def valid(raw, maximum):
    require(type(raw) is str and raw.strip() and len(raw) <= maximum)
    require(not native314.private(raw) and not re.search('[ぁ-ヿ가-힣]', raw))
    require('PixelContext evidence' not in raw and 'End PixelContext' not in raw)
    return raw
