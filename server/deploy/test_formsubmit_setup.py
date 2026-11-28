"""Require recipient verification and an unmodified reviewed setup bundle."""
import hashlib
import io
import json
from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch, MagicMock
import enable_formsubmit
from enable_formsubmit import validate_bundle


class FormSubmitSetupTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="nullcorp-formsubmit-setup-test-")
        self.addCleanup(self.temporary.cleanup)
        self.bundle = Path(self.temporary.name)
        files = {}
        for name in ["enable_formsubmit.py", "nullcorp-intake-notify-formsubmit.conf"]:
            data = b"Synthetic reviewed setup fixture."
            (self.bundle / name).write_bytes(data)
            files[name] = hashlib.sha256(data).hexdigest()
        self.target = {"files": files, "intake_sha256": "a" * 64, "verification": {
            "recipient": "hello@nullcorp.dev", "activation_verified": True,
            "reference": "NC-0123456789ABCDEF", "gmail_message_id": "1234abcdef123456"}}
        self.save()

    def save(self):
        (self.bundle / "target.json").write_text(json.dumps(self.target))

    def test_verified_matching_bundle_is_accepted(self):
        self.assertEqual(validate_bundle(self.bundle), self.target)

    def test_other_recipient_or_unverified_delivery_is_rejected(self):
        for key, value in [("recipient", "other@example.com"), ("activation_verified", False),
                           ("gmail_message_id", ""), ("reference", "unverified")]:
            original = self.target["verification"][key]
            self.target["verification"][key] = value
            self.save()
            with self.assertRaises(ValueError):
                validate_bundle(self.bundle)
            self.target["verification"][key] = original

    def test_changed_file_or_extra_setup_path_is_rejected(self):
        (self.bundle / "enable_formsubmit.py").write_bytes(b"Changed.")
        with self.assertRaises(ValueError):
            validate_bundle(self.bundle)
        self.target["files"]["extra.env"] = "b" * 64
        self.save()
        with self.assertRaises(ValueError):
            validate_bundle(self.bundle)

    def prepare_activation(self):
        base, settings, dropins = [self.bundle / name for name in ["app", "settings", "dropins"]]
        current = base / "releases" / ("a" * 40)
        (current / "server").mkdir(parents=True)
        source = b"Synthetic receiver for isolated activation testing."
        (current / "server/intake.py").write_bytes(source)
        (base / "current").symlink_to(current)
        settings.mkdir(); dropins.mkdir()
        (settings / "notifications.env").write_text("NULLCORP_NOTIFY_BACKEND=slack\n")
        old_dropin = b"Existing scoped worker configuration."
        (dropins / "slack.conf").write_bytes(old_dropin)
        database = self.bundle / "requests.sqlite3"
        with closing(sqlite3.connect(database)) as db:
            with db:
                db.execute("CREATE TABLE requests (request_id TEXT,reference TEXT,kind TEXT,created_at TEXT,payload TEXT,notified_at TEXT)")
                db.execute("INSERT INTO requests VALUES ('id','NC-0123456789ABCDEF','quote','2026-11-28','private original request',NULL)")
        self.target.update(intake_sha256=hashlib.sha256(source).hexdigest(),
                           previous_slack_dropin_sha256=hashlib.sha256(old_dropin).hexdigest(),
                           machine_id_sha256=hashlib.sha256(Path('/etc/machine-id').read_bytes()).hexdigest())
        self.save()
        return base, settings, dropins, database

    def activate(self, fixture, fail_worker=False):
        base, settings, dropins, database = fixture
        commands = []
        failed = False
        def run(*args):
            nonlocal failed
            commands.append(args)
            if fail_worker and args == ("systemctl", "start", "nullcorp-intake-notify.service") and not failed:
                failed = True
                raise RuntimeError("Synthetic worker failure.")
            if "--property=EnvironmentFiles" in args:
                return str(settings / "notifications.env")
            return ""
        with patch.multiple(enable_formsubmit, BASE=base, SETTINGS=settings, DATABASE=database, DROPINS=dropins,
                            __file__=str(self.bundle / "enable_formsubmit.py")), \
                patch("enable_formsubmit.os.geteuid", return_value=0), \
                patch("enable_formsubmit.subprocess.run", return_value=MagicMock(returncode=0)), \
                patch("enable_formsubmit.run", side_effect=run), \
                patch("sys.argv", ["enable_formsubmit.py", "--apply"]), patch("sys.stdout", new=io.StringIO()):
            enable_formsubmit.main()
        return commands

    def test_activation_switches_only_worker_and_preserves_original_request(self):
        fixture = self.prepare_activation()
        base, settings, dropins, database = fixture
        self.activate(fixture)
        self.assertFalse((dropins / "slack.conf").exists())
        self.assertTrue((dropins / "formsubmit.conf").is_file())
        self.assertEqual((settings / "notifications.env").read_text(), "NULLCORP_NOTIFY_BACKEND=formsubmit\nNULLCORP_FORMSUBMIT_TO=hello@nullcorp.dev\n")
        self.assertEqual((settings / "notifications.env").stat().st_mode & 0o777, 0o600)
        with closing(sqlite3.connect(database)) as db:
            self.assertEqual(db.execute("SELECT payload FROM requests").fetchone()[0], "private original request")
        self.assertEqual(len(list((base / "setup-backups").glob("*/requests.sqlite3"))), 1)

    def test_worker_failure_restores_previous_settings_and_keeps_inbox(self):
        fixture = self.prepare_activation()
        base, settings, dropins, database = fixture
        previous = (dropins / "slack.conf").read_bytes()
        with self.assertRaises(RuntimeError):
            self.activate(fixture, fail_worker=True)
        self.assertEqual((dropins / "slack.conf").read_bytes(), previous)
        self.assertFalse((dropins / "formsubmit.conf").exists())
        self.assertEqual((settings / "notifications.env").read_text(), "NULLCORP_NOTIFY_BACKEND=slack\n")
        with closing(sqlite3.connect(database)) as db:
            self.assertEqual(db.execute("SELECT payload FROM requests").fetchone()[0], "private original request")


if __name__ == "__main__":
    unittest.main()
