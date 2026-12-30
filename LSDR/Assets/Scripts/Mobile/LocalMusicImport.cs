#if UNITY_ANDROID && !UNITY_EDITOR
using System;
using LSDR.UI.Title;
using UnityEngine;
using UnityEngine.UI;

namespace LSDR.Mobile
{
    // Exists only on the title screen. Android handles the single-document permission.
    public sealed class LocalMusicImport : MonoBehaviour
    {
        const string Picker = "com.jess.lsdrmobile.MusicPicker";
        UIMainMenuMusic music;
        Text label;
        RectTransform panel;
        GameObject overlay;
        AndroidJavaClass bridge;
        float nextPoll;
        Rect lastSafe;
        string idle;
        float until;

        void Start()
        {
            music = GetComponent<UIMainMenuMusic>();
            overlay = new GameObject("Local music import", typeof(Canvas), typeof(GraphicRaycaster));
            var canvas = overlay.GetComponent<Canvas>();
            canvas.renderMode = RenderMode.ScreenSpaceOverlay;
            canvas.sortingOrder = 28000;
            var action = new GameObject("Import music", typeof(RectTransform), typeof(Image), typeof(Button));
            panel = action.GetComponent<RectTransform>();
            panel.SetParent(overlay.transform, false);
            panel.anchorMin = panel.anchorMax = panel.pivot = Vector2.zero;
            action.GetComponent<Image>().color = new Color(.04f, .03f, .09f, .87f);
            var button = action.GetComponent<Button>();
            button.targetGraphic = action.GetComponent<Image>();
            button.onClick.AddListener(Choose);
            var caption = new GameObject("Label", typeof(RectTransform), typeof(Text));
            label = caption.GetComponent<Text>();
            label.rectTransform.SetParent(panel, false);
            label.rectTransform.anchorMin = Vector2.zero;
            label.rectTransform.anchorMax = Vector2.one;
            label.rectTransform.offsetMin = new Vector2(7, 1);
            label.rectTransform.offsetMax = new Vector2(-7, -1);
            label.font = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
            label.alignment = TextAnchor.MiddleCenter;
            label.resizeTextForBestFit = true;
            label.resizeTextMinSize = 10;
            label.raycastTarget = false;
            idle = LocalMusic.Installed ? "Replace music" : "Import music";
            label.text = idle;
            Layout();
        }

        void Layout()
        {
            lastSafe = Screen.safeArea;
            float h = lastSafe.height * .083f;
            panel.anchoredPosition = lastSafe.min + Vector2.one * h * .22f;
            panel.sizeDelta = new Vector2(h * 3.9f, h);
            label.resizeTextMaxSize = Mathf.Max(12, Mathf.RoundToInt(h * .4f));
        }

        void Choose()
        {
            if (bridge != null) return;
            string allow = LocalMusic.AllowedFiles();
            if (allow.Length == 0) { Finish("Music index missing"); return; }
            try
            {
                using (var unity = new AndroidJavaClass("com.unity3d.player.UnityPlayer"))
                using (var activity = unity.GetStatic<AndroidJavaObject>("currentActivity"))
                {
                    bridge = new AndroidJavaClass(Picker);
                    bridge.CallStatic("open", activity, LocalMusic.Root, allow);
                }
                label.text = "Choose music ZIP";
            }
            catch (AndroidJavaException) { Finish("File picker unavailable"); }
        }

        void Update()
        {
            if (Screen.safeArea != lastSafe) Layout();
            if (bridge == null)
            {
                if (until > 0 && Time.unscaledTime >= until) { until = 0; label.text = idle; }
                return;
            }
            if (Time.unscaledTime < nextPoll) return;
            nextPoll = Time.unscaledTime + .25f;
            string state;
            try { state = bridge.CallStatic<string>("status"); }
            catch (AndroidJavaException) { Finish("Could not read import status"); return; }
            if (state.StartsWith("busy"))
            {
                if (state.Length > 4) label.text = "Importing" + state.Substring(4);
                return;
            }
            if (state == "ok")
            {
                idle = "Replace music";
                Finish("655 clips imported");
                music.PlayMusic();
            }
            else Finish(state);
        }

        void Finish(string message)
        {
            bridge?.Dispose();
            bridge = null;
            label.text = message;
            until = Time.unscaledTime + 6f;
        }

        void OnDisable() { if (overlay) overlay.SetActive(false); }
        void OnEnable() { if (overlay) overlay.SetActive(true); }
        void OnDestroy() { bridge?.Dispose(); if (overlay) Destroy(overlay); }
    }
}
#endif
