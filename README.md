# LSD: Revamped for Android — Made with AI

> [!IMPORTANT]
> **This unofficial Android port was made with AI.** OpenAI Codex wrote the Android port code, including the touchscreen controls, mobile diagnostics, and build scripts. [JessORama8](https://github.com/JessORama8) directed the work and tested the port on a Samsung Galaxy S26 Ultra.
>
> **Original game credit** goes to Figglewatts and the contributors to [LSD: Revamped](https://github.com/Figglewatts/LSDRevamped). The AI disclosure applies to the Android port in this fork.

[Android source (Unity 6)](https://github.com/JessORama8/LSDRevamped-Android-Codex-Port/tree/codex/s26-unity6) · [Android build guide](https://github.com/JessORama8/LSDRevamped-Android-Codex-Port/blob/codex/s26-unity6/ANDROID-CLOUD.md)

---

## Original desktop project

LSD: Revamped is a remake of the cult-classic game LSD: Dream Emulator.

### Prerequisites

- [Git LFS](https://git-lfs.github.com/)
- Unity 2021.3.45f2 installed via Unity Hub
- [nuget.exe](https://learn.microsoft.com/en-us/nuget/install-nuget-client-tools#nugetexe-cli)
  - If you are using Mac or Linux, there are instructions above for running nuget.exe with mono.

### Quick start

1. Ensure you've prepared the prerequisites as above.
2. Clone this repo:
   ```terminal
   $ git clone https://github.com/Figglewatts/LSDRevamped.git
   ```
3. Run `nuget.exe restore -PackagesDir LSDR/nuget-packages LSDR/packages.config` to download and install the NuGet packages.
4. Run the `move-packages` shell script in `LSDR/`. There is a Bash version and a PowerShell version.
5. Open `LSDR/` in Unity.
6. All done!
