using System;
using System.Collections.Generic;
using UnityEngine;

namespace SparkArc.Portable
{
    // 独立样例的阅读排版。只记录本页可点击的操作，剧情推进与结算仍归 SparkSession。
    internal sealed class SampleReader
    {
        private sealed class Row
        {
            public GUIStyle style;
            public GUIContent content;
            public Rect rect;
            public Action select;
            public int number;
        }

        private readonly List<Row> _rows = new List<Row>();
        private readonly List<Row> _buttons = new List<Row>();
        private readonly GUIStyle _meta = Text(16, new Color(.64f, .79f, .96f));
        private readonly GUIStyle _line = Text(23, new Color(.94f, .96f, 1));
        private readonly GUIStyle _answer = Text(19, new Color(.86f, .92f, 1));
        private readonly GUIStyle _hint = Text(14, new Color(.65f, .72f, .82f));
        private readonly Texture2D _wash = MakeWash();
        private int _focus;
        private float _width, _height;
        private Vector2 _scroll;
        private bool _dirty = true;

        private static GUIStyle Text(int size, Color color)
        {
            var style = new GUIStyle(GUI.skin.label) {
                wordWrap = true, richText = false, fontSize = size,
                alignment = TextAnchor.MiddleLeft, padding = new RectOffset(0, 0, 0, 0)
            };
            style.normal.textColor = color;
            return style;
        }

        // 一次绘制出带纸纹的淡墨边缘，切换台词时重复使用。
        private static Texture2D MakeWash()
        {
            const int w = 384, h = 64;
            var texture = new Texture2D(w, h, TextureFormat.RGBA32, false);
            var pixels = new Color32[w*h];
            var random = new System.Random(31);
            for (int x = 0; x < w; x++)
            {
                float u = x / (float)w;
                float top = 2 + 6 * Mathf.PerlinNoise(u * 8, 3);
                float bottom = 2 + 5 * Mathf.PerlinNoise(u * 6, 7);
                for (int y = 0; y < h; y++)
                {
                    float edge = Mathf.Min(y - bottom, h - y - top);
                    float grain = (float)random.NextDouble();
                    float ink = Mathf.Clamp01((edge + grain * 2) / 4) *
                        Mathf.Clamp01(Mathf.Min(x, w-x) / 10f) * (.58f + .25f * grain + .15f * Mathf.Cos(5*u));
                    pixels[y*w+x] = new Color(.42f, .64f, .93f, ink);
                }
            }
            texture.SetPixels32(pixels);
            texture.Apply(false, true);
            texture.wrapMode = TextureWrapMode.Clamp;
            return texture;
        }

        public void Dispose() => UnityEngine.Object.Destroy(_wash);

        public void Invalidate()
        {
            _dirty = true;
            _focus = 0;
            _scroll = Vector2.zero;
        }

        public void Note(string text) => Add(_meta, text, null);
        public void Say(string text) => Add(_line, text, null);
        public void Button(string text, Action action) => Add(_answer, text, action);

        private void Add(GUIStyle style, string text, Action select)
        {
            if (select == null && string.IsNullOrEmpty(text)) return;
            var content = new GUIContent(text);
            float indent = select == null ? 8 : 44;
            float width = Mathf.Max(1, _width - indent - 14);
            float height = Mathf.Ceil(style.CalcHeight(content, width));
            if (select != null) height = Mathf.Max(52, height + 28);
            var row = new Row {
                content = content, style = style, rect = new Rect(indent, _height, width, height),
                select = select, number = _buttons.Count
            };
            _rows.Add(row);
            if (select != null) _buttons.Add(row);
            _height += height + (select != null ? 3 : style == _line ? 24 : 10);
        }

        public void Draw(Action<SampleReader> compose)
        {
            float width = Mathf.Min(720, Mathf.Max(90, Screen.width - 32));
            float hintHeight = Screen.height > 250 ? 36 : 0;
            float space = Mathf.Max(48, Screen.height - hintHeight - 36);
            if (_dirty || _width != width - 22)
            {
                _rows.Clear();
                _buttons.Clear();
                _width = width - 22;
                _height = 0;
                compose(this);
                _dirty = false;
            }

            float left = (Screen.width - width) / 2;
            float top = 18 + Mathf.Max(0, space - _height) * .44f;
            float height = Mathf.Min(_height, space);
            var area = new Rect(left, top, width, height);
            var action = Keyboard(height);
            _scroll = GUI.BeginScrollView(area, _scroll, new Rect(0, 0, _width, _height));
            foreach (var row in _rows)
            {
                var rect = row.rect;
                // 滚动时保持控件编号稳定，裁剪交给滚动视图。
                if (row.select != null)
                {
                    var hit = new Rect(0, rect.y, _width, rect.height);
                    bool hover = hit.Contains(Event.current.mousePosition);
                    var old = GUI.color;
                    GUI.color = new Color(1, 1, 1, hover ? .52f : row.number == _focus ? .38f : .15f);
                    GUI.DrawTexture(hit, _wash);
                    GUI.color = old;
                    GUI.Label(new Rect(12, rect.y, 32, rect.height), row.number == _focus ? "›" : "·", _line);
                    if (GUI.Button(hit, GUIContent.none, GUIStyle.none)) action = row.select;
                }
                GUI.Label(rect, row.content, row.style);
            }
            GUI.EndScrollView();
            if (hintHeight > 0)
                GUI.Label(new Rect(left + 8, Screen.height - hintHeight, _width, hintHeight),
                    "↑ ↓  选择     Enter  确认     PgUp / PgDn  翻页", _hint);
            if (action != null)
            {
                Invalidate();
                action();
            }
        }

        private Action Keyboard(float height)
        {
            var e = Event.current;
            if (e.type != EventType.KeyUp || _buttons.Count == 0 || e.control || e.alt || e.command) return null;
            Action chosen = null;
            switch (e.keyCode)
            {
                case KeyCode.DownArrow:
                case KeyCode.UpArrow:
                    _focus = Mathf.Clamp(_focus + (e.keyCode == KeyCode.DownArrow ? 1 : -1), 0, _buttons.Count-1);
                    var rect = _buttons[_focus].rect;
                    if (rect.y < _scroll.y || rect.height >= height) _scroll.y = rect.y;
                    else if (rect.yMax > _scroll.y + height) _scroll.y = rect.yMax - height;
                    break;
                case KeyCode.PageDown:
                case KeyCode.PageUp:
                    _scroll.y += (e.keyCode == KeyCode.PageDown ? 1 : -1) * height * .8f;
                    break;
                case KeyCode.Return:
                case KeyCode.KeypadEnter:
                case KeyCode.Space:
                    var button = _buttons[_focus];
                    if (button.rect.y >= _scroll.y + height || button.rect.yMax <= _scroll.y)
                        _scroll.y = button.rect.y;
                    else chosen = button.select;
                    break;
                default: return null;
            }
            _scroll.y = Mathf.Clamp(_scroll.y, 0, Mathf.Max(0, _height - height));
            e.Use();
            return chosen;
        }
    }
}
