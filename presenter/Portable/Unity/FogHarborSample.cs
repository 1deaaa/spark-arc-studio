using UnityEngine;

namespace SparkArc.Portable
{
    /// <summary>将 story.json 拖到剧情包字段，按需绑定场景中的灯。</summary>
    public sealed class FogHarborSample : MonoBehaviour
    {
        public TextAsset story;
        public Light tower;
        private readonly SparkStory _runtime = new SparkStory();
        private bool _lit;
        private bool _loaded;

        private void Start()
        {
            _runtime.OnAction += (action, args) =>
            {
                if (action == "light" && args.Length == 1 && args[0] == "main") SetLight(true);
                else Debug.LogWarning("未绑定事件 " + action);
            };
            Restart();
        }

        private void Restart()
        {
            SetLight(false);
            _loaded = story != null && _runtime.OpenPackage(story.text);
        }

        private void SetLight(bool lit)
        {
            _lit = lit;
            if (tower != null) tower.enabled = lit;
        }

        private void OnGUI()
        {
            float width = Mathf.Min(680, Screen.width - 32);
            GUILayout.BeginArea(new Rect((Screen.width - width) / 2, Screen.height * 0.2f,
                width, Screen.height * 0.78f), GUI.skin.box);
            GUILayout.Label(_lit ? "雾港来信  /  灯塔已点亮" : "雾港来信  /  灯塔未亮");
            var line = _runtime.Current;
            if (!_loaded) GUILayout.Label("请指定有效的剧情包 story.json");
            else if (line == null)
            {
                if (GUILayout.Button("重新开始")) Restart();
            }
            else
            {
                GUILayout.Label(line.scene + "  ·  " + line.speaker);
                GUILayout.Label(line.text);
                if (line.choices.Length == 0 && GUILayout.Button("继续")) _runtime.Advance();
                for (var i = 0; i < line.choices.Length; i++)
                    if (GUILayout.Button(line.choices[i].label)) _runtime.Advance(i);
            }
            GUILayout.EndArea();
        }
    }
}
