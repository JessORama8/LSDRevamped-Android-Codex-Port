using System;
using LSDR.Game;
using UnityEngine;

namespace LSDR.UI.Title
{
    public class UIMainMenuMusic : MonoBehaviour
    {
        public AudioSource source;
        public AudioClip NormalMusic;
        public AudioClip KanjiMusic;
        public AudioClip DownerMusic;
        public AudioClip UpperMusic;
        public GameSaveSystem GameSave;

        public void Start()
        {
#if UNITY_ANDROID && !UNITY_EDITOR
            gameObject.AddComponent<Mobile.LocalMusicImport>();
#endif
            PlayMusic();
        }

        public void PlayMusic()
        {
#if UNITY_ANDROID && !UNITY_EDITOR
            StopAllCoroutines();
            if (localClip)
            {
                source.Stop();
                source.clip = null;
                Destroy(localClip);
            }
#endif
            int dayNumMod = GameSave.CurrentJournalSave.DayNumber % 41;
            if (dayNumMod <= 10)
                source.clip = NormalMusic;
            else if (dayNumMod <= 20)
                source.clip = KanjiMusic;
            else if (dayNumMod <= 30)
                source.clip = DownerMusic;
            else if (dayNumMod <= 40) source.clip = UpperMusic;

#if UNITY_ANDROID && !UNITY_EDITOR
            if (!source.clip && Mobile.LocalMusic.Installed)
            {
                StartCoroutine(Mobile.LocalMusic.Load(Mobile.LocalMusic.Menu(dayNumMod), clip =>
                {
                    localClip = clip;
                    source.clip = clip;
                    source.loop = true;
                    source.Play();
                }));
                return;
            }
#endif
            if (!source.clip) return;
            source.loop = true;
            source.Play();
        }
#if UNITY_ANDROID && !UNITY_EDITOR
        AudioClip localClip;
        void OnDestroy() { if (localClip) Destroy(localClip); }
#endif
    }
}
