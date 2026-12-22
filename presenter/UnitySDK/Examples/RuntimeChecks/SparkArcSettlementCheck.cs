#if UNITY_EDITOR
using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.UI;

namespace SparkArc.Unity.Checks
{
    /// <summary>在独立编辑器进程中，经实际对白协程、选项按钮和动作调度验证结算。</summary>
    public sealed class SparkArcSettlementCheck : SparkArcActionHandler
    {
        private const string Pending = "SparkArc.SettlementCheck";
        private bool _batchCheck;
        private readonly List<string> _cues = new List<string>();
        private DialogueManager _manager;
        private DialogueUI _ui;
        private StoryStateStore _state;
        private StoryRepository _repo;
        private int _ends;
        private int _errors;

        public static void Run()
        {
            if (!Application.isBatchMode || EditorApplication.isPlayingOrWillChangePlaymode)
                throw new InvalidOperationException("请从独立工程的批处理入口启动");
            EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            SessionState.SetBool(Pending, true);
            EditorApplication.EnterPlaymode();
        }

        [InitializeOnLoadMethod]
        private static void Register()
        {
            EditorApplication.playModeStateChanged += state =>
            {
                if (state != PlayModeStateChange.EnteredPlayMode || !SessionState.GetBool(Pending, false)) return;
                SessionState.EraseBool(Pending);
                var check = new GameObject("SparkArc SDK 验收").AddComponent<SparkArcSettlementCheck>();
                check._batchCheck = true;
            };
        }

        private IEnumerator Start()
        {
            if (!_batchCheck || !Application.isBatchMode) yield break;
            var checks = Check();
            while (true)
            {
                try
                {
                    if (!checks.MoveNext()) break;
                }
                catch (Exception error)
                {
                    Debug.LogException(error);
                    EditorApplication.Exit(1);
                    yield break;
                }
                yield return null;
            }
            Debug.Log("SparkArc SDK 验收通过");
            EditorApplication.Exit(0);
        }

        private static void Require(bool ok, string message)
        {
            if (!ok) throw new InvalidOperationException(message);
        }

        public void RecordCue(string label)
        {
            _cues.Add(label);
            if (_state.HasPlayed("station") && label != "train") _cues.Add("提前结算");
        }

        private void Begin()
        {
            _state.ClearState();
            _cues.Clear();
            _ends = _errors = 0;
            _manager.StartScene("站台");
            Require(_manager.isDialogueRunning, "未进入站台");
        }

        private IEnumerable Drive(params int[] choices)
        {
            var selected = 0;
            Button last = null;
            for (int frame = 0; frame < 240 && _manager.isDialogueRunning; frame++)
            {
                yield return null;
                _ui.ContinueDialogue();
                var buttons = _ui.choiceContainer.GetComponentsInChildren<Button>();
                if (buttons.Length == 0 || buttons[0] == last) continue;
                Require(selected < choices.Length && choices[selected] < buttons.Length, "选项与路线不符");
                last = buttons[0];
                buttons[choices[selected++]].onClick.Invoke();
            }
            Require(!_manager.isDialogueRunning && selected == choices.Length && _ends == 1, "播放超时或结束次数错误");
        }

        private IEnumerator Check()
        {
            var source = new GameObject("验收数据库");
            source.SetActive(false);
            _repo = source.AddComponent<StoryRepository>();
            _repo.dbFileName = "settlement.db";
            source.SetActive(true);
            _repo.LoadDatabase();
            Require(_repo.GetScene("站台") != null && _repo.GetScene("车厢") != null, "请先生成验收数据库");
            _state = gameObject.AddComponent<StoryStateStore>();
            gameObject.AddComponent<SceneConditionEvaluator>();
            gameObject.AddComponent<StoryEffectApplier>();
            _ui = gameObject.AddComponent<DialogueUI>();
            _ui.choiceContainer = new GameObject("选项").transform;
            _ui.choiceButtonPrefab = new GameObject("选择", typeof(RectTransform), typeof(Button));
            _manager = gameObject.AddComponent<DialogueManager>();
            var dispatcher = gameObject.AddComponent<SparkArcActionDispatcher>();
            dispatcher.handlers = new SparkArcActionHandler[] { this };
            dispatcher.fallbackToActName = false;
            dispatcher.RebuildEndpoints();
            DialogueEvents.OnDialogueEnd += () => _ends++;
            DialogueEvents.OnDialogueError += (scene, reason) => _errors++;

            Begin();
            foreach (var step in Drive(0, 0)) yield return step;
            Require(_errors == 0 && _cues.SequenceEqual(new[] { "gate", "green", "platform" }) &&
                    (int)_state.Get("tickets") == 1 && _state.HasPlayed("station"), "嵌套分支未正常返回或重复结算");
            _manager.StartScene("站台");
            Require(!_manager.isDialogueRunning && _ends == 1, "一次性条件未拦截重复进入");
            Debug.Log("SparkArc SDK 嵌套返回和一次性条件通过");

            Begin();
            foreach (var step in Drive(1)) yield return step;
            Require(_errors == 0 && _cues.SequenceEqual(new[] { "side", "train" }) &&
                    (int)_state.Get("tickets") == 1 && (int)_state.Get("rides") == 1 &&
                    _state.HasPlayed("train"), "跳转未先结算来源场景或错误返回父级");
            Debug.Log("SparkArc SDK 跳转与目标条件通过");

            Begin();
            yield return null;
            _manager.CancelDialogue();
            _manager.EndDialogue();
            Require(_ends == 1 && !_state.HasPlayed("station") && _state.Get("tickets") == null &&
                    !_ui.ContinueDialogue(), "取消后残留输入或写入效果");

            // 仅改动内存中的测试夹具。正常导出会在发布前拒绝这个缺失目标。
            _repo.GetScene("站台").dialogues[0]["opt"][1]["dia"][0]["next"] = "缺失站点";
            Begin();
            foreach (var step in Drive(1)) yield return step;
            Require(_errors == 1 && _cues.SequenceEqual(new[] { "side" }) && (int)_state.Get("tickets") == 1 &&
                    !_state.HasPlayed("train"), "失效跳转未报告错误或沿父级继续播放");
            Debug.Log("SparkArc SDK 取消和无效目标通过");

            _state.ClearState();
            _cues.Clear();
            var args = new[] { "unbound" };
            Require(!dispatcher.Dispatch(nameof(RecordCue), args) && _cues.Count == 0, "关闭回退后仍调用未绑定方法");
            dispatcher.fallbackToActName = true;
            Require(dispatcher.Dispatch(nameof(RecordCue), args) && _cues.SequenceEqual(args), "显式启用的同名回退失效");
            Debug.Log("SparkArc SDK 行为绑定通过");
        }
    }
}
#endif
