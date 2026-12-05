"""安装引擎：内容寻址 store + 软链场 + 世代快照。"""

import json
import os
import shutil
import time

from . import layout
from .manifest import Version, full_version
from .signing import sha256_file


class EngineError(RuntimeError):
    pass


class Conflict(EngineError):
    pass


class Engine:
    def __init__(self, paths, db, pubkey, dry_run=False):
        self.p = paths
        self.db = db
        self.pubkey = pubkey
        self.dry_run = dry_run

    # ---------------------------------------------------------------- 基础
    def store_link(self, sha):
        """软链里写的逻辑路径，跟 --root 无关。"""
        return f"{layout.STORE}/{sha}"

    def store_path(self, sha):
        """宿主机上的真实路径，用于读写内容块。"""
        return self.p.abs(f"{layout.STORE}/{sha}")

    def _makedirs(self, path):
        if self.dry_run:
            return
        os.makedirs(path, exist_ok=True)

    def _put_blob(self, src, sha):
        dst = self.store_path(sha)
        if os.path.exists(dst):
            if sha256_file(dst) == sha:
                return dst
            os.unlink(dst)
        self._makedirs(os.path.dirname(dst))
        if not self.dry_run:
            tmp = dst + ".part"
            shutil.copyfile(src, tmp)
            os.chmod(tmp, 0o644)
            os.replace(tmp, dst)
        return dst

    def tree_link(self, sha):
        return f"{layout.STORE}/{sha}.tree"

    def tree_path(self, sha):
        return self.p.abs(f"{layout.STORE}/{sha}.tree")

    def _put_tree(self, src, sha):
        """整棵目录树按一个内容块存：先校验，再解到临时目录，最后原子改名。"""
        import tarfile

        dst = self.tree_path(sha)
        marker = os.path.join(dst, ".mintui-tree")
        if os.path.isdir(dst) and os.path.exists(marker):
            try:
                if open(marker, encoding="utf-8").read().strip() == sha:
                    return dst
            except OSError:
                pass
        if self.dry_run:
            return dst
        self._makedirs(os.path.dirname(dst))
        stage = dst + ".part"
        if os.path.isdir(stage):
            shutil.rmtree(stage)
        os.makedirs(stage)
        with tarfile.open(src, "r:*") as tar:
            for member in tar.getmembers():
                name = member.name
                if name.startswith("/") or ".." in name.split("/"):
                    raise EngineError(f"树内容块里有不安全的路径：{name}")
            tar.extractall(stage)
        with open(os.path.join(stage, ".mintui-tree"), "w", encoding="utf-8") as handle:
            handle.write(sha + "\n")
        if os.path.isdir(dst):
            shutil.rmtree(dst)
        os.rename(stage, dst)
        return dst

    def _link(self, entry):
        path = self.p.abs(entry["path"])
        kind = entry.get("kind", "file")
        self._makedirs(os.path.dirname(path))
        if self.dry_run:
            return
        if os.path.lexists(path):
            if os.path.islink(path):
                os.unlink(path)
            else:
                raise Conflict(f"{entry['path']} 上已经有一个真实文件，不去覆盖它")
        if kind == "symlink":
            os.symlink(entry["target"], path)
        elif kind == "tree":
            os.symlink(self.tree_link(entry["blob"]), path)
        else:
            os.symlink(self.store_link(entry["blob"]), path)
        mode = int(str(entry.get("mode", "0644")), 8)
        if kind == "file":
            os.chmod(self.store_path(entry["blob"]), mode)

    def _unlink(self, path):
        full = self.p.abs(path)
        if not os.path.lexists(full):
            return
        if os.path.islink(full):
            os.unlink(full)
        else:
            raise Conflict(f"{path} 不是由 mint 装的软链，不擅自删除")

    # ---------------------------------------------------------------- 安装
    def install(self, package, explicit=True, force=False):
        meta = package.meta
        name = meta["name"]
        current = self.db.package(name)
        if not force and current and current["version"] == str(meta["version"]) \
                and int(current["release"]) == int(meta.get("release", 1)):
            return "unchanged", current

        # 预检冲突：同一个路径被别的包占着
        for entry in meta["targets"]:
            owner = self.db.owner_of(entry["path"])
            if owner and owner != name:
                raise Conflict(f"{entry['path']} 已被 {owner} 占用")

        created = []
        try:
            trees = {e["blob"] for e in meta["targets"] if e.get("kind") == "tree"}
            for sha in meta["files"]:
                if sha in trees:
                    self._put_tree(package.blob_path(sha), sha)
                else:
                    self._put_blob(package.blob_path(sha), sha)

            if current:
                self._drop_links(current["name"])

            for entry in meta["targets"]:
                self._link(entry)
                created.append(entry["path"])

            self.db.add_package(meta, explicit=explicit)
            for entry in meta["targets"]:
                self.db.add_file(
                    entry["path"],
                    entry.get("blob"),
                    str(entry.get("mode", "0644")),
                    entry.get("kind", "file"),
                    entry.get("target"),
                    name,
                )
            gid = self.db.snapshot(
                "upgrade" if current else "install",
                f"{name} {full_version(meta)}",
            ) if not self.dry_run else None
            self.db.commit()
        except Exception:
            for path in created:
                try:
                    self._unlink(path)
                except Exception:
                    pass
            self.db.rollback_conn()
            raise
        return ("upgraded" if current else "installed"), gid

    def _drop_links(self, name):
        for row in self.db.provide_files(name):
            try:
                self._unlink(row["path"])
            except Conflict:
                pass
            self.db.drop_file(row["path"])

    # ---------------------------------------------------------------- 卸载
    def remove(self, name):
        pkg = self.db.package(name)
        if not pkg:
            raise EngineError(f"{name} 没有安装")
        blockers = [p["name"] for p in self.db.packages() if p["name"] != name
                    and self._depends_on(p, name)]
        if blockers:
            raise EngineError(f"{', '.join(blockers)} 还依赖着 {name}，先卸它们")

        removed = []
        for row in self.db.provide_files(name):
            try:
                self._unlink(row["path"])
                removed.append(row["path"])
            except Conflict as exc:
                raise Conflict(str(exc)) from exc
            self.db.drop_file(row["path"])
        self.db.drop_package(name)
        if not self.dry_run:
            self.db.snapshot("remove", name)
        self.db.commit()
        return removed

    @staticmethod
    def _depends_on(pkg_row, name):
        manifest = json.loads(pkg_row["manifest"])
        return any(str(dep).split()[0] == name for dep in manifest.get("depends", []))

    # ---------------------------------------------------------------- 回滚
    def rollback(self, gid=None):
        target = self.db.generation(gid)
        if not target:
            raise EngineError("没有可回滚的世代")
        desired = {row["path"]: row for row in target["files"]}
        current = {row["path"]: row for row in self.db.files()}

        for path in list(current):
            if path not in desired:
                self._unlink(path)
                self.db.drop_file(path)
        for path, row in desired.items():
            if path not in current or current[path]["blob"] != row["blob"]:
                self._unlink(path) if path in current else None
                self.db.add_file(path, row["blob"], row["mode"], row["kind"], row["target"], row["pkg"])
                entry = {"path": path, "blob": row["blob"], "mode": row["mode"],
                         "kind": row["kind"], "target": row["target"]}
                self._link(entry)

        for row in self.db.packages():
            if not any(p["name"] == row["name"] for p in target["packages"]):
                self.db.drop_package(row["name"])
        for p in target["packages"]:
            self.db.add_package(json.loads(p["manifest"]), explicit=bool(p["explicit"]))

        self.db.snapshot("rollback", f"回到世代 {target['id']}")
        self.db.commit()
        return target["id"]

    # ---------------------------------------------------------------- 体检
    def verify(self):
        problems = []
        for row in self.db.files():
            path = self.p.abs(row["path"])
            if not os.path.lexists(path):
                problems.append(("missing", row["path"], "目标不存在"))
                continue
            kind = row["kind"]
            if kind == "file":
                if not os.path.islink(path):
                    problems.append(("notlink", row["path"], "不是软链"))
                    continue
                want_logical = self.store_link(row["blob"])
                if os.readlink(path) != want_logical:
                    problems.append(("wronglink", row["path"], f"指向 {os.readlink(path)}"))
                want_host = self.store_path(row["blob"])
                if not os.path.exists(want_host):
                    problems.append(("noblob", row["path"], "内容块缺失"))
                elif sha256_file(want_host) != row["blob"]:
                    problems.append(("badhash", row["path"], "内容被改过"))
            elif kind == "tree":
                want = self.tree_path(row["blob"])
                if not os.path.islink(path) or os.readlink(path) != self.tree_link(row["blob"]):
                    problems.append(("wronglink", row["path"], "树软链不对"))
                elif not os.path.isdir(want):
                    problems.append(("noblob", row["path"], "树内容块缺失"))
                else:
                    marker = os.path.join(want, ".mintui-tree")
                    if not os.path.exists(marker) or open(marker, encoding="utf-8").read().strip() != row["blob"]:
                        problems.append(("badhash", row["path"], "树内容块标记不对"))
            else:
                if not os.path.islink(path) or os.readlink(path) != row["target"]:
                    problems.append(("badlink", row["path"], "软链目标不对"))
        return problems

    def doctor(self, fix=False):
        report = {"packages": len(self.db.packages()), "files": len(self.db.files())}
        problems = self.verify()
        report["problems"] = problems

        used = {row["blob"] for row in self.db.files() if row["blob"]}
        orphans = []
        store = self.p.abs(layout.STORE)
        if os.path.isdir(store):
            for entry in os.listdir(store):
                sha = entry[:-5] if entry.endswith(".tree") else entry
                if not entry.endswith(".part") and sha not in used:
                    orphans.append(entry)
        report["orphan_blobs"] = len(orphans)
        report["store_bytes"] = sum(
            os.path.getsize(os.path.join(store, f)) for f in os.listdir(store)
        ) if os.path.isdir(store) else 0

        if fix:
            removed = 0
            for sha in orphans:
                try:
                    os.unlink(os.path.join(store, sha))
                    removed += 1
                except OSError:
                    pass
            for kind, path, _ in problems:
                if kind in ("missing", "notlink", "wronglink", "badlink"):
                    try:
                        os.unlink(self.p.abs(path))
                    except OSError:
                        pass
                    self.db.drop_file(path)
            self.db.commit()
            report["fixed"] = True
            report["removed_blobs"] = removed
        return report
