"""Shared validation primitive for local file operations."""


def check(ok,why='Invalid or damaged PixelContext file'):
    if not ok: raise ValueError(why)
