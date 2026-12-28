using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using UnityEditor;
using UnityEngine;

namespace SparkArc.Portable
{
    public static class FogHarborVerification
    {
        [Serializable] private sealed class Routes { public Route[] routes; }
        [Serializable] private sealed class Route
        {
            public string id;
            public string ending;
            public string stop, stop_scene;
            public SparkStory.Counter[] initial;
            public string[] choices;
            public SparkStory.Command[] actions;
            public string[] marks;
            public string[] events;
            public SparkStory.Counter[] counters;
        }

        [Serializable] private sealed class Checkpoints
        {
            public string inputs;
            public int writer;
            public string[] slots;
        }

        [MenuItem("SparkArc/Verify Fog Harbor")]
        public static void Run() => Verify(false, false);
        public static void SaveRoutes() => Verify(true, false);
        public static void RestoreRoutes() => Verify(false, true);

        private static string Digest(string text)
        {
            using (var hash = SHA256.Create())
                return BitConverter.ToString(hash.ComputeHash(Encoding.UTF8.GetBytes(text))).Replace("-", "").ToLowerInvariant();
        }

        private static void Verify(bool save, bool restore)
        {
            var source = File.ReadAllText(Path.Combine(Application.dataPath, "story.json"));
            var inputs = File.ReadAllText(Path.Combine(Application.dataPath, "routes.json"));
            var routes = JsonUtility.FromJson<Routes>("{\"routes\":" + inputs + "}").routes;
            if (routes == null || routes.Length == 0) throw new InvalidDataException("没有测试路线");
            string fingerprints = Digest(source) + " " + Digest(inputs);
            string path = Path.Combine(Path.GetDirectoryName(Application.dataPath), ".sparkarc-replay.json");
            int pid = System.Diagnostics.Process.GetCurrentProcess().Id;
            string raw = restore ? File.ReadAllText(path) : "";
            var book = restore ? JsonUtility.FromJson<Checkpoints>(raw) :
                new Checkpoints { inputs = fingerprints, writer = pid, slots = new string[routes.Length] };
            if (book == null || book.inputs != fingerprints || book.slots?.Length != routes.Length ||
                (restore && (book.writer <= 0 || book.writer == pid || book.slots.Any(string.IsNullOrEmpty))))
                throw new InvalidDataException("试演存档与当前输入不符，或未重开引擎");
            var ids = new HashSet<string>();
            foreach (var route in routes)
            {
                if (route == null || string.IsNullOrEmpty(route.id) || !ids.Add(route.id))
                    throw new InvalidDataException("路线编号为空或重复");
                int index = ids.Count - 1;
                var host = new HostProbe(source, restore ? book.slots[index] : null);
                if (!Replay(source, route, host)) throw new InvalidDataException("路线验证失败 " + route.id);
                book.slots[index] = host.Checkpoint;
                Debug.Log($"SparkArc {route.id} actions={route.actions.Length}");
            }
            if (save)
            {
                raw = JsonUtility.ToJson(book);
                using (var file = new FileStream(path, FileMode.CreateNew, FileAccess.Write))
                {
                    var bytes = Encoding.UTF8.GetBytes(raw);
                    file.Write(bytes, 0, bytes.Length);
                    file.Flush(true);
                }
                if (File.ReadAllText(path) != raw) throw new InvalidDataException("试演存档写入不完整");
            }
            Debug.Log($"SparkArc.Replay.v1 Unity {fingerprints}");
            Debug.Log($"SparkArc.Memory.v1 Unity {fingerprints}");
            if (save || restore)
                Debug.Log($"SparkArc.Restart.v1 Unity {fingerprints} {(save ? "save" : "restore")} {Digest(raw)} {book.writer} {pid}");
        }

        private static bool Replay(string source, Route route, HostProbe host)
        {
            bool shouldStop = !string.IsNullOrEmpty(route.stop);
            if (shouldStop != !string.IsNullOrEmpty(route.stop_scene) ||
                (!shouldStop && string.IsNullOrEmpty(route.ending)) || route.choices == null ||
                route.actions == null || route.marks == null) return false;
            int actions = 0, choice = 0;
            bool seen = string.IsNullOrEmpty(route.ending);
            var player = new SparkStory();
            var events = route.events ?? Array.Empty<string>();
            var expected = route.counters ?? Array.Empty<SparkStory.Counter>();
            int consumed = 0;
            player.OnAction += (name, args) =>
            {
                if (actions >= route.actions.Length || name != route.actions[actions].name ||
                    !args.SequenceEqual(route.actions[actions].args))
                    throw new InvalidDataException($"路线 {route.id} 第 {actions + 1} 个动作不符");
                actions++;
            };
            if (!player.OpenPackage(source, null, route.initial) ||
                !host.Check(player, session => session.Start(source, route.initial))) return false;
            bool MatchesResult()
            {
                var state = player.Snapshot();
                if (consumed != events.Length || state.counters.Length != expected.Length ||
                    expected.Select(item => item.key).Distinct().Count() != expected.Length ||
                    expected.Any(item => !state.counters.Any(actual => actual.key == item.key &&
                                                                         actual.value == item.value))) return false;
                return host.Reload(source, player) && seen && choice == route.choices.Length && actions == route.actions.Length &&
                    state.marks.Length == route.marks.Length && new HashSet<string>(state.marks).SetEquals(route.marks);
            }
            for (int step = 0; step < 4096; step++)
            {
                if (player.Pending)
                {
                    var wait = JsonUtility.FromJson<SparkStory.Save>(JsonUtility.ToJson(player.Snapshot()));
                    if (!player.OpenPackage(source, wait) || !player.Pending || player.Advance() ||
                        player.Resume(player.WaitingFor + "?")) return false;
                    if (consumed == events.Length)
                    {
                        if (!shouldStop || player.PendingScene != route.stop_scene || player.PendingReason != route.stop)
                            return false;
                        if (route.stop != "event" && player.Resume(player.WaitingFor)) return false;
                        return MatchesResult();
                    }
                    var signal = events[consumed++];
                    if (!player.Resume(signal) || !host.CheckSignal(player, signal)) return false;
                }
                var line = player.Current;
                if (line == null) return false;
                seen = seen || line.text.Contains(route.ending);
                var saved = JsonUtility.FromJson<SparkStory.Save>(JsonUtility.ToJson(player.Snapshot()));
                if (!player.OpenPackage(source, saved) || !player.Restore(saved)) return false;
                saved.revision = "old";
                if (player.OpenPackage(source, saved) || player.Restore(saved) || player.Advance(999)) return false;
                int selected = -1;
                if (line.choices.Length > 0)
                {
                    if (choice >= route.choices.Length) return false;
                    selected = Array.FindIndex(line.choices, edge => edge.label == route.choices[choice]);
                    if (selected < 0 || selected != Array.FindLastIndex(line.choices, edge => edge.label == route.choices[choice]))
                        return false;
                    choice++;
                }
                if (!player.Advance(selected) || !host.Check(player, session => session.Advance(selected))) return false;
                if (player.Current == null && !player.Pending)
                    return !shouldStop && MatchesResult();
            }
            return false;
        }

