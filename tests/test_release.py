"""Run the actual release installer in fresh homes with no network access."""
import io
import os
from pathlib import Path
import subprocess
import tarfile
import tempfile
import unittest
import zipfile

from scripts import release
from test_cli import BIN


class Installer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        version = subprocess.check_output([BIN, "--version"], text=True).strip()
        cls.tag = "v" + version.split()[1]
        cls.assets = release.package(release.ROOT, BIN, cls.tag, release.REPOSITORY)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.home = self.root / "Home with spaces"
        self.home.mkdir()
        self.bin = self.home / ".local/bin"
        self.installed = self.bin / "pi-blood"
        self.docs = self.home / ".local/share/pi-blood"
        self.tools = self.root / "tools"
        self.tools.mkdir()
        self.archive = self.root / release.ASSET
        for name, data in self.assets.items():
            (self.root / name).write_bytes(data)
        self.env = {"HOME": str(self.home), "PATH": f"{self.tools}:/usr/bin:/bin",
                    "TEST_ARCHIVE": str(self.archive), "TEST_TAG": self.tag,
                    "TEST_REPO": "github.com/" + release.REPOSITORY}
        self.fake("uname", 'if [ "$1" = -s ]; then echo Darwin; else echo arm64; fi')
        self.fake("sw_vers", "echo 15.0")
        self.fake("gh", """
test "$1 $2 $3" = "release download $TEST_TAG"
test "$4" = --repo
test "$5" = "$TEST_REPO"
test "$6" = --pattern
test "$7" = pi-blood-macos-arm64.tar.gz
test "$8" = --output
cp "$TEST_ARCHIVE" "$9"
""")
        self.fake("curl", "exit 99")

    def fake(self, name, body):
        path = self.tools / name
        path.write_text("#!/bin/sh\nset -eu\n" + body + "\n")
        path.chmod(0o755)

    def install(self, *args, success=True):
        p = subprocess.run(["/bin/sh", "-s", "--", *args], cwd=self.root,
                           env=self.env, input=self.assets["install.sh"],
                           capture_output=True, timeout=15)
        self.assertEqual(p.returncode == 0, success, (p.stdout, p.stderr))
        self.assertFalse(list(self.bin.glob(".pi-blood.*")))
        return (p.stdout + p.stderr).decode()

    def test_archive_and_license_inventory(self):
        subprocess.run(["shasum", "-a", "256", "-c", "SHA256SUMS"], env=self.env,
                       cwd=self.root, check=True, capture_output=True)
        with tarfile.open(fileobj=io.BytesIO(self.assets[release.ASSET])) as tar:
            self.assertEqual(tar.getnames(), ["pi-blood", "LICENSE", "THIRD_PARTY_NOTICES.txt"])
            self.assertEqual(tar.extractfile("pi-blood").read(), BIN.read_bytes())
            self.assertEqual(tar.extractfile("LICENSE").read(), (release.ROOT / "LICENSE").read_bytes())
            notices = tar.extractfile("THIRD_PARTY_NOTICES.txt").read()
            for path in (release.ROOT / "licenses").rglob("*"):
                if path.is_file():
                    self.assertIn(path.read_bytes(), notices)
            self.assertIn(b"Copyright (c) 2026 Earendil Inc.", notices)
            self.assertIn(b"Copyright (c) 2026 Anomaly", notices)

    def test_private_install_and_reinstall(self):
        out = self.install()
        self.assertIn("export PATH=", out)
        self.assertIn("Codex CLI is required", out)
        self.assertEqual(self.installed.read_bytes(), BIN.read_bytes())
        self.assertEqual((self.docs / "LICENSE").read_bytes(), (release.ROOT / "LICENSE").read_bytes())
        self.assertIn("Earendil Inc.", (self.docs / "THIRD_PARTY_NOTICES.txt").read_text())
        self.env["PATH"] = str(self.bin) + ":" + self.env["PATH"]
        self.fake("codex", "exit 99")
        out = self.install("--with-codex")
        self.assertNotIn("export PATH=", out)
        self.assertNotIn("Codex CLI is required", out)
        version = subprocess.check_output([self.installed, "--version"], env=self.env, text=True)
        self.assertEqual(version.strip(), "pi-blood " + self.tag[1:])

    def test_local_archive_does_not_need_github(self):
        self.fake("gh", "exit 88")
        self.install("--archive", str(self.archive))
        self.assertTrue(os.access(self.installed, os.X_OK))

    def test_friend_zip_works_without_github_or_network(self):
        self.fake("gh", "exit 88")
        with zipfile.ZipFile(self.root / f"pi-blood-{self.tag}-macos-arm64.zip") as z:
            z.extractall(self.root / "From a friend")
        bundle = self.root / "From a friend" / f"pi-blood-{self.tag}"
        subprocess.run(["shasum", "-a", "256", "-c", "SHA256SUMS"], env=self.env,
                       cwd=bundle, check=True, capture_output=True)
        subprocess.run(["sh", bundle / "install.sh"], cwd=self.home, env=self.env,
                       check=True, capture_output=True)
        self.assertEqual(self.installed.read_bytes(), BIN.read_bytes())

    def test_corruption_and_download_failure_keep_existing_binary(self):
        self.bin.mkdir(parents=True)
        self.installed.write_bytes(b"previous")
        self.archive.write_bytes(b"truncated")
        self.assertIn("SHA-256 mismatch", self.install(success=False))
        self.assertEqual(self.installed.read_bytes(), b"previous")
        self.fake("gh", "exit 1")
        self.assertIn("repository access", self.install(success=False))
        self.assertEqual(self.installed.read_bytes(), b"previous")

    def test_optional_codex_only_when_missing(self):
        self.fake("curl", r"""
while [ "$1" != --output ]; do shift; done
test "$3" = https://chatgpt.com/codex/install.sh
cat > "$2" <<'INNER'
set -eu
test "$1 $2" = "--release 0.180.0"
test -z "${GH_TOKEN-}${GITHUB_TOKEN-}"
printf '#!/bin/sh\nexit 0\n' > "$CODEX_INSTALL_DIR/codex"
chmod 755 "$CODEX_INSTALL_DIR/codex"
INNER
""")
        self.env.update(GH_TOKEN="fixture", GITHUB_TOKEN="fixture")
        self.assertIn("official OpenAI installer", self.install("--with-codex"))
        self.assertTrue(os.access(self.bin / "codex", os.X_OK))
        self.assertNotIn("official OpenAI installer", self.install("--with-codex"))

    def test_unsupported_macs_and_unsafe_targets(self):
        self.fake("sw_vers", "echo 14.5")
        self.assertIn("macOS 15", self.install(success=False))
        self.fake("sw_vers", "echo 15")
        self.fake("uname", 'if [ "$1" = -s ]; then echo Darwin; else echo x86_64; fi')
        self.fake("sysctl", "echo 0")
        self.assertIn("Apple Silicon", self.install(success=False))
        self.fake("sysctl", "echo 1")
        self.bin.mkdir(parents=True)
        self.installed.symlink_to(self.archive)
        self.assertIn("Refusing", self.install(success=False))
        self.assertEqual(self.archive.read_bytes(), self.assets[release.ASSET])

    def test_invalid_version_or_repository(self):
        for tag, repo in [(self.tag, "bad'var/repo"), ("v1.0.1-dev", "a/b")]:
            with self.assertRaises(ValueError):
                release.package(release.ROOT, BIN, tag, repo)
