using System;
using System.IO;
using System.Collections.Generic;
using System.Security.Cryptography;
using System.Text;
using UnityEngine;
using SparkArc.Portable;

// 仅用于钟城隔离工程，放到 Assets/Editor。用宿主自己的背包和任务字段演示版本冲突。
public sealed class GuildHost
{
    [Serializable] private sealed class World
    {
        public int letters, silver, notices;
        public bool paid;
        public SparkSession.Slot slot;
    }

    private World _world = new World { letters = 2, silver = 40 };

    // 隔离工程中的单写者示例。每次提交只发布一个新文件，临时文件不算已提交。
    private readonly List<string> _evidence = new List<string>();
    private readonly string _root;
    private readonly string _json;

    private GuildHost(string root)
    {
        _root = root;
        _json = File.ReadAllText(Path.Combine(Application.dataPath, "story.json"));
    }

    private string Record(int version) => Path.Combine(_root, $"slot-{version}.json");

    private int Head()
    {
        if (!Directory.Exists(_root)) return 0;
        int latest = 0, count = 0;
        foreach (var path in Directory.GetFiles(_root, "slot-*.json"))
        {
            var name = Path.GetFileNameWithoutExtension(path);
            if (!int.TryParse(name.Substring(5), out var number) || number <= 0 || name != $"slot-{number}")
                throw new InvalidDataException("无法识别公会存档编号");
            latest = Math.Max(latest, number);
            count++;
        }
        if (count != latest) throw new InvalidDataException("公会存档缺少中间版本");
        return latest;
    }

    private static bool Consistent(World world, int version)
    {
        if (world?.slot?.version != version || world.slot.story?.counters == null ||
            world.slot.story.marks == null || world.notices < 0 || world.letters < 0 || world.silver < 0)
            return false;
        var counters = world.slot.story.counters;
        return counters.Length == 2 &&
            Array.Exists(counters, item => item?.key == "letter" && item.value == world.letters) &&
            Array.Exists(counters, item => item?.key == "coin" && item.value == world.silver) &&
            world.paid == (Array.IndexOf(world.slot.story.marks, "letter_paid") >= 0);
    }

    private bool Publish(int expected, World next)
    {
        try
        {
            Directory.CreateDirectory(_root);
            if (Head() != expected) return false;
            var temp = Path.Combine(_root, "pending");
            var data = JsonUtility.ToJson(next);
            using (var stream = new FileStream(temp, FileMode.Create, FileAccess.Write, FileShare.None))
            {
                var bytes = System.Text.Encoding.UTF8.GetBytes(data);
                stream.Write(bytes, 0, bytes.Length);
                stream.Flush(true);
            }
            if (File.ReadAllText(temp) != data) return false;
            File.Move(temp, Record(next.slot.version));
            return true;
        }
        catch (Exception ex) when (ex is IOException || ex is UnauthorizedAccessException)
        {
            Debug.LogWarning("公会存档未提交：" + ex.Message);
            return false;
        }
    }

    private SparkSession Restore(SparkSession.Commit write = null)
    {
        int version = Head();
        if (version == 0) throw new InvalidDataException("缺少公会存档");
        var world = JsonUtility.FromJson<World>(File.ReadAllText(Record(version)));
        var session = new SparkSession(write ?? Commit);
        if (!Consistent(world, version) || !session.Load(_json, world.slot))
            throw new InvalidDataException("公会存档损坏或剧情版本已变化");
        _world = world;
        return session;
    }

    private bool Commit(int expected, SparkSession.Slot next, SparkStory.Command[] commands)
    {
        if ((_world.slot?.version ?? 0) != expected) return false;
        var candidate = new World { slot = next, notices = _world.notices };
        foreach (var item in next.story.counters)
        {
            switch (item.key)
            {
                case "letter": candidate.letters = item.value; break;
                case "coin": candidate.silver = item.value; break;
                default: return false;
            }
        }
        if (candidate.letters < 0 || candidate.silver < 0) return false;
        candidate.paid = Array.IndexOf(next.story.marks, "letter_paid") >= 0;
        foreach (var command in commands)
        {
            if (command.name != "notice" || command.args.Length != 1) return false;
            candidate.notices++;
        }
        if (!Consistent(candidate, expected + 1) || !Publish(expected, candidate)) return false;
        // 写入成功才计入宿主证据。新台词发出动作，刚离开的台词结算背包。
        int delivered = candidate.notices - _world.notices;
        if (delivered > 0) _evidence.Add($"action:{next.story.at}:{delivered}");
        int changed = (candidate.silver != _world.silver ? 1 : 0) + (candidate.letters != _world.letters ? 1 : 0);
        if (changed > 0) _evidence.Add($"state:{_world.slot.story.at}:{changed}");
        _world = candidate;
        return true;
    }

