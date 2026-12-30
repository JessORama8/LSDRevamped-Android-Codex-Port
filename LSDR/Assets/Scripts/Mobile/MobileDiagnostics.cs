using UnityEngine;

namespace LSDR.Mobile
{
    public sealed class MobileDiagnostics : MonoBehaviour
    {
        public static bool Open { get; private set; }
        static string stage = "Before first scene";
        public static void Stage(string name) => stage = name;

#if UNITY_ANDROID && DEVELOPMENT_BUILD && !UNITY_EDITOR
        const string Key = "lsdr.lastFailure";
        string failure, previous, pageSize = "unknown";
        int taps;
        float deadline;
        Rect copy, close;
        GUIStyle style;

        [System.Runtime.InteropServices.DllImport("libc")]
        static extern int getpagesize();

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.BeforeSceneLoad)]
        static void StartDiagnostics()
        {
            var obj = new GameObject("Android diagnostics", typeof(MobileDiagnostics));
            DontDestroyOnLoad(obj);
        }

        void Awake()
        {
            previous = PlayerPrefs.GetString(Key, "None");
            Application.logMessageReceived += Capture;
            try { pageSize = getpagesize().ToString(); }
            catch (System.Exception) { pageSize = "unavailable"; }
        }

        void OnDestroy() => Application.logMessageReceived -= Capture;

        void Capture(string message, string stack, LogType type)
        {
            if (failure != null || (type != LogType.Exception && type != LogType.Error && type != LogType.Assert)) return;
            failure = stage;
            // Omit log values and source paths. Keep exception class and method names only.
            string kind = System.Text.RegularExpressions.Regex.Match(message, @"^[\w.]+Exception\b").Value;
            failure += " / " + (kind.Length > 0 ? kind : type.ToString());
            int lines = 0;
            foreach (string line in stack.Split('\n'))
            {
                string method = System.Text.RegularExpressions.Regex.Match(line, @"^\s*([\w.+<>:]+)\s*\(").Groups[1].Value;
                if (method.Length == 0 || method.Length > 100) continue;
                failure += "\n" + method;
                if (++lines == 4) break;
            }
            PlayerPrefs.SetString(Key, failure);
            PlayerPrefs.Save();
        }

        string Report() => $"LSDR {Application.version} / {Application.buildGUID}\n" +
            $"{stage} / {UnityEngine.SceneManagement.SceneManager.GetActiveScene().name}\n" +
            $"{SystemInfo.graphicsDeviceType} / page bytes {pageSize}\n" +
            $"First: {failure ?? "None"}\nLast recorded: {previous}";

        void Update()
        {
            var touch = UnityEngine.InputSystem.Touchscreen.current?.primaryTouch;
            if (touch == null || !touch.press.wasPressedThisFrame) return;
            Vector2 point = touch.position.ReadValue();
            var safe = Screen.safeArea;
            if (Open)
            {
                point.y = Screen.height - point.y;
                if (copy.Contains(point)) GUIUtility.systemCopyBuffer = Report();
                if (close.Contains(point)) Open = false;
                return;
            }
            if (point.x > safe.xMin + safe.height * .15f || point.y < safe.yMax - safe.height * .15f) return;
            if (Time.unscaledTime > deadline) taps = 0;
            deadline = Time.unscaledTime + .6f;
            if (++taps == 3) { taps = 0; Open = true; }
        }

        void OnGUI()
        {
            if (!Open) return;
            GUI.depth = -1000;
            Rect area = Screen.safeArea;
            area.y = Screen.height - area.yMax;
            float u = area.height / 22;
            style ??= new GUIStyle(GUI.skin.label) { wordWrap = true };
            style.fontSize = (int)(u * .76f);
            GUI.Box(area, "");
            GUI.Label(new Rect(area.x + u, area.y + u, area.width - 2*u, area.height - 4*u), Report(), style);
            copy = new Rect(area.x + u, area.yMax - 3*u, 6*u, 2*u);
            close = new Rect(area.xMax - 7*u, copy.y, copy.width, copy.height);
            GUI.Box(copy, ""); GUI.Label(copy, " Copy", style);
            GUI.Box(close, ""); GUI.Label(close, " Close", style);
        }
#endif
    }
}
