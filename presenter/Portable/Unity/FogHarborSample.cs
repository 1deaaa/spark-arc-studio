using UnityEngine;

namespace SparkArc.Portable
{
    /// <summary>将 story.json 拖到剧情包字段，按需绑定场景中的灯。</summary>
    public sealed class FogHarborSample : MonoBehaviour
    {
        public TextAsset story;
        public Light tower;
        [System.Serializable] public sealed class Campaign
        {
            public SparkSession.Slot slot;
            public bool lit;
            public string notice;
        }
        private SparkSession _runtime;
        private Campaign _game;
        private bool _loaded;

        private void Start() => Restart();

        // 这里只替换内存存档。正式项目在自己的保存事务中提交同一份候选状态。
        private bool Commit(int expected, SparkSession.Slot next, SparkStory.Command[] commands)
        {
            if ((_game.slot?.version ?? 0) != expected) return false;
            var updated = new Campaign { slot = next, lit = _game.lit, notice = _game.notice };
            foreach (var command in commands)
            {
                var args = command.args;
                if (command.name == "light" && args.Length == 1 && args[0] == "main") updated.lit = true;
                else if (command.name == "notice" && args.Length == 1) updated.notice = args[0];
                else Debug.LogWarning("未绑定事件 " + command.name);
            }
            _game = updated;
            return true;
        }

        private void Restart()
        {
            _game = new Campaign();
            _runtime = new SparkSession(Commit);
            _loaded = story != null && _runtime.Start(story.text);
        }

        private void LateUpdate()
        {
            if (tower != null && tower.enabled != _game.lit) tower.enabled = _game.lit;
        }

        private void OnGUI()
        {
            float width = Mathf.Min(680, Screen.width - 32);
            GUILayout.BeginArea(new Rect((Screen.width - width) / 2, Screen.height * 0.2f,
                width, Screen.height * 0.78f), GUI.skin.box);
            if (_game.lit) GUILayout.Label("灯已点亮");
            if (!string.IsNullOrEmpty(_game.notice)) GUILayout.Label(_game.notice);
            if (_loaded)
                foreach (var item in _game.slot.story.counters) GUILayout.Label($"{item.key} × {item.value}");
            var line = _runtime.Current;
            if (!_loaded) GUILayout.Label("请指定有效的剧情包 story.json");
            else if (_runtime.Pending)
            {
                GUILayout.Label(_runtime.PendingScene);
                switch (_runtime.PendingReason)
                {
                    case "played": GUILayout.Label("这个任务已经完成，奖励不会重复发放。"); break;
                    case "blocked": GUILayout.Label("当前资源不足或尚未满足进入条件。"); break;
                    case "missing":
                        var item = _runtime.MissingCounter;
                        if (GUILayout.Button($"模拟提供  {item.key} × {item.value}"))
                        {
                            _runtime.Supply(item.key, item.value);
                        }
                        break;
                    case "event":
                        if (GUILayout.Button("模拟事件  " + _runtime.WaitingFor)) _runtime.Resume(_runtime.WaitingFor);
                        break;
                }
                if (GUILayout.Button("重新开始")) Restart();
            }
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