    private void DepositLetter()
    {
        var current = new SparkSession(Commit);
        var inventory = new[] {
            new SparkStory.Counter { key = "letter", value = _world.letters },
            new SparkStory.Counter { key = "coin", value = _world.silver }
        };
        if (!current.Start(_json, inventory) || !current.Advance(0) || !current.Advance() ||
            _world.notices != 1 || _world.silver != 40 || !current.Advance(0))
            throw new InvalidDataException("交信或结算时机错误");
    }

    private void SettleReward()
    {
        var current = Restore();
        // 两个实例分别读盘，旧实例的内存版本仍匹配，只能由磁盘上的版本拒写。
        var stale = new GuildHost(_root).Restore();
        if (_world.paid || _world.silver != 40 || _world.notices != 1 ||
            !current.Advance() || stale.Advance() ||
            current.PendingReason != "played" || stale.Version != current.Version - 1)
            throw new InvalidDataException("旧游标未被拒绝");
    }

    // 模拟存档已经发布，但成功回执未送达。旧会话不能凭失败返回值再发一次奖励。
    private void CheckLostAck()
    {
        var stale = new GuildHost(_root).Restore();
        var current = Restore((expected, slot, commands) =>
        {
            if (!Commit(expected, slot, commands))
                throw new InvalidDataException("未能发布结算存档");
            return false;
        });
        int before = current.Version;
        if (current.Advance() || current.Version != before || Head() != before + 1 ||
            stale.Advance() || Head() != before + 1)
            throw new InvalidDataException("回执丢失后重复结算或错误推进游标");
        new GuildHost(_root).CheckReward();
    }

    private void CheckReward()
    {
        var restored = Restore();
        if (restored.PendingReason != "played" ||
            restored.Resume() || _world.letters != 1 || _world.silver != 45 || !_world.paid || _world.notices != 1)
            throw new InvalidDataException("游戏背包或任务恢复错误");
    }

    private static string Root => Path.Combine(Path.GetDirectoryName(Application.dataPath), ".sparkarc-guild");

    public static void Deposit()
    {
        new GuildHost(Root).DepositLetter();
        Debug.Log("SparkArc GuildHost deposit OK");
    }

    public static void Settle()
    {
        new GuildHost(Root).SettleReward();
        Debug.Log("SparkArc GuildHost settle OK");
    }

    public static void Verify()
    {
        new GuildHost(Root).CheckReward();
        Debug.Log("SparkArc GuildHost OK letters=1 silver=45 paid=true notices=1");
    }

    public static void Run()
    {
        var root = Root + "-" + Guid.NewGuid().ToString("N");
        var host = new GuildHost(root);
        host.DepositLetter();
        var current = host.Restore();
        int expected = current.Version;
        // 用同名目录模拟临时文件无法创建。拒写后不消费游标，重新读盘再结算。
        var obstacle = Path.Combine(root, "pending");
        Directory.CreateDirectory(obstacle);
        if (current.Advance() || current.Version != expected || host.Head() != expected ||
            host._world.silver != 40 || host._world.paid)
            throw new InvalidDataException("拒写时推进了剧情或奖励");
        host._evidence.Add($"rejected:{host._world.slot.story.at}:0");
        Directory.Delete(obstacle);
        host.CheckLostAck();

        // 故障注入仅在本次生成的临时槽进行，禁止回退到旧版本继续发奖。
        File.WriteAllText(host.Record(host.Head() + 1), "{}");
        bool rejected = false;
        try { host.Restore(); }
        catch (InvalidDataException) { rejected = true; }
        if (!rejected) throw new InvalidDataException("损坏存档未被拒绝");
        using (var sha = SHA256.Create())
        {
            string digest = BitConverter.ToString(sha.ComputeHash(Encoding.UTF8.GetBytes(host._json))).Replace("-", "").ToLowerInvariant();
            Debug.Log("SparkArc.LostAck.v1 Unity " + digest);
            Debug.Log("SparkArc.Host.v1 Unity " + digest + " " + string.Join(" ", host._evidence));
        }
        Debug.Log("SparkArc GuildHost OK letters=1 silver=45 paid=true notices=1");
    }
}
