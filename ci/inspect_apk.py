"""Inspect a single signed UBA player before artifact upload. Never modify it."""
import base64
import binascii
import hashlib
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import zipfile
from prepare import digest, file, require


def player():
    start = Path(".uba/build-start")
    require(start.exists(), "Missing pre-build timestamp")
    candidates = set()
    for key in ("UNITY_PLAYER_PATH", "OUTPUT_DIRECTORY", "UNITY_BUILD_OUTPUT_PATH", "BUILD_OUTPUT_DIRECTORY"):
        if not os.getenv(key):
            continue
        path = Path(os.environ[key]).resolve()
        root = path if path.is_dir() else path.parent
        require(root != Path(root.anchor), "Refusing filesystem-wide APK search")
        for item in root.rglob("*"):
            if item.suffix.lower() not in (".apk", ".aab", ".obb") or not item.is_file():
                continue
            if item.stat().st_mtime >= start.stat().st_mtime:
                candidates.add(item.resolve())
    require(len(candidates) == 1, f"Expected one fresh Android artifact, found {candidates}")
    apk = candidates.pop()
    require(apk.suffix.lower() == ".apk", f"Unexpected output: {apk}")
    return file(apk)


def tool(name):
    for key in ("ANDROID_SDK_ROOT", "ANDROID_HOME"):
        if os.getenv(key):
            base = Path(os.environ[key]) / "build-tools"
            versions = sorted(base.glob("*"), key=lambda p: tuple(map(int, re.findall(r"\d+", p.name))), reverse=True)
            for folder in versions:
                exe = shutil.which(name, path=str(folder))
                if exe:
                    return exe
    exe = shutil.which(name)
    require(exe, "Missing Android check tool: " + name)
    return exe


def elf(data, name):
    require(data[:6] == b"\x7fELF\x02\x01" and struct.unpack_from("<H", data, 18)[0] == 183,
            f"Invalid ARM64 ELF: {name}")
    offset = struct.unpack_from("<Q", data, 32)[0]
    stride, count = struct.unpack_from("<HH", data, 54)
    loads = 0
    for i in range(count):
        kind, _, off, va, _, _, _, alignment = struct.unpack_from("<IIQQQQQQ", data, offset + stride*i)
        if kind == 1:
            loads += 1
            require(alignment >= 16384 and alignment % 16384 == 0 and (va-off) % 16384 == 0,
                    f"16 KB ELF alignment failed: {name} LOAD {i}, alignment {alignment}")
    require(loads, f"No LOAD segments: {name}")


def manifest(info):
    package = re.search(r"^package: name='([^']+)' versionCode='(\d+)' versionName='([^']+)'", info, re.M)
    require(package and package[1] == "com.jess.lsdrmobile" and int(package[2]) > 0
            and package[3] == "1.0." + package[2], "Unexpected package or version")
    minimum = re.search(r"^sdkVersion:'(\d+)'", info, re.M)
    target = re.search(r"^targetSdkVersion:'(\d+)'", info, re.M)
    require(minimum and target and int(minimum[1]) == 26 and int(target[1]) >= 26, "Invalid SDK levels")
    print(package[0], minimum[0], target[0])
    require(int(package[2]) > int(os.getenv("PREVIOUS_VERSION_CODE", "0")), "Version must increase")


def verify_signer(signer, apk):
    # Build-tools 37 changed "Signer #1" to scheme labels like "V3.0 Signer:".
    # Hash the verified certificate itself, independent of these display labels.
    output = subprocess.check_output([signer, "verify", "--verbose", "--print-certs-pem", str(apk)])
    lines = [line.strip() for line in output.splitlines()]
    counts = [line for line in lines if line.startswith(b"Number of signers:")]
    require(counts == [b"Number of signers: 1"], "apksigner must report exactly one signer")
    begin, end = b"-----BEGIN CERTIFICATE-----", b"-----END CERTIFICATE-----"
    require(lines.count(begin) == lines.count(end) == 1,
            f"Expected one verified signer certificate, found {lines.count(begin)} PEM blocks")
    try:
        der = base64.b64decode(b"".join(lines[lines.index(begin)+1:lines.index(end)]), validate=True)
    except binascii.Error:
        raise SystemExit("Malformed apksigner certificate encoding")
    require(der, "Empty apksigner certificate")
    fingerprint = hashlib.sha256(der).hexdigest()
    print("Signer SHA-256", fingerprint)
    pin = os.getenv("EXPECTED_SIGNER_SHA256", "").replace(":", "").lower()
    if not pin:
        print("WARNING: no signer pin. Compare to installed build before updating.")
    require(not pin or fingerprint == pin, "Signer changed! Stop before updating.")


def inspect(apk):
    print("APK", apk.name, "SHA-256", digest(apk), flush=True)
    signer, aapt, align = map(tool, ("apksigner", "aapt", "zipalign"))
    print("Android tool directories:", *(Path(p).parent.name for p in (signer, aapt, align)), flush=True)
    verify_signer(signer, apk)
    manifest(subprocess.check_output([aapt, "dump", "badging", str(apk)], encoding="utf8", errors="replace"))
    help_text = subprocess.run([align, "-h"], capture_output=True, text=True)
    require("-P" in help_text.stdout + help_text.stderr, "Missing 16 KB zipalign support. Use build-tools 35+.")
    result = subprocess.run([align, "-c", "-P", "16", "-v", "4", str(apk)], capture_output=True, text=True)
    failures = []
    if result.returncode:
        failures.append("ZIP alignment failed: " + (result.stdout + result.stderr)[-500:])
    with zipfile.ZipFile(apk) as z:
        libs = [n for n in z.namelist() if n.startswith("lib/") and n.endswith(".so")]
        require({n.split("/")[1] for n in libs} == {"arm64-v8a"} and
                all("lib/arm64-v8a/" + n in libs for n in ("libunity.so", "libil2cpp.so")), "Expected ARM64 IL2CPP only")
        for name in libs:
            try:
                elf(z.read(name), name)
            except SystemExit as error:
                failures.append(str(error))
    require(not failures, "\n".join(failures))
    print(f"Verified 16 KB ZIP and ELF alignment for {len(libs)} ARM64 libraries")


if __name__ == "__main__":
    try:
        inspect(player())
    except subprocess.CalledProcessError as error:
        raise SystemExit(f"Failed check: {Path(error.cmd[0]).name} (exit {error.returncode})")
