using System;
using System.Linq;
using UnityEditor;
using UnityEditor.Build;
using UnityEngine;

namespace LSDR.Mobile
{
    public static class CloudBuild
    {
        public static void PreExport()
        {
            if (EditorUserBuildSettings.activeBuildTarget != BuildTarget.Android)
                throw new BuildFailedException("LSDR-S26 requires the Android target.");

            string[] expected = { "loading_screen", "intro", "titlescreen", "load_mod", "video_dream", "text_dream" };
            var scenes = EditorBuildSettings.scenes.Where(s => s.enabled).Select(s => s.path).ToArray();
            if (!scenes.SequenceEqual(expected.Select(name => "Assets/UnityEditor/Scenes/" + name + ".unity")) ||
                scenes.Any(path => !AssetDatabase.LoadAssetAtPath<SceneAsset>(path)))
                throw new BuildFailedException("Check enabled LSDR scenes and their order.");

            var mod = AssetDatabase.LoadAssetAtPath<SDK.Data.LSDRevampedMod>(
                "Assets/Resources/Original/OriginalDreamsMod.asset");
            if (!mod || mod.Journals == null || mod.Journals.Count == 0 || !mod.Journals[0])
                throw new BuildFailedException("Original Dreams journal failed to import.");
            var dreams = mod.Journals[0].Dreams;
            if (dreams == null || dreams.Count != 14 || dreams.Any(d => !d) ||
                !dreams.Any(d => d.FirstDay) || dreams.Count(d => d.Linkable) < 2)
                throw new BuildFailedException("Invalid built-in first day or link destinations.");
            foreach (var dream in dreams)
            {
                string path = "Assets/Resources/" + dream.DreamPrefabPath + ".prefab";
                if (!AssetDatabase.LoadAssetAtPath<GameObject>(path))
                    throw new BuildFailedException("Missing imported dream: " + path);
            }

            const BuildTargetGroup group = BuildTargetGroup.Android;
            const string id = "com.jess.lsdrmobile";
            // UTC seconds since 2024. Keep increasing across UBA configuration changes.
            int code = checked((int)(DateTimeOffset.UtcNow.ToUnixTimeSeconds() - 1704067200L));
            PlayerSettings.SetApplicationIdentifier(group, id);
            PlayerSettings.SetScriptingBackend(group, ScriptingImplementation.IL2CPP);
            PlayerSettings.Android.targetArchitectures = AndroidArchitecture.ARM64;
            PlayerSettings.Android.minSdkVersion = AndroidSdkVersions.AndroidApiLevel26;
            PlayerSettings.Android.targetSdkVersion = AndroidSdkVersions.AndroidApiLevelAuto;
            PlayerSettings.Android.bundleVersionCode = code;
            PlayerSettings.bundleVersion = "1.0." + code;
            EditorUserBuildSettings.buildAppBundle = false;
            EditorUserBuildSettings.exportAsGoogleAndroidProject = false;
            PlayerSettings.Android.buildApkPerCpuArchitecture = false;
            PlayerSettings.Android.useAPKExpansionFiles = false;
            PlayerSettings.defaultInterfaceOrientation = UIOrientation.AutoRotation;
            PlayerSettings.allowedAutorotateToLandscapeLeft = true;
            PlayerSettings.allowedAutorotateToLandscapeRight = true;
            PlayerSettings.allowedAutorotateToPortrait = false;
            PlayerSettings.allowedAutorotateToPortraitUpsideDown = false;
            PlayerSettings.Android.renderOutsideSafeArea = false;
            Debug.Log($"LSDR {Application.unityVersion} {id} {code} APK ARM64 IL2CPP min 26 target Auto " +
                      $"development={EditorUserBuildSettings.development} scenes={string.Join(", ", scenes)}");
        }
    }
}
