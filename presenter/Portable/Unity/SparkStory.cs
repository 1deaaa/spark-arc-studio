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
        }

        [Serializable] public sealed class Save
        {
            public string revision;
            public int at;
            public string[] marks;
        }

        public event Action<string, string[]> OnAction;
        private Package _package;
        private int _at = -1;
        private readonly HashSet<string> _marks = new HashSet<string>();
        public Line Current => _at < 0 ? null : _package.lines[_at];

        public bool OpenPackage(string json, Save saved = null)
        {
            Package data;
            try { data = JsonUtility.FromJson<Package>(json); }
            catch (ArgumentException) { return false; }
            if (data == null || data.format != "sparkarc.game.v1" || string.IsNullOrEmpty(data.revision) ||
                data.lines == null || data.entry < 0 || data.entry >= data.lines.Length) return false;

            foreach (var line in data.lines)
            {
                if (line == null || line.choices == null || line.actions == null || line.text == null ||
                    line.speaker == null || line.scene == null) return false;
                foreach (var action in line.actions)
                    if (action == null || string.IsNullOrEmpty(action.name) || action.args == null) return false;
                var edges = line.choices.Length > 0 ? line.choices : new[] { line.advance };
                foreach (var edge in edges)
                    if (edge == null || edge.to < -1 || edge.to >= data.lines.Length ||
                        edge.label == null || edge.mark == null) return false;
            }
            if (saved != null && !ValidSave(data, saved)) return false;
            _package = data;
            if (saved != null) return Restore(saved);
            _marks.Clear();
            Enter(data.entry);
            return true;
        }

        private void Enter(int index)
        {
            _at = index;
            if (Current == null) return;
            foreach (var action in Current.actions)
                OnAction?.Invoke(action.name, (string[])action.args.Clone());
        }

        public bool Advance(int choice = -1)
        {
            var line = Current;
            if (line == null) return false;
            if (line.choices.Length == 0 ? choice != -1 : choice < 0 || choice >= line.choices.Length)
                return false;
            var edge = choice < 0 ? line.advance : line.choices[choice];
            if (!string.IsNullOrEmpty(edge.mark)) _marks.Add(edge.mark);
            Enter(edge.to);
            return true;
        }

        public Save Snapshot()
        {
            return new Save { revision = _package?.revision, at = _at, marks = new List<string>(_marks).ToArray() };
        }

        private static bool ValidSave(Package data, Save saved)
        {
            return saved != null && data != null && saved.revision == data.revision &&
                saved.marks != null && !Array.Exists(saved.marks, string.IsNullOrEmpty) &&
                saved.at >= -1 && saved.at < data.lines.Length;
        }

        public bool Restore(Save saved)
        {
            if (!ValidSave(_package, saved)) return false;
            _at = saved.at;
            _marks.Clear();
            _marks.UnionWith(saved.marks);
            return true;
        }
    }
}
