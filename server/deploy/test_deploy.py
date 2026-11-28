"""Verify release input restrictions, data preservation, rollback and proxy scope."""
from contextlib import closing
import hashlib
import io
import json
from pathlib import Path
import sqlite3
import tarfile
import tempfile
import unittest
from unittest.mock import patch

import bootstrap
import release


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="nullcorp-release-test-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.base = self.root / "app"
        self.base.mkdir()
        self.old = self.base / "releases" / ("a" * 40)
        self.new = self.base / "releases" / ("b" * 40)
        self.old.mkdir(parents=True)
        self.new.mkdir()
        self.database = self.root / "private/inbox.sqlite3"
        self.database.parent.mkdir(mode=0o700)
        with closing(sqlite3.connect(self.database)) as db:
            db.execute("CREATE TABLE requests(request_id TEXT PRIMARY KEY, payload TEXT)")
            db.execute("INSERT INTO requests VALUES('existing', 'synthetic existing data')")
            db.commit()
        (self.base / "current").symlink_to(self.old)
        self.initial_state = {"revision": "a" * 40, "current": str(self.old), "previous": None}
        (self.base / "state.json").write_text(json.dumps(self.initial_state))
        patches = [patch.object(release, "BASE", self.base), patch.object(release, "DATABASE", self.database)]
        for item in patches:
            item.start()
            self.addCleanup(item.stop)
        self.files = {"server/intake.py": b"# synthetic runtime\n", "server/gunicorn.conf.py": b"workers=1\n",
                      "server/requirements.lock": b"synthetic-pinned-runtime\n"}
        self.runtime_sha = hashlib.sha256(self.files["server/requirements.lock"]).hexdigest()

    def archive(self, *, extra=None, revision="b" * 40, tamper=False):
        files = dict(self.files)
        metadata = {"service": "nullcorp-intake", "revision": revision,
                    "files": {name: release.sha(data) for name, data in files.items()}}
        if tamper:
            files["server/intake.py"] = b"changed after manifest"
        files["release.json"] = json.dumps(metadata).encode()
        output = io.BytesIO()
        with tarfile.open(fileobj=output, mode="w:gz") as archive:
            for name, data in files.items():
                item = tarfile.TarInfo(name)
                item.size = len(data)
                archive.addfile(item, io.BytesIO(data))
            if extra:
                archive.addfile(*extra)
        output.seek(0)
        return output

    def extract(self, stream, requirements_sha=None):
        path = self.root / "extracted"
        path.mkdir(exist_ok=True)
        return release.extract(stream, path, "b" * 40, requirements_sha or self.runtime_sha)

    def test_valid_release_and_fixed_revision_environment(self):
        metadata = self.extract(self.archive())
        self.assertEqual(metadata["revision"], "b" * 40)
        self.assertEqual((self.root / "extracted/release.env").read_text(), "NULLCORP_RELEASE_SHA=" + "b" * 40 + "\n")

    def test_paths_links_duplicates_and_extra_files_are_rejected(self):
        for name, kind in [("../escape", tarfile.REGTYPE), ("/absolute", tarfile.REGTYPE),
                           ("server/.env", tarfile.REGTYPE), ("requests.sqlite3", tarfile.REGTYPE),
                           ("server/intake.py", tarfile.REGTYPE), ("server/anything.py", tarfile.SYMTYPE)]:
            with self.subTest(name=name):
                member = tarfile.TarInfo(name)
                member.type = kind
                member.linkname = "/etc/passwd" if kind == tarfile.SYMTYPE else ""
                with self.assertRaises(ValueError):
                    self.extract(self.archive(extra=(member, io.BytesIO(b""))))

    def test_manifest_revision_hash_and_dependency_changes_are_rejected(self):
        for options in ({"revision": "c" * 40}, {"tamper": True}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                self.extract(self.archive(**options))
        with self.assertRaises(ValueError):
            self.extract(self.archive(), "0" * 64)

    def test_successful_activation_keeps_existing_rows_and_accepts_new_rows(self):
        def healthy(_revision):
            with closing(sqlite3.connect(self.database)) as db:
                db.execute("INSERT INTO requests VALUES('new', 'synthetic new data')")
                db.commit()
            return True
        with patch.object(release, "run"), patch.object(release, "healthy", side_effect=healthy):
            state = release.activate(self.new, "b" * 40, self.old, "a" * 40)
        self.assertEqual((self.base / "current").resolve(), self.new)
        self.assertEqual(len(release.rows()), 2)
        with closing(sqlite3.connect(state["backup"])) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM requests").fetchone()[0], 1)
            self.assertEqual(db.execute("PRAGMA quick_check").fetchone()[0], "ok")
        self.assertEqual(Path(state["backup"]).stat().st_mode & 0o777, 0o600)
        self.assertEqual(state["previous_revision"], "a" * 40)

    def test_unhealthy_release_restores_previous_code_and_keeps_inbox(self):
        before = release.rows()
        with patch.object(release, "run"), patch.object(release, "healthy", side_effect=[False, True]):
            with self.assertRaises(RuntimeError):
                release.activate(self.new, "b" * 40, self.old, "a" * 40)
        self.assertEqual((self.base / "current").resolve(), self.old)
        self.assertEqual(release.rows(), before)
        self.assertEqual(json.loads((self.base / "state.json").read_text()), self.initial_state)

    def test_timer_start_failure_rolls_back_code_without_changing_state(self):
        def run(*args):
            if args == ("systemctl", "start", *release.TIMERS):
                if not getattr(run, "failed", False):
                    run.failed = True
                    raise RuntimeError("synthetic timer start failure")
        with patch.object(release, "run", side_effect=run), patch.object(release, "healthy", return_value=True):
            with self.assertRaises(RuntimeError):
                release.activate(self.new, "b" * 40, self.old, "a" * 40)
        self.assertEqual((self.base / "current").resolve(), self.old)
        self.assertEqual(json.loads((self.base / "state.json").read_text()), self.initial_state)

    def test_initial_activation_failure_leaves_no_current_release(self):
        (self.base / "current").unlink()
        with patch.object(release, "run"), patch.object(release, "healthy", return_value=False):
            with self.assertRaises(RuntimeError):
                release.activate(self.new, "b" * 40, None, None)
        self.assertFalse((self.base / "current").exists())
        self.assertEqual(len(release.rows()), 1)


class ProxyTests(unittest.TestCase):
    site = '''server {
    server_name vps.nullcorp.dev;
    listen 443 ssl;
    location / { try_files $uri $uri/ =404; }
}
server {
    server_name vps.nullcorp.dev;
    listen 80;
    return 301 https://$host$request_uri;
}
'''

    def test_proxy_is_added_only_to_existing_tls_server_and_is_idempotent(self):
        result = bootstrap.attach_proxy(self.site)
        self.assertEqual(result.count(bootstrap.INCLUDE), 1)
        self.assertIn(bootstrap.INCLUDE, result.split('server {')[1])
        self.assertNotIn(bootstrap.INCLUDE, result.split('server {')[2])
        self.assertEqual(bootstrap.attach_proxy(result), result)

    def test_missing_or_ambiguous_host_and_existing_routes_are_rejected(self):
        for source in (self.site.replace('vps.nullcorp.dev', 'other.example'), self.site + self.site,
                       self.site.replace('location /', 'location = /api/intake')):
            with self.assertRaises(ValueError):
                bootstrap.attach_proxy(source)


if __name__ == "__main__":
    unittest.main()
