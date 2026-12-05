"""mint 命令行：装、卸、查、验、回滚。

用法一次看全：mint help
"""

import argparse
import json
import os
import sys

from . import __version__, archive
from .db import Database
from .layout import Paths
from .manifest import Version, full_version, parse_dep
from .output import Out
from .repo import Repo, RepoError
from .store import Conflict, Engine, EngineError

MUTATING = {"install", "remove", "uninstall", "upgrade", "rollback"}


def _need_root(args, command):
    if args.root not in ("", "/"):
        return
    if command in MUTATING and os.geteuid() != 0:
        raise SystemExit("mint: 需要管理员权限（sudo mint …）")


def _pubkey(paths, override=None):
    if override:
        return override
    inside = paths.abs("/etc/mintui/keys/release.pub")
    if os.path.exists(inside):
        return inside
    for candidate in ("keys/release.pub", "../keys/release.pub"):
        if os.path.exists(candidate):
            return os.path.abspath(candidate)
    return inside


def build_parser():
    parser = argparse.ArgumentParser(
        prog="mint",
        description="MintUI 私有包管理器（mintpkg/2）",
    )
    parser.add_argument("--root", default="/", help="把系统根换到别的目录（沙箱 / 离线装系统）")
    parser.add_argument("--json", action="store_true", help="机器可读输出")
    parser.add_argument("--no-color", action="store_true")
    parser.add_argument("--pubkey", default=None, help="覆盖公钥路径")
    parser.add_argument("-q", "--quiet", action="store_true")
    parser.add_argument("--version", action="version", version=f"mint {__version__}")

    sub = parser.add_subparsers(dest="command")

    p = sub.add_parser("install", help="安装包（可给包名或本地 .mintpkg）")
    p.add_argument("targets", nargs="+")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--yes", "-y", action="store_true")
    p.add_argument("--insecure", action="store_true", help="跳过签名校验（仅排障用）")
    p.add_argument("--force", action="store_true", help="同版本也重装（修被改坏的文件）")

    p = sub.add_parser("remove", aliases=["uninstall"], help="卸载包")
    p.add_argument("names", nargs="+")
    p.add_argument("--dry-run", action="store_true")

    p = sub.add_parser("upgrade", help="升级已装的包")
    p.add_argument("names", nargs="*")
    p.add_argument("--dry-run", action="store_true")

    p = sub.add_parser("list", help="列出已装 / 可用")
    p.add_argument("--available", "-a", action="store_true")

    p = sub.add_parser("search", help="按关键词找包")
    p.add_argument("keyword")

    p = sub.add_parser("info", help="看包详情")
    p.add_argument("name")
    p.add_argument("--available", "-a", action="store_true")

    sub.add_parser("verify", help="校验已装文件与内容块")

    p = sub.add_parser("doctor", help="体检并清理孤儿内容块")
    p.add_argument("--fix", action="store_true")

    p = sub.add_parser("rollback", help="回到上一个世代")
    p.add_argument("--to", type=int, default=None, help="指定世代号")
    p.add_argument("--list", action="store_true", help="看世代列表")

    p = sub.add_parser("repo", help="管理仓库目录")
    p.add_argument("action", choices=["list", "add", "remove", "scan"])
    p.add_argument("path", nargs="?")
    return parser


