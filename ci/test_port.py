"""Run from the repository root with python3 ci/test_port.py."""
import json
import os
from pathlib import Path
import re
import struct
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import inspect_apk
import prepare


class Checks(unittest.TestCase):
    def test_project(self):
        prepare.project()
        base = Path("LSDR/Assets/UnityEditor")
        meta = (base / "Input/InputActions.inputactions.meta").read_text()
        guid = re.search(r"guid: (\w+)", meta)[1]
        prefab = (base / "Resources/Prefabs/Game/Game.prefab").read_text()
        for key in ("PointAction", "LeftClickAction", "ActionsAsset"):
            self.assertRegex(prefab, "m_" + key + ": .*guid: " + guid)
        actions = json.loads((base / "Input/InputActions.inputactions").read_text())
        ids = [x["id"] for m in actions["maps"] for x in m["actions"] + m["bindings"]]
        self.assertEqual(len(ids), len(set(ids)))

    def test_uba_hook_paths(self):
        # Both resolution bases must work with the same UBA dashboard settings.
        for base in (Path("."), Path("LSDR")):
            for phase in ("prebuild", "postbuild"):
                script = Path("ci") / f"uba-{phase}.sh"
                self.assertNotIn(b"\r", (base / script).read_bytes())
                subprocess.run(["bash", "-n", str(script)], cwd=base, check=True)
            env = os.environ.copy()
            env.pop("UNITY_PLAYER_PATH", None)
            result = subprocess.run(["bash", "ci/uba-postbuild.sh"], cwd=base,
                                    env=env, text=True, capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Missing UNITY_PLAYER_PATH", result.stderr)

    def test_sdk_pointer_blocks_import(self):
        with TemporaryDirectory() as tmp, patch.object(prepare, "SDK", Path(tmp)):
            vendor = Path(tmp) / "Vendor"
            vendor.mkdir()
            (vendor / "libLSD.dll").write_text("version https://git-lfs.github.com/spec/v1\n")
            with self.assertRaisesRegex(SystemExit, "pointer or invalid file.*libLSD"):
                prepare.verify_sdk()

    def test_lfs_diagnostics_redact_credentials(self):
        for message, expected in (("HTTP 403", "authentication"), ("bandwidth quota", "quota"),
                                  ("404 not found", "missing LFS object"), ("HTTP 429", "rate limited")):
            result = subprocess.CompletedProcess([], 1, "", f"{message} https://secret@example.org")
            self.assertIn(expected, prepare.lfs_failure(result))
            self.assertNotIn("secret", prepare.lfs_failure(result))

    def test_media_checked_before_use(self):
        with TemporaryDirectory() as tmp, patch.object(prepare, "CACHE", Path(tmp)):
            path = Path("LSDR/Assets/a folder/OPENING.STR[0].webm")
            expected = Path(tmp) / "expected"
            expected.write_bytes(b"valid")
            oid = prepare.digest(expected)
            revision = "a" * 40

            def curl(args, **kwargs):
                self.assertTrue(args[-1].endswith(f"/{revision}/LSDR/Assets/a%20folder/OPENING.STR%5B0%5D.webm"))
                Path(args[args.index("-o") + 1]).write_bytes(payload)
                return subprocess.CompletedProcess(args, 0, "200", "")

            with patch.object(prepare.subprocess, "run", side_effect=curl) as request:
                for payload in (b"shorter than expected", b"wrong"):
                    with self.assertRaisesRegex(SystemExit, "mismatch"):
                        prepare.download_media(revision, path, oid, 5)
                    self.assertEqual(list((Path(tmp) / "media").iterdir()), [])
                payload = b"valid"
                result = prepare.download_media(revision, path, oid, 5)
                self.assertEqual(result.read_bytes(), payload)
                request.reset_mock()
                self.assertEqual(prepare.download_media(revision, path, oid, 5), result)
                with self.assertRaisesRegex(SystemExit, "Excluded audio"):
                    prepare.download_media(revision, Path("Music/track.ogg"), oid, 5)
                request.assert_not_called()

    def test_partial_lfs_fetch(self):
        with TemporaryDirectory() as tmp, patch.object(prepare, "download_media") as download:
            found = Path(tmp) / "found"
            found.write_bytes(b"ok")
            missing = Path(tmp) / "missing"
            pending = [(Path("a.png"), prepare.digest(found), 2, found),
                       (Path("b.png"), "b" * 64, 4, missing),
                       (Path("c.png"), "b" * 64, 4, missing)]
            recovered = prepare.fetch_missing("a" * 40, pending)
            self.assertEqual(list(recovered), ["b" * 64])
            download.assert_called_once()

    def test_missing_dependency(self):
        with TemporaryDirectory() as tmp, patch.object(prepare, "SDK", Path(tmp)):
            with self.assertRaisesRegex(SystemExit, "package.json"):
                prepare.project()

    def test_pointer(self):
        with TemporaryDirectory() as tmp:
            item = Path(tmp) / "image.png"
            item.write_bytes(b"image")
            oid = prepare.digest(item)
            self.assertTrue(prepare.valid(item, oid, 5))
            item.write_text(f"version https://git-lfs.github.com/spec/v1\noid sha256:{oid}\nsize 5\n")
            self.assertFalse(prepare.valid(item, oid, 5))
            item.write_bytes(b"other")
            self.assertFalse(prepare.valid(item, oid, 5))

    def test_checkout_exclusions(self):
        import configparser
        import fnmatch
        config = configparser.ConfigParser()
        config.read(".lfsconfig")
        excluded = config["lfs"]["fetchexclude"].split(",")
        for path, _, _ in prepare.pointers():
            if prepare.optional(path):
                self.assertTrue(any(fnmatch.fnmatchcase(path.name, pattern)
                                    for pattern in excluded), str(path))

    def test_optional(self):
        for name in ("LoadedTracks/test.wav", "Sound/Menu/In Linking.ogg", "Music/test.ogg"):
            self.assertTrue(prepare.optional(Path(name)))
        self.assertFalse(prepare.optional(Path("FILM/video.webm")))

    def test_elf(self):
        data = bytearray(120)
        data[:6] = b"\x7fELF\x02\x01"
        struct.pack_into("<H", data, 18, 183)
        struct.pack_into("<Q", data, 32, 64)
        struct.pack_into("<HH", data, 54, 56, 1)
        struct.pack_into("<IIQQQQQQ", data, 64, 1, 0, 0, 0, 0, 0, 0, 16384)
        inspect_apk.elf(data, "aligned")
        struct.pack_into("<Q", data, 112, 4096)
        with self.assertRaisesRegex(SystemExit, "alignment failed"):
            inspect_apk.elf(data, "unaligned")

    def test_output(self):
        with TemporaryDirectory() as tmp, patch.dict(os.environ, {"UNITY_PLAYER_PATH": tmp}, clear=True):
            cwd = Path.cwd()
            try:
                os.chdir(tmp)
                Path(".uba").mkdir()
                apk = Path(tmp).resolve() / "app.apk"
                apk.write_bytes(b"fixture")
                os.utime(apk, (1, 1))
                Path(".uba/build-start").touch()
                with self.assertRaisesRegex(SystemExit, "one fresh"):
                    inspect_apk.player()
                apk.touch()
                self.assertEqual(inspect_apk.player(), apk)
                Path("other.apk").touch()
                with self.assertRaisesRegex(SystemExit, "one fresh"):
                    inspect_apk.player()
            finally:
                os.chdir(cwd)

    def test_manifest(self):
        info = ("package: name='com.jess.lsdrmobile' versionCode='42' versionName='1.0.42'\n"
                "sdkVersion:'26'\ntargetSdkVersion:'35'")
        with patch.dict(os.environ, {"PREVIOUS_VERSION_CODE": "41"}):
            inspect_apk.manifest(info)
            with self.assertRaisesRegex(SystemExit, "package"):
                inspect_apk.manifest(info.replace("lsdrmobile", "other"))
        with patch.dict(os.environ, {"PREVIOUS_VERSION_CODE": "42"}):
            with self.assertRaisesRegex(SystemExit, "increase"):
                inspect_apk.manifest(info)


if __name__ == "__main__":
    unittest.main()
