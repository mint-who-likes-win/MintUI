"""仓库：一堆 .mintpkg 所在目录，按名字+版本挑最新的。"""

import json
import os

from . import archive
from .manifest import Version, parse_dep


class RepoError(RuntimeError):
    pass


class Repo:
    def __init__(self, paths, db):
        self.p = paths
        self.db = db

    def roots(self):
        found = list(self.db.repos())
        default = self.p.abs("/usr/lib/mintui/repo")
        if os.path.isdir(default) and default not in found:
            found.append(default)
        return found

    def add(self, path):
        full = os.path.abspath(path)
        if not os.path.isdir(full):
            raise RepoError(f"仓库目录不存在：{path}")
        self.db.add_repo(full)
        self.db.commit()

    def remove(self, path):
        self.db.drop_repo(path)
        self.db.commit()

    def scan(self, include_installed=True):
        """返回 {name: [ {meta, path} ... ]}，按版本从高到低排。"""
        table = {}
        for root in self.roots():
            if not os.path.isdir(root):
                continue
            for entry in sorted(os.listdir(root)):
                if not entry.endswith(".mintpkg"):
                    continue
                path = os.path.join(root, entry)
                try:
                    meta = archive.inspect(path)
                except Exception:
                    continue
                table.setdefault(meta["name"], []).append({"meta": meta, "path": path})
        for name, items in table.items():
            items.sort(key=lambda it: (Version(it["meta"]["version"]), int(it["meta"].get("release", 1))),
                       reverse=True)
        if include_installed:
            for row in self.db.packages():
                name = row["name"]
                if name not in table:
                    table[name] = [{"meta": json.loads(row["manifest"]), "path": None}]
        return table

    def best(self, name, table=None):
        table = table or self.scan()
        items = table.get(name)
        return items[0] if items else None

    def resolve(self, wanted, table=None, reinstall=False):
        """把想要的包连依赖一起展开；返回按依赖顺序排好的 [{name, meta, path}]。"""
        table = table or self.scan()
        installed = {row["name"]: json.loads(row["manifest"]) for row in self.db.packages()}
        plan, stack = [], []
        wanted_names = list(wanted)

        def visit(name, need_op=None, need_ver=None, chain=()):
            if name in [item["name"] for item in plan]:
                return
            if name in chain:
                raise RepoError(f"依赖成环：{' → '.join(list(chain) + [name])}")
            have = installed.get(name)
            if have is not None and not (need_op is None):
                from .manifest import dep_satisfied
                if not dep_satisfied(have, need_op, need_ver):
                    have = None
            if have is not None and need_op is None and not (reinstall and name in wanted_names):
                return  # 已装且满足，不动
            item = self.best(name, table)
            if item is None:
                raise RepoError(f"仓库里没有 {name}")
            meta = item["meta"]
            for dep in meta.get("depends", []) or []:
                dep_name, op, ver = parse_dep(dep)
                visit(dep_name, op, ver, chain + (name,))
            plan.append({"name": name, "meta": meta, "path": item["path"]})

        for spec in wanted:
            name, op, ver = parse_dep(spec)
            if op is not None:
                raise RepoError("install 时只写包名即可，版本约束留给 depends")
            visit(name)
        return plan
