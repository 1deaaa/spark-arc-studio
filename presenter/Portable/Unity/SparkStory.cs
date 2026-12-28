using System;
using System.Collections.Generic;
using UnityEngine;

namespace SparkArc.Portable
{
    /// <summary>读取已编译的出口。游戏持有存档，恢复时不重放动作。</summary>
    public sealed class SparkStory
    {
        [Serializable] public sealed class Command { public string name; public string[] args; }
        [Serializable] public sealed class Edge { public string label; public int to; public string mark; }
        [Serializable] public class Counter { public string key; public int value; }
        [Serializable] public sealed class Operation : Counter { public string op; }
        [Serializable] private sealed class Rule
        {
            public string scene, once, @event;
            public int entry;
            public Operation[] tests, changes;
        }
        [Serializable] public sealed class Line
        {
            public string scene;
            public string speaker;
            public string text;
            public Command[] actions;
            public Edge[] choices;
            public Edge advance;
        }

        [Serializable] private sealed class Package
        {
            public string format;
            public string revision;
            public int entry;
            public Line[] lines;
            public Rule[] rules;
        }

        [Serializable] public sealed class Save
        {
            public string revision;
            public int at;
            public string[] marks;
            public Counter[] counters;
            public bool pending;
        }

        public event Action<string, string[]> OnAction;
        private Package _package;
        private int _at = -1;
        private readonly HashSet<string> _marks = new HashSet<string>();
        private Dictionary<string, int> _values = new Dictionary<string, int>();
        private Dictionary<string, Rule> _rules = new Dictionary<string, Rule>();
        public bool Pending { get; private set; }
        public string PendingScene => Pending ? _package.lines[_at].scene : "";
        public string PendingReason => Pending ? Gate(_rules[PendingScene]) : "";
        public Counter MissingCounter
        {
            get
            {
                if (PendingReason != "missing") return null;
                foreach (var test in _rules[PendingScene].tests)
                    if (!_values.ContainsKey(test.key)) return new Counter { key = test.key, value = test.value };
                return null;
            }
        }
        public string WaitingFor => Pending ? _rules[_package.lines[_at].scene].@event : "";
        public Line Current => _at < 0 || Pending ? null : _package.lines[_at];

        public bool OpenPackage(string json, Save saved = null, Counter[] initial = null)
        {
            Package data;
            try { data = JsonUtility.FromJson<Package>(json); }
            catch (ArgumentException) { return false; }
            if (data == null || (data.format != "sparkarc.game.v1" && data.format != "sparkarc.game.v2") || string.IsNullOrEmpty(data.revision) ||
                data.lines == null || data.entry < 0 || data.entry >= data.lines.Length) return false;
            bool tasks = data.format == "sparkarc.game.v2";
            var rules = new Dictionary<string, Rule>();
            if (tasks != (data.rules != null && data.rules.Length > 0)) return false;
            if (tasks) foreach (var rule in data.rules)
            {
                if (rule == null || rule.scene == null || rules.ContainsKey(rule.scene) ||
                    rule.entry < 0 || rule.entry >= data.lines.Length || data.lines[rule.entry]?.scene != rule.scene ||
                    rule.tests == null || rule.changes == null || rule.once == null || rule.@event == null) return false;
                rules.Add(rule.scene, rule);
            }

            foreach (var line in data.lines)
            {
                if (line == null || line.choices == null || line.actions == null || line.text == null ||
                    line.speaker == null || line.scene == null) return false;
                if (tasks && !rules.ContainsKey(line.scene)) return false;
                foreach (var action in line.actions)
                    if (action == null || string.IsNullOrEmpty(action.name) || action.args == null) return false;
                var edges = line.choices.Length > 0 ? line.choices : new[] { line.advance };
                foreach (var edge in edges)
                    if (edge == null || edge.to < -1 || edge.to >= data.lines.Length ||
                        edge.label == null || edge.mark == null) return false;
            }
            if (tasks && rules[data.lines[data.entry].scene].entry != data.entry) return false;
            if (initial != null && initial.Length > 0 &&
                (saved != null || !tasks || !ValidCounters(initial))) return false;
            if (saved != null && !ValidSave(data, saved, rules)) return false;
            _rules = rules;
            _package = data;
            if (saved != null) return Restore(saved);
            _marks.Clear();
            _values.Clear();
            if (initial != null)
                foreach (var item in initial) _values.Add(item.key, item.value);
            Enter(data.entry);
            return true;
        }

        private void Enter(int index)
        {
            _at = index;
            Pending = index >= 0 && _rules.Count > 0 && _rules[_package.lines[index].scene].entry == index;
            if (Pending) Resume();
            else if (index >= 0) Dispatch();
        }

