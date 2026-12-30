#if UNITY_ANDROID && !UNITY_EDITOR
using System.Collections.Generic;
using LSDR.Entities.Player;
using LSDR.UI.Modal;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.InputSystem;
using UnityEngine.InputSystem.LowLevel;
using UnityEngine.SceneManagement;
using UnityEngine.UI;
using Touch = UnityEngine.InputSystem.EnhancedTouch.Touch;
using UnityEngine.InputSystem.EnhancedTouch;

namespace LSDR.Mobile
{
    // Feed the same actions read by movement, Lua and the pause listener.
    // Look is a distance, so it bypasses the stick's dead zone and rate curve.
    [DefaultExecutionOrder(-100)]
    public sealed class TouchControls : MonoBehaviour
    {
        enum Zone { None, Move, Look, Run, Toggle, Use, Behind, Pause, Profile, Up, Down, Left, Right }
        readonly Dictionary<int, Zone> fingers = new Dictionary<int, Zone>();
        readonly List<RaycastResult> hits = new List<RaycastResult>();
        readonly Rect[] boxes = new Rect[13];
        static readonly string[] Labels = { "", "", "", "Run", "Lock run", "Interact", "Behind",
            "Pause", "Profile", "Look up", "Down", "Strafe L", "Strafe R" };
        public static Vector2 Look { get; private set; }
        PlayerMovement player;
        Gamepad pad;
        Vector2 origin, motion;
        Rect safe;
        bool visible, fps, locked, sent;
        float unit;
        GUIStyle style;

        void OnEnable()
        {
            player = GetComponent<PlayerMovement>();
            EnhancedTouchSupport.Enable();
            pad = (Gamepad)InputSystem.AddDevice("Gamepad", "LSDRTouchPad");
            SceneManager.activeSceneChanged += Changed;
        }

        void OnDisable()
        {
            SceneManager.activeSceneChanged -= Changed;
            Clear();
            if (pad != null && pad.added) InputSystem.RemoveDevice(pad);
            EnhancedTouchSupport.Disable();
        }

        void Changed(Scene previous, Scene next) => Clear();
        void OnApplicationPause(bool paused) { if (paused) Clear(); }
        void OnApplicationFocus(bool focused) { if (!focused) Clear(); }

        void Clear()
        {
            fingers.Clear();
            Look = motion = Vector2.zero;
            visible = locked = false;
            if (sent && pad != null && pad.added) InputSystem.QueueStateEvent(pad, new GamepadState());
            sent = false;
        }

        void Layout()
        {
            safe = Screen.safeArea;
            unit = Mathf.Min(safe.height / 10f, safe.width / 19f);
            float l = safe.xMin + unit * .45f, r = safe.xMax - unit * 2.45f;
            float b = safe.yMin + unit * .55f, t = safe.yMax - unit * 1.45f;
            Rect Box(float x, float y) => new Rect(x, y, 2 * unit, unit);
            boxes[(int)Zone.Pause] = Box(r, t);
            boxes[(int)Zone.Profile] = Box(r - 2.2f * unit, t);
            boxes[(int)Zone.Run] = Box(l, b + 1.3f * unit);
            boxes[(int)Zone.Toggle] = Box(l, b);
            boxes[(int)Zone.Use] = Box(r, b + 1.3f * unit);
            boxes[(int)Zone.Behind] = Box(r, b);
            boxes[(int)Zone.Up] = Box(r, b + 3.9f * unit);
            boxes[(int)Zone.Down] = Box(r, b + 2.6f * unit);
            boxes[(int)Zone.Left] = Box(l + 2.2f * unit, b);
            boxes[(int)Zone.Right] = Box(l + 4.4f * unit, b);
        }

        int Count => fps ? (int)Zone.Up : boxes.Length;

        Zone Hit(Vector2 pos)
        {
            if (!safe.Contains(pos)) return Zone.None;
            if (EventSystem.current)
            {
                var pointer = new PointerEventData(EventSystem.current) { position = pos };
                EventSystem.current.RaycastAll(pointer, hits);
                foreach (var hit in hits)
                    if (hit.module is GraphicRaycaster &&
                        (ExecuteEvents.GetEventHandler<IPointerClickHandler>(hit.gameObject) ||
                         ExecuteEvents.GetEventHandler<IDragHandler>(hit.gameObject) ||
                         ExecuteEvents.GetEventHandler<IPointerDownHandler>(hit.gameObject))) return Zone.None;
            }
            for (int i = 3; i < Count; i++) if (boxes[i].Contains(pos)) return (Zone)i;
            Zone zone = pos.x < safe.center.x ? Zone.Move : Zone.Look;
            return fingers.ContainsValue(zone) ? Zone.None : zone;
        }

