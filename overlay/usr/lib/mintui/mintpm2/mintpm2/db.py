"""状态库：SQLite，单一文件，事务保证「装上 / 卸掉 / 回滚」不半途而废。"""

import json
import os
import sqlite3
import time

SCHEMA = """
CREATE TABLE IF NOT EXISTS pkg(
    name        TEXT PRIMARY KEY,
    version     TEXT NOT NULL,
    release     INTEGER NOT NULL DEFAULT 1,
    arch        TEXT NOT NULL DEFAULT 'any',
    manifest    TEXT NOT NULL,
    explicit    INTEGER NOT NULL DEFAULT 1,
    installed_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS files(
    path   TEXT PRIMARY KEY,
    blob   TEXT,
    mode   TEXT NOT NULL DEFAULT '0644',
    kind   TEXT NOT NULL DEFAULT 'file',
    target TEXT,
    pkg    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS generations(
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    ts      TEXT NOT NULL,
    action  TEXT NOT NULL,
    note    TEXT NOT NULL DEFAULT '',
    snapshot TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS repo(
    path     TEXT PRIMARY KEY,
    added_at TEXT NOT NULL
);
"""


class Database:
    def __init__(self, path):
        self.path = path
        os.makedirs(os.path.dirname(path), exist_ok=True)
        self.conn = sqlite3.connect(path)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)
        self.conn.commit()

    # ---------------------------------------------------------------- 包
    def packages(self):
        return [dict(r) for r in self.conn.execute("SELECT * FROM pkg ORDER BY name")]

    def package(self, name):
        row = self.conn.execute("SELECT * FROM pkg WHERE name = ?", (name,)).fetchone()
        return dict(row) if row else None

    def provide_files(self, name):
        return [dict(r) for r in self.conn.execute("SELECT * FROM files WHERE pkg = ?", (name,))]

    def owner_of(self, path):
        row = self.conn.execute("SELECT pkg FROM files WHERE path = ?", (path,)).fetchone()
        return row["pkg"] if row else None

    def add_package(self, manifest, explicit=True):
        name = manifest["name"]
        self.conn.execute(
            "INSERT OR REPLACE INTO pkg(name, version, release, arch, manifest, explicit, installed_at)"
            " VALUES (?,?,?,?,?,?,?)",
            (
                name,
                str(manifest["version"]),
                int(manifest.get("release", 1)),
                manifest.get("architecture", manifest.get("arch", "any")),
                json.dumps(manifest, ensure_ascii=False, sort_keys=True),
                int(bool(explicit)),
                time.strftime("%Y-%m-%dT%H:%M:%S"),
            ),
        )

    def drop_package(self, name):
        self.conn.execute("DELETE FROM pkg WHERE name = ?", (name,))
        self.conn.execute("DELETE FROM files WHERE pkg = ?", (name,))

    def add_file(self, path, blob, mode, kind, target, pkg):
        self.conn.execute(
            "INSERT OR REPLACE INTO files(path, blob, mode, kind, target, pkg) VALUES (?,?,?,?,?,?)",
            (path, blob, str(mode), kind, target, pkg),
        )

    def drop_file(self, path):
        self.conn.execute("DELETE FROM files WHERE path = ?", (path,))

    def files(self):
        return [dict(r) for r in self.conn.execute("SELECT * FROM files ORDER BY path")]

    # ---------------------------------------------------------------- 仓库
    def repos(self):
        return [r["path"] for r in self.conn.execute("SELECT path FROM repo ORDER BY path")]

    def add_repo(self, path):
        self.conn.execute(
            "INSERT OR IGNORE INTO repo(path, added_at) VALUES (?,?)",
            (path, time.strftime("%Y-%m-%dT%H:%M:%S")),
        )

    def drop_repo(self, path):
        self.conn.execute("DELETE FROM repo WHERE path = ?", (path,))

    # ---------------------------------------------------------------- 世代
    def snapshot(self, action, note=""):
        """当前状态拍成一份快照，写进 generations，返回世代号。"""
        payload = {
            "packages": self.packages(),
            "files": self.files(),
        }
        cur = self.conn.execute(
            "INSERT INTO generations(ts, action, note, snapshot) VALUES (?,?,?,?)",
            (
                time.strftime("%Y-%m-%dT%H:%M:%S"),
                action,
                note,
                json.dumps(payload, ensure_ascii=False),
            ),
        )
        return cur.lastrowid

    def generations(self, limit=None):
        sql = "SELECT id, ts, action, note FROM generations ORDER BY id DESC"
        if limit:
            sql += f" LIMIT {int(limit)}"
        return [dict(r) for r in self.conn.execute(sql)]

    def generation(self, gid=None):
        if gid is None:
            rows = list(self.conn.execute("SELECT * FROM generations ORDER BY id DESC LIMIT 2"))
            if len(rows) < 2:
                return None
            row = rows[1]  # 上一步的世代
        else:
            row = self.conn.execute("SELECT * FROM generations WHERE id = ?", (gid,)).fetchone()
        if not row:
            return None
        data = json.loads(row["snapshot"])
        data["id"] = row["id"]
        data["ts"] = row["ts"]
        data["action"] = row["action"]
        return data

    def commit(self):
        self.conn.commit()

    def rollback_conn(self):
        self.conn.rollback()

    def close(self):
        self.conn.close()
