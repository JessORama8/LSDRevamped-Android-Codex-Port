using System;
using LSDR.SDK.Data;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.Video;

namespace LSDR.SDK.DreamControl
{
    [RequireComponent(typeof(VideoPlayer))]
    public class VideoSpecialDayControl : MonoBehaviour
    {
        protected VideoPlayer _videoPlayer;
        protected bool _over = true;
        protected Action _onFinished;

        public void Awake()
        {
            _videoPlayer = GetComponent<VideoPlayer>();
            _videoPlayer.loopPointReached += endVideoDay;
            _videoPlayer.errorReceived += (player, error) =>
            {
                Debug.LogWarning(error);
                endVideoDay(player);
            };
        }

        public void BeginVideoClip(VideoClip clip, Action onFinished = null)
        {
            _onFinished = onFinished;
            _over = false;
            _videoPlayer.clip = clip;
            _videoPlayer.Play();
        }

        public void BeginVideoDay(VideoSpecialDay day)
        {
            _over = false;
            _onFinished = null;
            _videoPlayer.clip = day.VideoClip;
            _videoPlayer.Play();
        }

        public void Update()
        {
            bool skipInputPressed = Gamepad.current != null && (Gamepad.current.buttonSouth.wasPressedThisFrame ||
                                                                Gamepad.current.startButton.wasPressedThisFrame);
            bool skipKeyPressed = Keyboard.current != null && Keyboard.current.anyKey.wasPressedThisFrame;
            bool tap = Touchscreen.current?.primaryTouch.press.wasPressedThisFrame == true;
            if (!_over && (tap || skipInputPressed || skipKeyPressed))
            {
                endVideoDay(_videoPlayer);
            }
        }

        protected void endVideoDay(VideoPlayer player)
        {
            if (_over) return;
            _over = true;
            if (_onFinished != null)
            {
                player.Pause();
                _onFinished();
                return;
            }

            DreamControlManager.Managed.VideoFinished();
            DreamControlManager.Managed.EndDream();
            player.Pause();
        }
    }
}
