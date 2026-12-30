"""Pre-import validation and pinned NuGet extraction. Run in a disposable UBA checkout."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
from urllib.parse import quote
import xml.etree.ElementTree as ET
import zipfile

ROOT = Path("LSDR")
SDK = ROOT / "Packages/com.figglewatts.lsdr.sdk"
CACHE = Path(".uba")
PACKAGES = {
    "NVorbis": ("0.9.0", "net45/NVorbis.dll", "1f1b570b9d6100bea79361cf6d223fdf10f1dce5be8ce70a99781f52730d925f"),
    "protobuf-net": ("2.4.0", "net40/protobuf-net.dll", "8d62bcdc214aa888acce58cf667305047b7a1dadc77b3b298c473da752edd480"),
    "SharpZipLib": ("1.1.0", "net45/ICSharpCode.SharpZipLib.dll", "0f4bb6666a67fde963d90f4a96fd68eb1d098ef55a936d6e712cea74d4b798ca"),
    "MoonSharp": ("2.0.0.0", "net40-client/MoonSharp.Interpreter.dll", "6be871a1c30b36503900737d0b2c5c769942286a6e865d96a2a6912ca45ae060"),
}
SCENES = "loading_screen intro titlescreen load_mod video_dream text_dream".split()


def require(ok, message):
    if not ok:
        raise SystemExit(message)


def file(path):
    require(path.is_file() and path.stat().st_size, f"Missing or empty: {path}")
    return path


def digest(path):
    hash_ = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1048576), b""):
            hash_.update(block)
    return hash_.hexdigest()


def verify_sdk():
    # These two precompiled references are mandatory for the SDK assembly.
    vendor = SDK / "Vendor"
    for name in ("libLSD.dll", "MoonSharp.Interpreter.dll"):
        dll = file(vendor / name)
        with dll.open("rb") as stream:
            require(stream.read(2) == b"MZ", f"Expected a DLL, found a pointer or invalid file: {dll}")
        file(vendor / (name + ".meta"))
        print(f"Verified SDK reference {name} ({dll.stat().st_size} bytes)")


def packages(verify):
    pins = {e.get("id"): e.get("version") for e in ET.parse(file(ROOT / "packages.config")).getroot()}
    require(pins == {k: v[0] for k, v in PACKAGES.items()}, "Unexpected packages.config versions")
    for name, (version, member, checksum) in PACKAGES.items():
        target = ROOT / "nuget-packages" / (name + "." + version) / "lib" / member
        if verify:
            dest = SDK / "Vendor" if name == "MoonSharp" else ROOT / "Assets/UnityEditor/Dep/External"
            require(digest(file(dest / target.name)) == digest(file(target)), f"Incorrect installed {name}")
            continue
        # NuGet's flat container normalizes 2.0.0.0 to 2.0.0.
        key = name.lower()
        v = "2.0.0" if name == "MoonSharp" else version
        archive = CACHE / f"{key}.{v}.nupkg"
        if not archive.exists() or digest(archive) != checksum:
            url = f"https://api.nuget.org/v3-flatcontainer/{key}/{v}/{archive.name}"
            subprocess.run(["curl", "-fsSL", "--retry", "2", "-o", archive.as_posix(), url], check=True)
        require(digest(archive) == checksum, f"NuGet checksum mismatch: {archive}")
        target.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(archive) as package:
            target.write_bytes(package.read("lib/" + member))
        file(target)
    print("Verified installed DLLs" if verify else "Verified exact NuGet archives")


def project():
    file(Path(".gitattributes"))
    file(SDK / "package.json")
    file(ROOT / "Assets/StreamingAssets/credits.json")
    manifest, lock = [json.loads(file(ROOT / "Packages" / f).read_text())["dependencies"]
                      for f in ("manifest.json", "packages-lock.json")]
    browser = "com.unity.assetbundlebrowser"
    require(manifest.get(browser) == "https://github.com/Unity-Technologies/AssetBundles-Browser.git"
            and lock[browser]["version"] == manifest[browser]
            and lock[browser]["hash"] == "ad2a81ec3068eafd48753df1825a8dd7201ce60c"
            and lock[SDK.name]["source"] == "embedded", "Invalid SDK or AssetBundles-Browser lock")
    require(lock["com.unity.nuget.newtonsoft-json"]["version"] == "3.2.1", "Missing JSON dependency")
    for name, version in manifest.items():
        require(lock[name]["version"] == version, f"Package lock mismatch: {name}")
    require(manifest["com.unity.inputsystem"] == lock["com.unity.inputsystem"]["version"], "Input lock mismatch")
    scenes = file(ROOT / "ProjectSettings/EditorBuildSettings.asset").read_text()
    paths = re.findall(r"enabled: 1\s+path: (.*)", scenes)
    require(paths == [f"Assets/UnityEditor/Scenes/{s}.unity" for s in SCENES], "Scene order changed")
    for path in paths:
        file(ROOT / path)
    resources = ROOT / "Assets/Resources"
    original = resources / "Original"
    mod = file(original / "OriginalDreamsMod.asset").read_text()
    journal = file(original / "OriginalDreams.asset").read_text()
    def guid(asset):
        return re.search(r"^guid: (\w+)", file(Path(str(asset) + ".meta")).read_text(), re.M)[1]
    require(guid(original / "OriginalDreams.asset") in mod, "Broken built-in journal reference")
    for i in range(14):
        stage = f"STG{i:02d}"
        prefab = file(original / stage / (stage + ".prefab"))
        require(prefab.read_bytes().startswith(b"%YAML"), f"Invalid dream prefab: {prefab}")
        file(Path(str(prefab) + ".meta"))
        dreams = list(prefab.parent.glob(stage + "-*.asset"))
        require(any(guid(d) in journal and f"DreamPrefabPath: Original/{stage}/{stage}" in d.read_text()
                    for d in dreams), f"Broken journal dream reference: {stage}")
    inputs = ROOT / "Assets/UnityEditor/Input/InputActions.inputactions"
    actions = json.loads(inputs.read_text())
    wrapper = inputs.with_suffix(".cs").read_text().split('FromJson(@"', 1)[1].split('");', 1)[0]
    require(json.loads(wrapper.replace('""', '"')) == actions, "Input wrapper stale")
    ui = actions["maps"][1]
    for action, suffix in (("Point", "position"), ("Click", "press")):
        require(any(a["name"] == action and a["type"] == "PassThrough" for a in ui["actions"])
                and any(b["action"] == action and b["path"] == "<Touchscreen>/touch*/" + suffix
                        for b in ui["bindings"]), "Missing touch binding " + action)


def pointers():
    # Read committed pointers, even if the checkout already contains smudged files.
    entries = subprocess.check_output(["git", "ls-tree", "-rz", "HEAD", "LSDR"]).split(b"\0")
    paths, ids = [], []
    for entry in entries[:-1]:
        meta, path = entry.split(b"\t", 1)
        if path.lower().endswith((b".dll", b".webm", b".png", b".ogg", b".wav", b".tmap", b".tobj")):
            paths.append(Path(path.decode()))
            ids.append(meta.split()[-1])
    blobs = subprocess.check_output(["git", "cat-file", "--batch"], input=b"\n".join(ids) + b"\n")
    pos = 0
    for path in paths:
        line = blobs.index(b"\n", pos)
        size = int(blobs[pos:line].split()[-1])
        data = blobs[line+1:line+1+size]
        pos = line + 2 + size
        match = re.fullmatch(rb"version https://git-lfs.github.com/spec/v1\noid sha256:([a-f0-9]{64})\nsize (\d+)\n?", data)
        require(match, f"Expected LFS pointer in HEAD: {path}")
        yield path, match[1].decode(), int(match[2])


def optional(path):
    if path.suffix.lower() not in (".wav", ".ogg"):
        return False
    return not ({"ETCSE", "SE"} & set(path.parts) or path.name in {
        "linkSound.wav", "click.wav", "select.ogg", "sfxTest.wav", "SE_00003.ogg", "womp-womp.wav"})


def valid(path, oid, size):
    return path.is_file() and path.stat().st_size == size and digest(path) == oid


def lfs_failure(result):
    # Git output can contain PATs, signed URLs and user-specific paths. Only log
    # fixed categories, never the raw command output or authentication headers.
    message = (result.stderr + result.stdout).lower()
    for reason, pattern in (
        ("quota or bandwidth exceeded", r"quota|bandwidth|over its data"),
        ("rate limited", r"\b429\b|rate limit"),
        ("authentication or permission", r"\b40[13]\b|authentication|credential|permission|access denied"),
        ("missing LFS object", r"\b404\b|missing object|object does not exist"),
        ("origin unavailable", r"invalid remote|no such remote|not a valid remote|invalid remote name"),
        ("TLS or network", r"tls|certificate|timeout|resolve host|connection|dial tcp"),
        ("Git LFS arguments", r"unknown flag|unknown option|usage:"),
    ):
        if re.search(pattern, message):
            return reason
    return "unclassified Git LFS error"


def download_media(revision, path, oid, size):
    # Same public fork and commit as the checkout. Do not pass UBA credentials.
    require(re.fullmatch(r"[0-9a-f]{40}", revision), "Expected a full Git revision")
    require(not optional(path), f"Excluded audio requested: {path}")
    url = (f"https://media.githubusercontent.com/media/JessORama8/LSDRevamped-Android-Codex-Port/"
           f"{revision}/{quote(path.as_posix())}")
    dest = CACHE / "media" / oid
    dest.parent.mkdir(parents=True, exist_ok=True)
    if valid(dest, oid, size):
        return dest
    partial = dest.with_suffix(".part")
    try:
        result = subprocess.run([
            "curl", "-q", "--proto", "=https", "-fsSL", "--retry", "2",
            "--connect-timeout", "15", "--max-time", "120", "--max-filesize", str(size),
            "-w", "%{http_code}", "-o", partial.as_posix(), url,
        ], capture_output=True, text=True)
        status = result.stdout.strip()
        if result.returncode:
            reason = {"401": "authentication", "403": "access denied", "404": "object unavailable",
                      "429": "rate limited"}.get(status, "download failed")
            raise SystemExit(f"GitHub media {reason} for {path} (HTTP {status}, curl {result.returncode})")
        require(valid(partial, oid, size), f"GitHub media size or SHA-256 mismatch: {path}")
        partial.replace(dest)
        return dest
    finally:
        partial.unlink(missing_ok=True)


def fetch_missing(revision, pending):
    # A failed batch can already have populated some objects. Deduplicate by
    # pointer and fetch just the objects that are still missing or corrupt.
    missing = {h: (p, n) for p, h, n, src in pending if not valid(src, h, n)}
    if not missing:
        return {}
    print(f"Recovering {len(missing)} required objects from GitHub media at {revision}", flush=True)
    pool = ThreadPoolExecutor(max_workers=4)
    try:
        jobs = {h: pool.submit(download_media, revision, p, h, n) for h, (p, n) in missing.items()}
        return {h: task.result() for h, task in jobs.items()}
    finally:
        pool.shutdown(wait=True, cancel_futures=True)


def music_index():
    """Keep the original clip IDs available even when the audio is absent at import."""
    assets = ROOT / "Assets"
    original = assets / "Resources/Original"
    sound = assets / "UnityEditor/Resources/Sound"
    songs = list(original.glob("STG*/LoadedTracks/*/*Song.asset")) + list((sound / "Music").glob("*.asset"))
    result = {}
    for song in songs:
        data = song.read_text(encoding="utf-8-sig")
        if "guid: d55d2232aba24b96bdfbcbf000f0cea7" not in data:
            continue
        if "Clip: {fileID: 0}" in data:
            continue  # Original intentional silence.
        clip = re.search(r"Clip: \{fileID: 8300000, guid: ([a-f0-9]{32}),", data)
        require(clip and clip[1] not in result, f"Missing or duplicate clip reference in {song}")
        result[clip[1]] = song.with_suffix("").as_posix().split("/Resources/", 1)[1]
    require(len(result) == 651, f"Expected 651 dream and Revamped songs, got {len(result)}")
    title = (assets / "UnityEditor/Scenes/titlescreen.unity").read_text(encoding="utf-8-sig")
    for label in ("NormalMusic", "KanjiMusic", "DownerMusic", "UpperMusic"):
        clip = re.search(label + r": \{fileID: 8300000, guid: ([a-f0-9]{32}),", title)
        require(clip and clip[1] not in result, f"Missing or duplicate menu music reference {label}")
        result[clip[1]] = label
    return result


def assets():
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    print("Validating LFS at", revision)
    needed, omitted = [], []
    for path, oid, size in pointers():
        if optional(path):
            # UBA checkout content is not an authorized local music library.
            omitted.append(path)
            continue
        if path.name != "MoonSharp.Interpreter.dll":
            needed.append((path, oid, size))
    require(sum(p.suffix == ".webm" for p, *_ in needed) >= 38 and
            sum(p.suffix == ".png" for p, *_ in needed) >= 138, "Missing video or texture pointers")
    media = Path(next(s.split("=", 1)[1] for s in subprocess.check_output(
        ["git", "lfs", "env"], text=True).splitlines() if s.startswith("LocalMediaDir=")))
    pending = [(p, h, n, media / h[:2] / h[2:4] / h) for p, h, n in needed if not valid(p, h, n)]
    missing = [p for p, h, n, src in pending if not valid(src, h, n)]
    if missing:
        # Only named SFX and non-audio extensions. No unrestricted LFS pull or checkout.
        include = ["*.webm", "*.png", "*.dll", "*.tmap", "*.tobj"]
        include.extend(p.as_posix() for p in missing if p.suffix in (".wav", ".ogg"))
        try:
            result = subprocess.run(["git", "-c", "lfs.fetchrecentalways=false", "lfs", "fetch",
                                     "--include=" + ",".join(include), "--exclude=", "origin", revision],
                                    capture_output=True, text=True, errors="replace", timeout=180)
            if result.returncode:
                print(f"Git LFS fetch exited {result.returncode}: {lfs_failure(result)}", flush=True)
        except subprocess.TimeoutExpired:
            print("Git LFS fetch timed out after 180 seconds", flush=True)
    recovered = fetch_missing(revision, pending)
    for path, oid, size, src in pending:
        src = recovered.get(oid, src)
        require(valid(src, oid, size), f"Missing or corrupt LFS object {oid}: {path}")
        if path.exists() and path.stat().st_size:
            require(path.stat().st_size < 1024 and path.read_bytes().startswith(b"version https://git-lfs."),
                    f"Refusing to replace modified asset: {path}")
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, path)
        require(valid(path, oid, size), f"Failed LFS validation: {path}")
    (CACHE / "missing-audio.txt").write_text("\n".join(map(str, omitted)), encoding="utf8")
    print(f"Verified {len(needed)} assets. Optional audio omitted: {len(omitted)} (see .uba/missing-audio.txt)")
    if "--stage" in sys.argv:
        index = music_index()
        (ROOT / "Assets/Resources/MobileMusicIndex.txt").write_text(
            "".join(f"{guid}\t{path}\n" for guid, path in sorted(index.items())), encoding="utf-8")
        print(f"Indexed {len(index)} local music slots without bundling audio")
        for path in omitted + list((ROOT / "Assets/Resources/Original").glob("STG*/*.SEQ")):
            for item in (path, Path(str(path) + ".meta")):
                if item.exists():
                    dest = CACHE / "excluded" / item
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    item.replace(dest)


if __name__ == "__main__":
    CACHE.mkdir(exist_ok=True)
    if "--verify-installed" in sys.argv:
        packages(True)
        verify_sdk()
    else:
        project()
        packages(False)
        assets()