        private void Dispatch()
        {
            foreach (var action in Current.actions)
                OnAction?.Invoke(action.name, (string[])action.args.Clone());
        }

        public bool SetCounter(string key, int value)
        {
            if (_rules.Count == 0 || string.IsNullOrWhiteSpace(key) || key.Length > 128 ||
                (_values.Count >= 32 && !_values.ContainsKey(key))) return false;
            _values[key] = value;
            return true;
        }

        // 与沙盒一致，已完成优先于门槛，确定不满足优先于尚未提供的变量。
        private string Gate(Rule rule)
        {
            if (_marks.Contains(rule.once)) return "played";
            bool missing = false;
            foreach (var test in rule.tests)
            {
                if (!_values.TryGetValue(test.key, out int n)) { missing = true; continue; }
                bool pass = test.op switch {
                    "==" => n == test.value, "!=" => n != test.value, "<" => n < test.value,
                    ">" => n > test.value, "<=" => n <= test.value, ">=" => n >= test.value, _ => false
                };
                if (!pass) return "blocked";
            }
            return missing ? "missing" : rule.@event.Length > 0 ? "event" : "ready";
        }

        public bool Resume(string signal = "")
        {
            if (!Pending || WaitingFor != signal || PendingReason != (signal == "" ? "ready" : "event")) return false;
            Pending = false;
            Dispatch();
            return true;
        }

        private bool Settle(Rule rule)
        {
            var next = new Dictionary<string, int>(_values);
            foreach (var change in rule.changes)
            {
                if (change.op == "unset") next.Remove(change.key);
                else if (change.op == "set") next[change.key] = change.value;
                else if (change.op == "add")
                {
                    next.TryGetValue(change.key, out int old);
                    long value = (long)old + change.value;
                    if (value < int.MinValue || value > int.MaxValue) return false;
                    next[change.key] = (int)value;
                }
                else return false;
            }
            if (next.Count > 32) return false;
            _values = next;
            return true;
        }

        public bool Advance(int choice = -1)
        {
            var line = Current;
            if (line == null) return false;
            if (line.choices.Length == 0 ? choice != -1 : choice < 0 || choice >= line.choices.Length)
                return false;
            var edge = choice < 0 ? line.advance : line.choices[choice];
            if (_rules.Count > 0 && (edge.to < 0 || _rules[_package.lines[edge.to].scene].entry == edge.to)
                && !Settle(_rules[line.scene])) return false;
            if (!string.IsNullOrEmpty(edge.mark)) _marks.Add(edge.mark);
            Enter(edge.to);
            return true;
        }

        public Save Snapshot()
        {
            var counters = new List<Counter>();
            foreach (var pair in _values) counters.Add(new Counter { key = pair.Key, value = pair.Value });
            return new Save { revision = _package?.revision, at = _at, marks = new List<string>(_marks).ToArray(),
                              pending = Pending, counters = counters.ToArray() };
        }

        // 共享编译结果，只复制可变游标。候选步骤不能继承原播放器的事件订阅。
        internal SparkStory Fork()
        {
            var child = new SparkStory { _package = _package, _rules = _rules };
            if (!child.Restore(Snapshot())) throw new InvalidOperationException("无法复制剧情游标");
            return child;
        }

        internal static bool ValidCounters(Counter[] counters)
        {
            if (counters.Length > 32) return false;
            var keys = new HashSet<string>();
            foreach (var item in counters)
                if (item == null || string.IsNullOrWhiteSpace(item.key) || item.key.Length > 128 || !keys.Add(item.key)) return false;
            return true;
        }

        private static bool ValidSave(Package data, Save saved, Dictionary<string, Rule> rules)
        {
            if (data == null || saved == null) return false;
            if (saved.pending && (rules.Count == 0 || saved.at < 0 || saved.at >= data.lines.Length ||
                rules[data.lines[saved.at].scene].entry != saved.at)) return false;
            if (rules.Count > 0 && saved.counters == null) return false;
            if (saved.counters != null && (!ValidCounters(saved.counters) ||
                (rules.Count == 0 && saved.counters.Length > 0))) return false;
            return saved != null && data != null && saved.revision == data.revision &&
                saved.marks != null && !Array.Exists(saved.marks, string.IsNullOrEmpty) &&
                saved.at >= -1 && saved.at < data.lines.Length;
        }

        public bool Restore(Save saved)
        {
            if (!ValidSave(_package, saved, _rules)) return false;
            Pending = saved.pending;
            _values.Clear();
            if (saved.counters != null)
                foreach (var item in saved.counters) _values.Add(item.key, item.value);
            _at = saved.at;
            _marks.Clear();
            _marks.UnionWith(saved.marks);
            return true;
        }
    }
}
