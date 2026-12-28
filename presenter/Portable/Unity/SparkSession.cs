using System;
using System.Collections.Generic;

namespace SparkArc.Portable
{
    /// <summary>一个实例对应一个游戏存档槽。在游戏主线程调用，存档成功后才发布新游标。</summary>
    public sealed class SparkSession
    {
        [Serializable] public sealed class Slot
        {
            public int version;
            public SparkStory.Save story;
        }

        // 宿主校验旧版本，在同一事务里保存游戏状态、剧情和动作结果。版本 0 表示空槽。
        public delegate bool Commit(int expected, Slot next, SparkStory.Command[] commands);
        private readonly Commit _commit;
        private SparkStory _live;
        private bool _busy;
        private EventWait _wait;
        public int Version { get; private set; }
        public SparkStory.Line Current => _live?.Current;
        public bool Pending => _live?.Pending ?? false;
        public string PendingReason => _live?.PendingReason ?? "";
        public string PendingScene => _live?.PendingScene ?? "";
        public string WaitingFor => _live?.WaitingFor ?? "";
        public SparkStory.Counter MissingCounter => _live?.MissingCounter;

        public SparkSession(Commit commit)
        {
            _commit = commit ?? throw new ArgumentNullException(nameof(commit));
        }

        public bool Start(string json, SparkStory.Counter[] initial = null)
        {
            return _live == null && Step(player => player.OpenPackage(json, null, initial));
        }

        public bool Load(string json, Slot slot)
        {
            if (_busy || _live != null || slot == null || slot.version <= 0 || slot.story == null) return false;
            var player = new SparkStory();
            if (!player.OpenPackage(json, slot.story)) return false;
            Version = slot.version;
            _live = player;
            return true;
        }

        public bool Advance(int choice = -1)
        {
            return _live != null && Step(player => player.Advance(choice));
        }

        // 游戏可逐项提供库存，已有事件仍须由宿主明确触发。
        public bool Supply(string key, int value)
        {
            return Pending && PendingReason != "played" && Step(player =>
                player.SetCounter(key, value) && (player.PendingReason != "ready" || player.Resume()));
        }

        public bool Resume(string signal = "", SparkStory.Counter[] updates = null)
        {
            if (!Pending || (updates != null && !SparkStory.ValidCounters(updates))) return false;
            return Step(player =>
            {
                if (updates != null)
                    foreach (var item in updates)
                        if (!player.SetCounter(item.key, item.value)) return false;
                return player.Resume(signal);
            });
        }

        // 仅供内存中异步回调携带。读档可恢复同一版本与同一事件名，但不会复用等待对象。
        public sealed class EventWait { internal EventWait() {} }

        public EventWait CaptureWait()
        {
            if (_busy || PendingReason != "event") return null;
            return _wait ?? (_wait = new EventWait());
        }

        // 回调到达时从宿主重新取得当前会话，不要在旧会话上提交。
        public bool ResumeWait(EventWait wait, string signal, SparkStory.Counter[] updates = null)
        {
            return wait != null && ReferenceEquals(wait, _wait) && Resume(signal, updates);
        }

        private bool Step(Func<SparkStory, bool> move)
        {
            if (_busy || Version == int.MaxValue) return false;
            var candidate = _live?.Fork() ?? new SparkStory();
            var commands = new List<SparkStory.Command>();
            void Collect(string name, string[] args) => commands.Add(new SparkStory.Command { name = name, args = args });
            _busy = true;
            candidate.OnAction += Collect;
            try
            {
                if (!move(candidate)) return false;
                var slot = new Slot { version = Version + 1, story = candidate.Snapshot() };
                if (!_commit(Version, slot, commands.ToArray())) return false;
                _live = candidate;
                _wait = null;
                Version++;
                return true;
            }
            finally
            {
                candidate.OnAction -= Collect;
                _busy = false;
            }
        }
    }
}
