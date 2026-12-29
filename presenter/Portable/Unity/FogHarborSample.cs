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
        private SampleReader _reader;
        private SampleBookmarks _bookmarks;
        private bool _showBookmarks;
        private string _message;
        private SparkSession _runtime;
        private Campaign _game;
        private bool _loaded;
        [System.Serializable] private sealed class CaptionLine { public int at; public string text; }
        [System.Serializable] private sealed class Captions
        {
            public string format, revision, language;
            public CaptionLine[] lines;
        }
        private readonly System.Collections.Generic.Dictionary<int, string> _captions = new();
        private bool _original;
        private string _captionLanguage;

        // 字幕只影响阅读层。无字幕、错版和损坏均回到游戏包原文。
        private void LoadCaptions()
        {
            _captions.Clear();
            _original = false;
            var file = Resources.Load<TextAsset>("captions");
            if (file == null) return;
            try
            {
                var data = JsonUtility.FromJson<Captions>(file.text);
                if (data == null || data.format != "sparkarc.captions.v1" || data.revision != _game.slot.story.revision ||
                    string.IsNullOrWhiteSpace(data.language) || data.lines == null || data.lines.Length > 1536) return;
                foreach (var row in data.lines)
                {
                    if (row == null || row.at < 0 || string.IsNullOrWhiteSpace(row.text) || _captions.ContainsKey(row.at))
                    {
                        _captions.Clear();
                        return;
                    }
                    _captions.Add(row.at, row.text);
                }
                _captionLanguage = data.language;
            }
            catch (System.ArgumentException) { _captions.Clear(); }
        }

        private AudioSource _voice;
        private SparkSession.Slot _heard;

        // 只跟随提交成功的会话。声音不参与剧情推进，也不写进书签。
        private void SyncVoice()
        {
            var slot = _loaded && _runtime.Current != null ? _game.slot : null;
            if (ReferenceEquals(slot, _heard)) return;
            StopVoice();
            _heard = slot;
            if (slot == null) return;
            var revision = slot.story.revision;
            if (revision == null || !System.Text.RegularExpressions.Regex.IsMatch(revision, @"\A[0-9a-f]{64}\z")) return;
            var clip = Resources.Load<AudioClip>($"voices/{revision}/{slot.story.at}");
            if (clip == null) return;
            if (_voice == null)
            {
                _voice = gameObject.AddComponent<AudioSource>();
                _voice.playOnAwake = false;
                _voice.spatialBlend = 0;
            }
            _voice.clip = clip;
            _voice.Play();
        }

        private void StopVoice()
        {
            _heard = null;
            if (_voice == null) return;
            _voice.Stop();
            _voice.clip = null;
        }

        private void OnDisable() => StopVoice();
        private SparkSession.EventWait _scheduled;

        // 模拟过场播放完毕。回调使用当前会话，即使玩家中途重开也不会推进新局。
        private System.Collections.IEnumerator NotifyLater(SparkSession.EventWait wait, string signal)
        {
            yield return new WaitForSecondsRealtime(2);
            if (_scheduled == wait) _scheduled = null;
            if (_runtime.ResumeWait(wait, signal)) _reader?.Invalidate();
        }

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
            _message = null;
            _game = updated;
            return true;
        }

        private void Restart()
        {
            _scheduled = null;
            _showBookmarks = false;
            _game = new Campaign();
            _runtime = new SparkSession(Commit);
            _loaded = story != null && _runtime.Start(story.text);
            if (_loaded)
            {
                _bookmarks = new SampleBookmarks(story.text, Application.persistentDataPath);
                LoadCaptions();
            }
        }

        private void Remember()
        {
            _message = _bookmarks.Save(_game) ? "已在本机留下书签。" : "书签写入失败，先前的进度仍保留。";
            _showBookmarks = false;
        }

        private void ResumeBookmark()
        {
            _message = _bookmarks.Latest(Commit, out var game, out var session);
            _showBookmarks = false;
            if (session == null) return;
            _scheduled = null;
            _game = game;
            _runtime = session;
        }

        private void LateUpdate()
        {
            SyncVoice();
            if (tower != null && tower.enabled != _game.lit) tower.enabled = _game.lit;
        }

        private void OnDestroy() => _reader?.Dispose();

        private void OnGUI()
        {
            if (_game == null) return;
            if (_reader == null) _reader = new SampleReader();
            _reader.Draw(Compose);
        }

        private void Compose(SampleReader page)
        {
            if (!_loaded)
            {
                page.Say("请指定有效的剧情包 story.json");
                return;
            }
            if (_showBookmarks)
            {
                page.Note("本机书签  ·  " + (_runtime.Pending ? _runtime.PendingScene : _runtime.Current?.scene ?? "尾声"));
                page.Say("回到书签会放弃当前进度。想保留这条路线，可以先留下书签。");
                page.Button("留下书签", Remember);
                page.Button("回到书签", ResumeBookmark);
                page.Button("返回故事", () => _showBookmarks = false);
                return;
            }
            page.Note(_message);
            if (_game.lit) page.Note("灯已点亮");
            page.Note(_game.notice);
            foreach (var item in _game.slot.story.counters) page.Note($"{item.key} × {item.value}");

            var line = _runtime.Current;
            if (_runtime.Pending)
            {
                page.Note(_runtime.PendingScene);
                switch (_runtime.PendingReason)
                {
                    case "played": page.Say("这个任务已经完成，奖励不会重复发放。"); break;
                    case "blocked": page.Say("当前资源不足或尚未满足进入条件。"); break;
                    case "missing":
                        var item = _runtime.MissingCounter;
                        page.Button($"模拟提供  {item.key} × {item.value}", () => _runtime.Supply(item.key, item.value));
                        break;
                    case "event":
                        var wait = _runtime.CaptureWait();
                        var signal = _runtime.WaitingFor;
                        page.Button("模拟事件  " + signal, () => _runtime.ResumeWait(wait, signal));
                        if (_scheduled == wait) page.Note("等待通知中，可以试试重新开始。");
                        else page.Button("两秒后通知", () => {
                            _scheduled = wait;
                            StartCoroutine(NotifyLater(wait, signal));
                        });
                        break;
                }
                page.Button("重新开始", Restart);
            }
            else if (line == null)
            {
                page.Say("故事在这里落幕。");
                page.Button("重新开始", Restart);
            }
            else
            {
                page.Note(line.scene + "  ·  " + line.speaker);
                bool translated = _captions.TryGetValue(_game.slot.story.at, out var caption);
                page.Say(translated && !_original ? caption : line.text);
                if (line.choices.Length == 0) page.Button("继续", () => _runtime.Advance());
                for (var i = 0; i < line.choices.Length; i++)
                {
                    int choice = i;
                    page.Button(line.choices[i].label, () => _runtime.Advance(choice));
                }
                if (translated) page.Button(_original ? "查看字幕 · " + _captionLanguage : "查看原文",
                    () => _original = !_original);
            }
            page.Button("本机书签", () => _showBookmarks = true);
        }
    }
}
