using System;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace SparkArc.Portable
{
    /// <summary>只为已导入剧情包的独立演练工程创建场景，不改打包列表或现有场景。</summary>
    public static class SampleScene
    {
        private const string StoryPath = "Assets/story.json";
        private const string ScenePath = "Assets/SparkArcPreview.unity";

        private static TextAsset ReadStory()
        {
            if (EditorApplication.isPlayingOrWillChangePlaymode)
                throw new InvalidOperationException("请先退出播放模式。");
            var story = AssetDatabase.LoadAssetAtPath<TextAsset>(StoryPath);
            if (story == null || !new SparkStory().OpenPackage(story.text))
                throw new InvalidDataException("请先导入可用的 " + StoryPath);
            return story;
        }

        // 新工程批处理启动时只有一个未命名的空场景，Unity 禁止在其上叠加场景。
        private static bool UseStartupScene(Scene previous)
        {
            if (!string.IsNullOrEmpty(previous.path)) return false;
            if (!Application.isBatchMode || previous.isDirty || SceneManager.sceneCount != 1)
                throw new InvalidOperationException("请先保存或关闭未命名的场景，再创建或验证演练场景。");
            return true;
        }

        [MenuItem("SparkArc/Create Playable Scene")]
        public static void Create()
        {
            var story = ReadStory();
            if (File.Exists(ScenePath) || File.Exists(ScenePath + ".meta") || Directory.Exists(ScenePath)
                || !string.IsNullOrEmpty(AssetDatabase.AssetPathToGUID(ScenePath)))
                throw new IOException("目标已存在，未覆盖。请打开已有场景或改用空工程。");

            var previous = SceneManager.GetActiveScene();
            var single = UseStartupScene(previous);
            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene,
                single ? NewSceneMode.Single : NewSceneMode.Additive);
            try
            {
                if (SceneManager.GetActiveScene() != scene && !SceneManager.SetActiveScene(scene))
                    throw new InvalidOperationException("不能激活样例场景。");
                var camera = new GameObject("Preview Camera").AddComponent<Camera>();
                camera.gameObject.AddComponent<AudioListener>();
                camera.clearFlags = CameraClearFlags.SolidColor;
                camera.backgroundColor = new Color(0.047f, 0.071f, 0.12f);
                var sample = new GameObject("SparkArc").AddComponent<FogHarborSample>();
                sample.story = story;
                if (!EditorSceneManager.SaveScene(scene, ScenePath))
                    throw new IOException("样例场景保存失败。");
            }
            finally
            {
                if (!single) ClosePreview(scene, previous);
            }

            if (single) EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            Verify();
            if (!Application.isBatchMode)
                EditorGUIUtility.PingObject(AssetDatabase.LoadAssetAtPath<SceneAsset>(ScenePath));
        }

        [MenuItem("SparkArc/Verify Playable Scene")]
        public static void Verify()
        {
            var story = ReadStory();
            var previous = SceneManager.GetActiveScene();
            var scene = SceneManager.GetSceneByPath(ScenePath);
            if (scene.IsValid() && scene.isLoaded)
                throw new InvalidOperationException("请先关闭已打开的样例场景，以核对磁盘版本。");
            var single = UseStartupScene(previous);
            scene = EditorSceneManager.OpenScene(ScenePath, single ? OpenSceneMode.Single : OpenSceneMode.Additive);
            try
            {
                var roots = scene.GetRootGameObjects();
                var sample = roots.SelectMany(root => root.GetComponentsInChildren<FogHarborSample>()).Single();
                if (!sample.enabled || sample.story != story ||
                    !roots.SelectMany(root => root.GetComponentsInChildren<Camera>()).Any(c => c.enabled))
                    throw new InvalidDataException("场景未正确绑定剧情包、播放器或相机。");
                Debug.Log("SparkArc.Scene.v1 Unity " + ScenePath);
            }
            finally
            {
                if (!single) ClosePreview(scene, previous);
            }
        }

        // 只构建隔离工程中的演练场景，不把路线答案或其他场景加入构建列表。
        public static void BuildWindows()
        {
            var args = Environment.GetCommandLineArgs();
            int flag = Array.IndexOf(args, "-buildOutput");
            if (!Application.isBatchMode || flag < 0 || flag + 1 >= args.Length ||
                !args[flag+1].EndsWith(".exe", StringComparison.OrdinalIgnoreCase))
                throw new ArgumentException("请通过 Unity CLI 指定新目录下的 .exe 路径。");
            var path = Path.GetFullPath(args[flag+1]);
            var folder = Path.GetDirectoryName(path);
            if (Directory.Exists(folder) && Directory.EnumerateFileSystemEntries(folder).Any())
                throw new IOException("输出目录非空，请换一个新目录。");
            Verify();
            var report = BuildPipeline.BuildPlayer(new BuildPlayerOptions {
                scenes = new[] { ScenePath },
                locationPathName = path,
                target = BuildTarget.StandaloneWindows64,
                options = BuildOptions.None
            });
            if (report == null || report.summary.result != UnityEditor.Build.Reporting.BuildResult.Succeeded ||
                !File.Exists(path))
                throw new InvalidOperationException("未成功生成 Windows 试玩包，请检查构建日志。");
            Debug.Log("SparkArc.Player.v1 Unity StandaloneWindows64");
        }

        private static void ClosePreview(Scene scene, Scene previous)
        {
            if (previous.IsValid() && previous.isLoaded) SceneManager.SetActiveScene(previous);
            if (scene.IsValid() && scene.isLoaded) EditorSceneManager.CloseScene(scene, true);
        }
    }
}