        // 与直接播放逐步对照。每步先模拟拒写，再允许重试，最后从宿主持有的 JSON 读档。
        private sealed class HostProbe
        {
            private SparkSession _session;
            private SparkSession.EventWait _lastWait;
            private readonly string _source, _resume;
            private string _previous;
            private bool _loaded;
            public string Checkpoint => _previous ?? _json;
            private string _json;
            private int _version;
            private int _attempts;
            private SparkStory.Command[] _commands;
            public HostProbe(string source, string resume)
            {
                _source = source;
                _resume = resume;
                _session = new SparkSession(Commit);
            }

            private bool Commit(int expected, SparkSession.Slot next, SparkStory.Command[] commands)
            {
                if (expected != _version || next.version != expected + 1 || _session.Version != expected ||
                    _session.Advance() || _session.Resume(_session.WaitingFor)) throw new InvalidDataException("存档重入或版本错误");
                if (++_attempts == 1) return false;
                _previous = _json;
                _json = JsonUtility.ToJson(next);
                _commands = commands;
                _version++;
                return true;
            }

            public bool CheckSignal(SparkStory direct, string signal)
            {
                var wait = _session.CaptureWait();
                if (wait == null || _session.ResumeWait(wait, signal + "?") ||
                    _session.ResumeWait(_lastWait, signal)) return false;
                _lastWait = wait;
                // 相同进度重新读档，旧动画带回的通知也必须失效。
                var restored = new SparkSession((_, _, _) => throw new InvalidDataException("旧通知不能提交到新会话"));
                if (!restored.Load(_source, JsonUtility.FromJson<SparkSession.Slot>(_json)) ||
                    restored.CaptureWait() == null || restored.ResumeWait(wait, signal)) return false;
                // Check 会拒绝首次写入并重试。提交成功前，同一等待必须仍能使用。
                if (!Check(direct, session => session.ResumeWait(wait, signal))) return false;
                return !_session.ResumeWait(wait, signal);
            }

            public bool Check(SparkStory direct, Func<SparkSession, bool> move)
            {
                _attempts = 0;
                if (move(_session) || _attempts != 1 || _session.Version != _version ||
                    !move(_session) || _attempts != 2 || _session.Version != _version) return false;
                // 同步走到存档点再接管，余下动作必须由磁盘恢复的会话实际完成。
                if (_resume == _json)
                {
                    var session = new SparkSession(Commit);
                    if (!session.Load(_source, JsonUtility.FromJson<SparkSession.Slot>(_resume)) ||
                        session.Version != _version || session.PendingReason != direct.PendingReason ||
                        session.Current?.text != direct.Current?.text || _attempts != 2) return false;
                    _session = session;
                    _loaded = true;
                }
                var stored = JsonUtility.FromJson<SparkSession.Slot>(_json);
                var actions = direct.Current?.actions ?? Array.Empty<SparkStory.Command>();
                return JsonUtility.ToJson(stored.story) == JsonUtility.ToJson(direct.Snapshot()) &&
                    _commands.Length == actions.Length && _commands.Select((cmd, i) =>
                        cmd.name == actions[i].name && cmd.args.SequenceEqual(actions[i].args)).All(ok => ok);
            }

            public bool Reload(string source, SparkStory direct)
            {
                if (_resume != null && (!_loaded || _resume != Checkpoint)) return false;
                var restored = new SparkSession((_, _, _) => throw new InvalidDataException("读档时不允许提交动作"));
                return restored.Load(source, JsonUtility.FromJson<SparkSession.Slot>(_json)) &&
                    restored.Version == _version && restored.PendingReason == direct.PendingReason &&
                    restored.PendingScene == direct.PendingScene && restored.Current?.text == direct.Current?.text;
            }
        }
    }
}
