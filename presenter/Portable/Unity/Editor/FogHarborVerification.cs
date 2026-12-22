using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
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
            public string[] choices;
            public SparkStory.Command[] actions;
            public string[] marks;
        }

        [MenuItem("SparkArc/Verify Fog Harbor")]
        public static void Run()
        {
            var source = File.ReadAllText(Path.Combine(Application.dataPath, "story.json"));
            var inputs = File.ReadAllText(Path.Combine(Application.dataPath, "routes.json"));
            var routes = JsonUtility.FromJson<Routes>("{\"routes\":" + inputs + "}").routes;
            if (routes == null || routes.Length == 0) throw new InvalidDataException("没有测试路线");
            var ids = new HashSet<string>();
            foreach (var route in routes)
            {
                if (route == null || string.IsNullOrEmpty(route.id) || !ids.Add(route.id))
                    throw new InvalidDataException("路线编号为空或重复");
                if (!Replay(source, route)) throw new InvalidDataException("路线验证失败 " + route.id);
                Debug.Log($"SparkArc {route.id} actions={route.actions.Length}");
            }
        }

        private static bool Replay(string source, Route route)
        {
            if (string.IsNullOrEmpty(route.ending) || route.choices == null ||
                route.actions == null || route.marks == null) return false;
            int actions = 0, choice = 0;
            bool seen = false;
            var player = new SparkStory();
            player.OnAction += (name, args) =>
            {
                if (actions >= route.actions.Length || name != route.actions[actions].name ||
                    !args.SequenceEqual(route.actions[actions].args))
                    throw new InvalidDataException($"路线 {route.id} 第 {actions + 1} 个动作不符");
                actions++;
            };
            if (!player.OpenPackage(source)) return false;
            for (int step = 0; step < 4096; step++)
            {
                var line = player.Current;
                if (line == null) return false;
                seen |= line.text.Contains(route.ending);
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
                if (!player.Advance(selected)) return false;
                if (player.Current == null)
                {
                    var marks = player.Snapshot().marks;
                    return seen && choice == route.choices.Length && actions == route.actions.Length &&
                        marks.Length == route.marks.Length && new HashSet<string>(marks).SetEquals(route.marks);
                }
            }
            return false;
        }
    }
}