class App:
    def __init__(self, args):
        self.args = args
        self.out = Out(color=not args.no_color, quiet=args.quiet)
        self.paths = Paths(args.root)
        db_path = self.paths.abs("/var/lib/mintui/db.sqlite3")
        if os.geteuid() != 0 and not os.access(os.path.dirname(db_path), os.W_OK):
            db_path = os.path.expanduser("~/.local/share/mintui/db.sqlite3")
        self.db = Database(db_path)
        self.pubkey = _pubkey(self.paths, args.pubkey)
        self.repo = Repo(self.paths, self.db)
        self.engine = Engine(self.paths, self.db, self.pubkey, dry_run=getattr(args, "dry_run", False))

    # ---------------------------------------------------------------- 输出
    def emit(self, payload):
        if self.args.json:
            print(json.dumps(payload, ensure_ascii=False, indent=2))

    # ---------------------------------------------------------------- 命令
    def cmd_install(self):
        args = self.args
        self.engine.dry_run = args.dry_run
        packages = []
        for target in args.targets:
            if target.endswith(".mintpkg") or os.path.isfile(target):
                pkg = archive.read(target, self.pubkey, require_signature=not args.insecure)
                packages.append(pkg)
            else:
                name, op, _ = parse_dep(target)
                plan = self.repo.resolve([name], reinstall=getattr(args, "force", False))
                packages.extend(
                    archive.read(item["path"], self.pubkey, require_signature=not args.insecure)
                    for item in plan
                    if item["path"]
                )
        results = []
        for pkg in packages:
            state, extra = self.engine.install(pkg, force=args.force)
            results.append({"name": pkg.name, "version": full_version(pkg.meta), "state": state})
            if not self.args.json:
                if state == "unchanged":
                    self.out.info(f"{pkg.name} {full_version(pkg.meta)} 已经是最新的")
                else:
                    verb = "升级" if state == "upgraded" else "安装"
                    self.out.ok(f"{verb} {pkg.name} {full_version(pkg.meta)}")
        self.emit({"installed": results})

    def cmd_remove(self):
        args = self.args
        self.engine.dry_run = args.dry_run
        removed = []
        for name in args.names:
            rows = self.engine.remove(name)
            removed.append({"name": name, "files": len(rows)})
            if not args.json:
                self.out.ok(f"卸载 {name}（撤掉 {len(rows)} 条软链）")
        self.emit({"removed": removed})

    def cmd_upgrade(self):
        args = self.args
        self.engine.dry_run = args.dry_run
        table = self.repo.scan()
        todo = []
        installed = {row["name"]: row for row in self.db.packages()}
        names = args.names or [r["name"] for r in self.db.packages() if r["explicit"]]
        for name in names:
            row = installed.get(name)
            best = self.repo.best(name, table)
            if not best or not best["path"]:
                continue
            if not row or Version(best["meta"]["version"]) > Version(row["version"]):
                todo.append(best)
        if not todo and not args.json:
            self.out.info("都已经是仓库里的最新版本了")
        results = []
        for item in todo:
            pkg = archive.read(item["path"], self.pubkey, require_signature=True)
            state, _ = self.engine.install(pkg)
            results.append({"name": pkg.name, "version": full_version(pkg.meta), "state": state})
            if not args.json:
                self.out.ok(f"{pkg.name} → {full_version(pkg.meta)}")
        self.emit({"upgraded": results})

    def cmd_list(self):
        rows = []
        installed = {r["name"]: r for r in self.db.packages()}
        counts = {}
        for row in self.db.files():
            counts[row["pkg"]] = counts.get(row["pkg"], 0) + 1
        if self.args.available:
            table = self.repo.scan()
            for name, items in sorted(table.items()):
                best = items[0]["meta"]
                have = installed.get(name)
                rows.append([
                    name,
                    full_version(best),
                    full_version(json.loads(have["manifest"])) if have else "—",
                    counts.get(name, 0) if have else "—",
                    best.get("summary", "")[:40],
                ])
            headers = ["包名", "仓库版本", "已装版本", "文件", "说明"]
        else:
            if not installed:
                self.out.info("还没装任何附加包。mint list -a 看看仓库里有什么。")
                self.emit({"installed": []})
                return
            for name, row in sorted(installed.items()):
                meta = json.loads(row["manifest"])
                rows.append([name, full_version(meta), counts.get(name, 0),
                             "手动" if row["explicit"] else "依赖", meta.get("summary", "")[:40]])
            headers = ["包名", "版本", "文件", "来源", "说明"]
        if not self.args.json:
            self.out.table(headers, rows)
        self.emit({"packages": rows})

    def cmd_search(self):
        table = self.repo.scan()
        keyword = self.args.keyword.lower()
        rows = []
        for name, items in sorted(table.items()):
            meta = items[0]["meta"]
            haystack = " ".join(str(meta.get(k, "")) for k in ("name", "summary", "description", "tags"))
            if keyword in haystack.lower():
                rows.append([name, full_version(meta), meta.get("summary", "")[:50]])
        if not self.args.json:
            if rows:
                self.out.table(["包名", "版本", "说明"], rows)
            else:
                self.out.info(f"没有找到和「{self.args.keyword}」相关的包")
        self.emit({"results": rows})

    def cmd_info(self):
        name = self.args.name
        row = self.db.package(name)
        meta = None
        source = ""
        if self.args.available or not row:
            best = self.repo.best(name)
            if best:
                meta, source = best["meta"], best["path"] or "本地仓库"
        if row and meta is None:
            meta, source = json.loads(row["manifest"]), "已安装"
        if not meta:
            raise RepoError(f"找不到包：{name}")

        if self.args.json:
            self.emit({"manifest": meta, "source": source})
            return
        self.out.head(f"{meta['name']} {full_version(meta)}")
        for key, label in (("summary", "说明"), ("description", "详情"), ("license", "许可"),
                           ("maintainer", "维护者"), ("architecture", "架构")):
            if meta.get(key):
                print(f"  {label}：{meta[key]}")
        if meta.get("depends"):
            print(f"  依赖：{', '.join(meta['depends'])}")
        files = self.db.provide_files(name) if row else []
        print(f"  目标文件：{len(meta['targets'])} 条" + (f"（已装 {len(files)} 条）" if row else ""))
        for entry in meta["targets"]:
            if entry["path"].startswith("/usr/lib/mintui/bin/") or entry["path"].endswith(".desktop"):
                print(f"    {entry['path']}")
        print(f"  来源：{source}")

    def cmd_verify(self):
        problems = self.engine.verify()
        if self.args.json:
            self.emit({"problems": problems})
            return
        if not problems:
            self.out.ok(f"校验通过：{len(self.db.files())} 个目标全部对得上内容块")
        else:
            self.out.table(["类型", "路径", "说明"], [[p[0], p[1], p[2]] for p in problems])
            self.out.error(f"{len(problems)} 个问题，可以 mint doctor --fix 修")

    def cmd_doctor(self):
        report = self.engine.doctor(fix=self.args.fix)
        if self.args.json:
            self.emit(report)
            return
        print(f"已装包：{report['packages']}　目标文件：{report['files']}　"
              f"store 占用：{report['store_bytes'] / 1024 / 1024:.1f} MB")
        if report["orphan_blobs"]:
            self.out.warn(f"有 {report['orphan_blobs']} 个内容块没有包引用")
        if report["problems"]:
            self.out.table(["类型", "路径", "说明"], [[p[0], p[1], p[2]] for p in report["problems"]])
        if report["problems"]:
            self.out.warn("这些文件修不了，需要从仓库重装：mint install --force <包名>")
        elif report.get("fixed"):
            self.out.ok(f"已清理 {report.get('removed_blobs', 0)} 个内容块与失效软链")
        elif not report["orphan_blobs"]:
            self.out.ok("一切正常")

    def cmd_rollback(self):
        if self.args.list:
            rows = [[g["id"], g["ts"], g["action"], g["note"]] for g in self.db.generations(limit=15)]
            if self.args.json:
                self.emit({"generations": rows})
            else:
                self.out.table(["世代", "时间", "动作", "说明"], rows)
            return
        gid = self.engine.rollback(self.args.to)
        self.emit({"rolled_back_to": gid})
        if not self.args.json:
            self.out.ok(f"已回到世代 {gid}")

    def cmd_repo(self):
        action = self.args.action
        if action == "list":
            rows = [[p, "存在" if os.path.isdir(p) else "目录不在"] for p in self.repo.roots()]
            if self.args.json:
                self.emit({"repos": rows})
            else:
                self.out.table(["仓库目录", "状态"], rows)
            return
        if action == "scan":
            table = self.repo.scan(include_installed=False)
            rows = [[n, len(v), full_version(v[0]["meta"])] for n, v in sorted(table.items())]
            if self.args.json:
                self.emit({"scan": rows})
            else:
                self.out.table(["包名", "个数", "最新"], rows)
            return
        if not self.args.path:
            raise RepoError("repo add/remove 要给目录")
        if action == "add":
            self.repo.add(self.args.path)
            self.out.ok(f"已加仓库：{self.args.path}")
        else:
            self.repo.remove(self.args.path)
            self.out.ok(f"已去掉仓库：{self.args.path}")

    # ---------------------------------------------------------------- 分发
    def run(self):
        cmd = {"uninstall": "remove"}.get(self.args.command, self.args.command)
        if not cmd:
            build_parser().print_help()
            return 0
        _need_root(self.args, cmd)
        handler = getattr(self, f"cmd_{cmd}", None)
        if handler is None:
            raise SystemExit(f"mint: 不认识这个子命令 {cmd}")
        try:
            handler()
        except (EngineError, Conflict, archive.PackageError, RepoError) as exc:
            self.out.error(str(exc))
            return 2
        finally:
            self.db.close()
        return 0


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    return App(args).run()


if __name__ == "__main__":
    sys.exit(main())
