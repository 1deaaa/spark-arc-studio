using System;
using System.IO;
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
            public int lights;
        }

        [MenuItem("SparkArc/Verify Fog Harbor")]
        public static void Run()
        {
            var source = File.ReadAllText(Path.Combine(Application.dataPath, "story.json"));
            var inputs = File.ReadAllText(Path.Combine(Application.dataPath, "routes.json"));
            var routes = JsonUtility.FromJson<Routes>("{\"routes\":" + inputs + "}").routes;
            if (routes == null || routes.Length == 0) throw new InvalidDataException("没有测试路线");
            foreach (var route in routes)
            {
                if (!Replay(source, route)) throw new InvalidDataException("路线验证失败 " + route.id);
                Debug.Log($"SparkArc {route.id} light={route.lights}");
            }
        }

        private static bool Replay(string source, Route route)
        {
            int lights = 0, choice = 0;
            bool seen = false;
            var player = new SparkStory();
            player.OnAction += (name, args) =>
            {
                if (name == "light" && args.Length == 1 && args[0] == "main") lights++;
            };
            if (!player.OpenPackage(source)) return false;
            for (int step = 0; step < 128; step++)
            {
                var line = player.Current;
                if (line == null)
                    return seen && choice == route.choices.Length && lights == route.lights
                        && Array.IndexOf(player.Snapshot().marks, "fog_final") >= 0;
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
                    choice++;
                }
                if (!player.Advance(selected)) return false;
            }
            return false;
        }
    }
}
