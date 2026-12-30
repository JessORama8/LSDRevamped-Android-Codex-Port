#if UNITY_ANDROID && !UNITY_EDITOR
using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using LSDR.SDK.Audio;
using UnityEngine;
using UnityEngine.Networking;

namespace LSDR.Mobile
{
    // Resolve the same SongAsset instances the original journal and Lua libraries select.
    public static class LocalMusic
    {
        static readonly Dictionary<SongAsset, string> Songs = new Dictionary<SongAsset, string>();
        static readonly Dictionary<string, string> Menus = new Dictionary<string, string>();
        static string[] entries;
        static bool indexed;
        public static string Root => Application.persistentDataPath;
        static string Folder => Path.Combine(Root, Directory.Exists(Path.Combine(Root, "lsdr-music"))
            ? "lsdr-music" : "lsdr-music-old");

        public static bool Installed => Directory.Exists(Folder);

        static void ReadIndex()
        {
            if (entries != null) return;
            var index = Resources.Load<TextAsset>("MobileMusicIndex");
            entries = index ? index.text.Split(new[] { '\r', '\n' }, StringSplitOptions.RemoveEmptyEntries)
                : Array.Empty<string>();
            foreach (string line in entries)
            {
                string key = line.Substring(33);
                if (!key.Contains("/")) Menus[key] = line.Substring(0, 32);
            }
        }

        public static string AllowedFiles()
        {
            ReadIndex();
            return entries.Length == 655 ? string.Join(",", entries.Select(line => line.Substring(0, 32) + ".ogg")) : "";
        }

        public static string Menu(int day)
        {
            ReadIndex();
            string name = day <= 10 ? "NormalMusic" : day <= 20 ? "KanjiMusic" :
                          day <= 30 ? "DownerMusic" : "UpperMusic";
            return Menus.TryGetValue(name, out string id) ? id : null;
        }

        public static string Find(SongAsset song)
        {
            if (!song || !Installed) return null;
            if (!indexed)
            {
                ReadIndex();
                foreach (string line in entries)
                {
                    string path = line.Substring(33);
                    if (!path.Contains("/")) continue;
                    var asset = Resources.Load<SongAsset>(path);
                    if (asset) Songs[asset] = line.Substring(0, 32);
                }
                indexed = true;
            }
            return Songs.TryGetValue(song, out string id) ? id : null;
        }

        public static IEnumerator Load(string id, Action<AudioClip> receive)
        {
            if (string.IsNullOrEmpty(id)) yield break;
            string path = Path.Combine(Folder, id + ".ogg");
            if (!File.Exists(path)) yield break;
            using (var request = UnityWebRequestMultimedia.GetAudioClip(new Uri(path).AbsoluteUri, AudioType.OGGVORBIS))
            {
                ((DownloadHandlerAudioClip)request.downloadHandler).compressed = true;
                yield return request.SendWebRequest();
                if (request.result != UnityWebRequest.Result.Success)
                {
                    Debug.LogWarning("Local music could not be loaded: " + request.result);
                    yield break;
                }
                var clip = DownloadHandlerAudioClip.GetContent(request);
                if (clip) receive(clip);
            }
        }
    }
}
#endif
