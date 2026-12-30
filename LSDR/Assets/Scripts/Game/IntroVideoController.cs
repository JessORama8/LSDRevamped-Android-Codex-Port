using System;
using LSDR.SDK.Data;
using LSDR.SDK.DreamControl;
using LSDR.SDK.Util;
using LSDR.SDK.Visual;
using LSDR.UI.Title;
using Torii.UI;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.SceneManagement;
using UnityEngine.Video;

namespace LSDR.Game
{
    [RequireComponent(typeof(VideoPlayer))]
    public class IntroVideoController : MonoBehaviour
    {
        public VideoClip[] IntroVideos;

        protected VideoPlayer _videoPlayer;
        protected bool _over = false;

        public void Awake()
        {
            _videoPlayer = GetComponent<VideoPlayer>();
        }

        public void Start()
        {
            ToriiFader.Instance.FadeOut(0.1f);

            _videoPlayer.errorReceived += videoError;
            if (IntroVideos == null || IntroVideos.Length == 0) { endIntro(_videoPlayer); return; }
            var randomVideo = RandUtil.RandomArrayElement(IntroVideos);
            if (!randomVideo) { endIntro(_videoPlayer); return; }
            _videoPlayer.clip = randomVideo;
            _deadline = Time.unscaledTime + 12;
            _videoPlayer.loopPointReached += endIntro;
            _videoPlayer.Play();
        }

        private float _deadline;
        private void videoError(VideoPlayer player, string message)
        {
            Debug.LogWarning(message);
            endIntro(player);
        }

        public void Update()
        {
            bool skipInputPressed = Gamepad.current != null && (Gamepad.current.buttonSouth.wasPressedThisFrame ||
                                                                Gamepad.current.startButton.wasPressedThisFrame);
            bool skipKeyPressed = Keyboard.current != null && Keyboard.current.anyKey.wasPressedThisFrame;
            bool tap = Touchscreen.current?.primaryTouch.press.wasPressedThisFrame == true;
            if (_videoPlayer.isPlaying) _deadline = Time.unscaledTime + 12;
            if (!_over && (tap || skipInputPressed || skipKeyPressed || Time.unscaledTime > _deadline))
            {
                endIntro(_videoPlayer);
            }
        }

        protected void endIntro(VideoPlayer player)
        {
            if (_over) return;
            _over = true;
            player.errorReceived -= videoError;
            player.loopPointReached -= endIntro;
            player.Pause();
            ToriiFader.Instance.FadeIn(Color.black, 1f, () =>
            {
                SceneManager.LoadScene("titlescreen");
            });
        }
    }
}