        void Update()
        {
            Look = Vector2.zero;
            if (!Application.isFocused || !player.isActiveAndEnabled || !player.DreamSystem.InDream ||
                !player.Settings.CanControlPlayer || !player.Settings.CanMouseLook || Time.timeScale <= 0 ||
                UIModalController.Open || MobileDiagnostics.Open || player.ControlScheme.LastUsedGamepad)
            {
                Clear();
                return;
            }
            if (safe != Screen.safeArea || fps != player.ControlScheme.Current.FpsControls || unit <= 0)
            {
                Clear();
                fps = player.ControlScheme.Current.FpsControls;
                Layout();
            }
            if (unit <= 0) return;
            visible = true;
            GamepadState state = new GamepadState();
            motion = Vector2.zero;
            bool run = false;
            foreach (var touch in Touch.activeTouches)
            {
                int id = touch.touchId;
                if (touch.phase == UnityEngine.InputSystem.TouchPhase.Began)
                {
                    var zone = Hit(touch.screenPosition);
                    fingers[id] = zone;
                    if (zone == Zone.Move) origin = touch.screenPosition;
                    if (zone == Zone.Toggle) locked = !locked;
                }
                if (touch.ended)
                {
                    fingers.Remove(id);
                    if (touch.phase == UnityEngine.InputSystem.TouchPhase.Canceled) locked = false;
                    continue;
                }
                if (!fingers.TryGetValue(id, out Zone held)) continue;
                switch (held)
                {
                    case Zone.Move:
                        motion = Vector2.ClampMagnitude((touch.screenPosition - origin) / unit, 1);
                        break;
                    case Zone.Look: Look = touch.delta / safe.height; break;
                    case Zone.Run: run = true; break;
                    case Zone.Use: state = state.WithButton(GamepadButton.East); break;
                    case Zone.Pause: state = state.WithButton(GamepadButton.Start); break;
                    case Zone.Behind: state = state.WithButton(GamepadButton.LeftShoulder); break;
                    case Zone.Profile: state = state.WithButton(GamepadButton.Select); break;
                    case Zone.Up: state = state.WithButton(GamepadButton.North); break;
                    case Zone.Down: state = state.WithButton(GamepadButton.West); break;
                    case Zone.Left: state.leftTrigger = 1; break;
                    case Zone.Right: state.rightTrigger = 1; break;
                }
            }
            if (fps) state.leftStick = motion;
            else
            {
                state = state.WithButton(GamepadButton.DpadUp, motion.y > .35f)
                    .WithButton(GamepadButton.DpadDown, motion.y < -.35f)
                    .WithButton(GamepadButton.DpadLeft, motion.x < -.35f || Look.x < -.001f)
                    .WithButton(GamepadButton.DpadRight, motion.x > .35f || Look.x > .001f);
            }
            if (run || locked) state = state.WithButton(fps ? GamepadButton.LeftStick : GamepadButton.South);
            bool active = locked || fingers.Count > 0;
            if (active || sent) InputSystem.QueueStateEvent(pad, state);
            sent = active;
        }

        void OnGUI()
        {
            if (!visible || Event.current.type != EventType.Repaint) return;
            style ??= new GUIStyle(GUI.skin.box) { alignment = TextAnchor.MiddleCenter };
            style.fontSize = Mathf.RoundToInt(unit * .34f);
            void Draw(Rect rect, string label)
            {
                rect.y = Screen.height - rect.yMax;
                GUI.Box(rect, label, style);
            }
            for (int i = 3; i < Count; i++)
                Draw(boxes[i], locked && i == (int)Zone.Toggle ? "Unlock" : Labels[i]);
            if (!fingers.ContainsValue(Zone.Move)) return;
            Draw(new Rect(origin - Vector2.one * unit, Vector2.one * (2 * unit)), "");
            Draw(new Rect(origin + motion * unit - Vector2.one * (.4f * unit), Vector2.one * (.8f * unit)), "+");
        }
    }
}
#endif
