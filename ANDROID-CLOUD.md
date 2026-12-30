# LSDR on Galaxy • private manual builds

> [!IMPORTANT]
> **This Android port was made with AI.** OpenAI Codex wrote the Android code and build scripts under JessORama8’s direction. JessORama8 tested the port on a Galaxy S26 Ultra. The original [LSD: Revamped](https://github.com/Figglewatts/LSDRevamped) is by Figglewatts and contributors.

**Source** [JessORama8/LSDRevamped-Android-Codex-Port](https://github.com/JessORama8/LSDRevamped-Android-Codex-Port), starting from master at e4d5bfe3899cd451328003d741ac8a27acec9ffb. Public fork branches expose source changes. Keep APKs, logs, signing material and saves private. No upstream PR.

## From your phone

1. Review the Codex diff. Connect GitHub to Codex for this fork if needed. Have Codex push the approved branch to the fork. In GitHub open **Branches**, select it, and check the commit against the Codex reply. A local commit cannot be built by UBA. If merged, use the branch and SHA containing the merge.
2. In [Unity Cloud](https://cloud.unity.com) open or create a private project, then **Development → Build Automation → Source control**. Connect just this fork. For manual builds grant read-only Contents access in the official dashboard. Never send tokens or signing keys in chat.
3. Check included minutes and available Android editor/SDK options before building. Leave paid usage, automatic triggers, retries and external sharing off. Create **LSDR-S26**, Android, subfolder **LSDR**, preferably Windows 11 24H2. Leave scene overrides empty. Pick a matching pair below.
   - **codex/s26-android** keeps Unity 2021.3.45f2 (88f88f591b2e). Use only if offered with a compatible SDK. This editor predates official 16 KB support. Its native libraries may fail post-build validation.
   - **codex/s26-unity6** targets Unity 6000.0.85f2 (b028303d8e7d), Android SDK 35, NDK r27c. Use this candidate if the baseline is unavailable or alignment fails. The [current SDK table](https://docs.unity.com/en-us/build-automation/reference/available-android-sdk-versions) lists Unity 6, without confirming dashboard patch availability. If neither pair appears, share the available editor and SDK choices before spending a build. Keep a 2022.3.62f3 migration separate if that patch is offered instead.
4. Select **Development Build**, **Auto-generated debug keystore** and **single APK**. Keep the same configuration and signing identity for updates. No app bundle, split APK, OBB or asset packs. Use Native Git. On codex/s26-unity6 the repository's .lfsconfig excludes WAV and OGG from normal Git LFS checkout and pull. Keep GIT_LFS_SKIP_SMUDGE=1 if set. The hook fetches required sound effects by exact path. Avoid forced bulk LFS downloads or overriding the repository exclusions. On codex/s26-android the checkout still needs GIT_LFS_SKIP_SMUDGE=1 and automatic LFS pull disabled.
5. Under **Advanced settings → Script hooks** save all three entries, including the method without parentheses.

   | Field | Value |
   |---|---|
   | Pre-Build Script | `ci/uba-prebuild.sh` |
   | Pre-Export Method | `LSDR.Mobile.CloudBuild.PreExport` |
   | Post-Build Script | `ci/uba-postbuild.sh` |

   Keep these same paths with the LSDR project subfolder. The project-level scripts forward to the repository scripts. Build #1 at 8985e5a skipped both hooks and failed SDK compilation. On the next clean build check the log for **LSDR prebuild hook started**, **Verified SDK reference libLSD.dll**, **Verified SDK reference MoonSharp.Interpreter.dll**, then **LSDR prebuild complete** before Unity opens. If you see “Script configured, but not found” again, capture that line and the revision before another attempt.

6. Under **Configurations** tap **Build** once on the updated branch. Avoid replaying an older revision. Verify the SHA in **Build history**. Save the APK hash, version code and signer SHA-256 privately. For an update set EXPECTED_SIGNER_SHA256 and PREVIOUS_VERSION_CODE in the configuration to match the prior successful build. A signer mismatch or lower version means stop.
7. On success use **⋮ → Download .ZIP file**, then **Samsung My Files → Downloads → Extract**. Tap the APK. Permit installation from My Files only if needed and revoke afterward. Keep existing data. If the signature conflicts, stop and check the signing configuration. Never uninstall or clear storage as a shortcut.

## Touch test in airplane mode

- Cold launch. Triple-tap the upper-left inside the safe area in a development build to open diagnostics. Check version, startup stage, graphics API and actual page bytes. Close it. Tap to skip the intro. Confirm the real title screen appears.
- Open Settings. Test direct taps, dragging a list and slider, confirmation, cancel and Android Back. Confirm Revamped on first run. Change sensitivity and invert Y. Apply, then check again after relaunch.
- Tap Start normally. Drag the left half to move and the right half to look. Hold Run with a third finger or use Lock run. Unlock and stop moving to end an existing sprint. Hold Behind. Tap Interact near an interactive object and trigger a scripted encounter. Profile cycles the visual settings. Verify fog, texture changes, pixelation, fades and aspect ratio in both orientations.
- Try Classic. The left thumb turns and steps via the D-pad. Use Strafe L/R and Look up/Down. Switch back to Revamped. If available, use an Xbox controller, then touch again and disconnect it. Check for stuck controls.
- Hold forward against a linkable surface for about two seconds. Confirm a different dream loads with controls restored. Pause, resume, background the app and return. Let the day finish normally. Verify results and Graph, then record day and graph position. Close, relaunch offline and verify both persisted. Check credits and skipping a special day. A console load alone cannot verify progression.
- On a failure use **Copy** in diagnostics. It retains a bounded failure summary and method names locally. For an install failure or crash before managed startup, record the exact Android message or launch symptom. For a build error send the build ID, revision and first meaningful error with nearby lines, with secrets removed.

## What the hooks check

Run only in a disposable build checkout. The pre-build hook moves excluded audio, sequences and their metadata into ignored .uba/excluded. The omitted file list is .uba/missing-audio.txt. The tested checkout omitted 904 audio files (menu music, original tracks, additional tracks and sample banks) plus 70 raw sequences. Audio code and selected effects remain. No soundtrack download is needed.

Build #2 at 59476ba ran the hook and verified the NuGet archives but failed at Git LFS fetch. The hook now rechecks the local LFS cache after the fetch. If any required objects are still missing, it requests just those files from the public fork on media.githubusercontent.com at the exact checked-out commit. It uses no dashboard credentials and checks the byte count and SHA-256 from each committed pointer before installation. A "Recovering" line is expected if the native fetch fails. Look for "Verified 226 assets" and "LSDR prebuild complete" before Unity opens. On failure share the first error with its path and HTTP or curl code. Avoid sharing credentials or signed URLs.

The builder needs Bash, Git, Git LFS, curl, Python 3.9+ (native python.exe under Cygwin), NuGet HTTPS access, Unity's package registry and the locked AssetBundles-Browser Git dependency. SHA-256 verified flat-container packages supply the four exact DLLs via move-packages.bash. The pre-export hook checks imported scenes, journal and dream references before configuring ARM64 IL2CPP, API 26 minimum, highest available target, both landscapes and com.jess.lsdrmobile. Version codes use UTC seconds since January 2024. The existing JSON saves/settings and protobuf controls keep their paths and formats.

Post-build requires ANDROID_SDK_ROOT, ANDROID_HOME or Android tools on PATH, including build-tools 35+ for zipalign -P 16. The script checks fresh output near UNITY_PLAYER_PATH and optional output directories, signature, package, versions, ABI, ZIP alignment and ELF LOAD segments. A missing tool leaves the check unverified. A failed alignment check needs a compatible editor or native library. Do not infer page size from the phone model.

Build #3 at 8fe9722 exported the APK and stopped at “Missing or ambiguous signer certificate”. Build Tools 37 reproduces that error with the old script because its signer labels changed. The hook now asks apksigner to verify the APK and return the certificate in PEM format. It requires one signer and one certificate and hashes the decoded certificate for the SHA-256 pin. Keep the same keystore. Look for both **Signer SHA-256** and **Verified 16 KB ZIP and ELF alignment** in the next build log.

Local checks are `python3 ci/test_port.py`, `bash -n ci/uba-prebuild.sh`, `bash -n ci/uba-postbuild.sh` and `git diff --check`. These do not establish Unity compilation, Android compatibility or playability. Inspect actual IL2CPP, shader, package resolution, serialization, MoonSharp and device results before accepting the migration.
