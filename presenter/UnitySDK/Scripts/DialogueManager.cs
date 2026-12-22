using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using Newtonsoft.Json.Linq;
using System;

namespace SparkArc.Unity
{
    /// <summary>
    /// 核心对话引擎，管理执行逻辑
    /// </summary>
    public class DialogueManager : MonoBehaviour
    {
        public static DialogueManager Instance { get; private set; }

        [Header("绑定角色配置")]
        public CharacterDatabase characterDB;

        [Header("状态")]
        public bool isDialogueRunning = false;
        public SceneData currentScene;

        private int _runId;
        private DialogueUI _ui;

        void Awake()
        {
            if (Instance == null) Instance = this;
            _ui = GetComponent<DialogueUI>();
        }

        /// <summary>
        /// 开始一个新场景
        /// </summary>
        public void StartScene(string sceneName)
        {
            var scene = ResolveScene(sceneName);
            if (scene == null) return;

            StopAllCoroutines();
            _ui.ContinueDialogue();
            _ui.ClearChoices();
            isDialogueRunning = true;
            StartCoroutine(PlayScenes(scene, ++_runId));
        }

        private static SceneData ResolveScene(string sceneName)
        {
            if (string.IsNullOrWhiteSpace(sceneName) || StoryRepository.Instance == null) return null;
            var scene = StoryRepository.Instance.GetScene(sceneName);
            if (scene == null || scene.hidden || scene.dialogues == null) return null;
            if (SceneConditionEvaluator.Instance != null && !SceneConditionEvaluator.Instance.CanStart(scene, out var reason))
            {
                Debug.Log($"SparkArc: 场景 [{sceneName}] 条件不满足，忽略触发。原因: {reason}");
                return null;
            }
            return scene;
        }

        // 一次播放只有一个驱动协程。分支只改变游标，场景出口负责结算。
        private IEnumerator PlayScenes(SceneData scene, int runId)
        {
            var frames = new Stack<(JArray lines, int index)>();
            while (scene != null && runId == _runId)
            {
                currentScene = scene;
                _ui.ShowUI(true);
                _ui.UpdateGuide(scene.guide);
                _ui.UpdateIntro(scene.intro);
                if (!string.IsNullOrWhiteSpace(scene.triggerEvent))
                    DialogueEvents.OnSceneTriggered?.Invoke(scene.sceneName, scene.triggerEvent);
                if (runId != _runId) yield break;

                string next = null;
                frames.Push((scene.dialogues, 0));
                while (frames.Count > 0)
                {
                    var (lines, index) = frames.Pop();
                    if (index >= lines.Count) continue;
                    if (!(lines[index] is JObject node))
                    {
                        AbortScene("对白节点无效");
                        yield break;
                    }
                    yield return ProcessNode(node, runId);
                    if (runId != _runId) yield break;
                    if (node["opt"] is JArray choices && choices.Count > 0)
                    {
                        JArray branch = null;
                        yield return _ui.WaitForChoice(choices, selected => branch = selected);
                        if (runId != _runId) yield break;
                        if (branch == null)
                        {
                            AbortScene("选项缺少有效分支");
                            yield break;
                        }
                        frames.Push((lines, index + 1));
                        frames.Push((branch, 0));
                    }
                    else if (node["next"] != null)
                    {
                        next = node["next"].ToString();
                        frames.Clear();
                    }
                    else frames.Push((lines, index + 1));
                }

                // 先提交已走完的源场景，使下一场景的条件可读取本次效果。
                if (StoryEffectApplier.Instance != null) StoryEffectApplier.Instance.Apply(scene);
                if (next == null)
                {
                    CloseDialogue();
                    yield break;
                }
                scene = ResolveScene(next);
                if (scene == null)
                {
                    AbortScene($"跳转目标 [{next}] 不存在、不可见或条件不满足");
                    yield break;
                }
            }
        }

        private IEnumerator ProcessNode(JObject node, int runId)
        {
            // 1. 处理角色和文本
            int chrId = -1;
            var chrToken = node["chr"];
            if (chrToken != null)
            {
                int.TryParse(chrToken.ToString(), out chrId);
            }
            string speaker = node["speaker"]?.ToString() ?? "";
            string txt = node["txt"]?.ToString() ?? "";
            if (StoryRepository.Instance != null)
            {
                txt = StoryRepository.Instance.ResolveRegistryTokens(txt);
            }
            string chrName = !string.IsNullOrWhiteSpace(speaker)
                ? speaker
                : (characterDB != null ? characterDB.GetCharacterName(chrId) : chrId.ToString());
            if (chrName == "旁白")
            {
                chrName = "";
            }

            if (node["act"] is JObject actions) HandleActions(actions, runId);
            if (runId == _runId) yield return _ui.TypeText(chrName, txt);
        }

        private void HandleActions(JObject acts, int runId)
        {
            if (acts == null) return;

            foreach (var property in acts.Properties())
            {
                if (runId != _runId) return;
                string func = property.Name;
                string[] args = ParseActionArgs(property.Value);

                // 发送全局广播，SparkArcActionDispatcher 和旧式监听脚本都可以响应。
                DialogueEvents.OnActionTriggered?.Invoke(func, args);
                Debug.Log($"SparkArc: 触发行为 [{func}] 参数: {string.Join(", ", args)}");
            }
        }

        private static string[] ParseActionArgs(JToken value)
        {
            if (value == null || value.Type == JTokenType.Null)
            {
                return Array.Empty<string>();
            }

            if (value.Type == JTokenType.Array)
            {
                var array = value as JArray;
                var args = new List<string>();
                foreach (var item in array)
                {
                    args.Add(item == null || item.Type == JTokenType.Null ? string.Empty : item.ToString());
                }
                return args.ToArray();
            }

            if (value.Type == JTokenType.Object)
            {
                return new[] { value.ToString(Newtonsoft.Json.Formatting.None) };
            }

            return new[] { value.ToString() };
        }

        public void EndDialogue()
        {
            if (!isDialogueRunning) return;
            StopAllCoroutines();
            if (StoryEffectApplier.Instance != null) StoryEffectApplier.Instance.Apply(currentScene);
            CloseDialogue();
        }

        public void CancelDialogue()
        {
            if (!isDialogueRunning) return;
            StopAllCoroutines();
            CloseDialogue();
        }

        private void AbortScene(string reason)
        {
            Debug.LogWarning($"SparkArc: 场景 [{currentScene.sceneName}] 播放中止，{reason}");
            CloseDialogue(reason);
        }

        private void CloseDialogue(string error = null)
        {
            ++_runId;
            isDialogueRunning = false;
            _ui.ContinueDialogue();
            _ui.ClearChoices();
            _ui.ShowUI(false);
            if (error != null) DialogueEvents.OnDialogueError?.Invoke(currentScene.sceneName, error);
            DialogueEvents.OnDialogueEnd?.Invoke();
        }
    }

    public static class DialogueEvents
    {
        public static Action<string, string[]> OnActionTriggered;
        public static Action<string, string> OnSceneTriggered;
        public static Action<string, string> OnDialogueError;
        public static Action OnDialogueEnd;
    }
}
