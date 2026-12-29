using System;
using System.IO;
using System.Security.Cryptography;
using System.Text;
using UnityEngine;
using Campaign = SparkArc.Portable.FogHarborSample.Campaign;

namespace SparkArc.Portable
{
    // 独立样例的手动书签。正式游戏由宿主统一保存世界与剧情。
    internal sealed class SampleBookmarks
    {
        private const int Limit = 4 * 1024 * 1024;
        private readonly string _source;
        private readonly string _folder;

        public SampleBookmarks(string source, string root)
        {
            _source = source;
            if (!string.IsNullOrEmpty(root))
                _folder = Path.Combine(root, "sparkarc-preview", Digest(Encoding.UTF8.GetBytes(source)));
        }

        private static string Digest(byte[] data)
        {
            using (var sha = SHA256.Create())
                return BitConverter.ToString(sha.ComputeHash(data)).Replace("-", "");
        }

        private static bool StorageError(Exception error) =>
            error is IOException || error is UnauthorizedAccessException || error is NotSupportedException ||
            error is System.Security.SecurityException || error is ArgumentException;

        public bool Save(Campaign game)
        {
            if (_folder == null) return false;
            try
            {
                var data = Encoding.UTF8.GetBytes(JsonUtility.ToJson(game));
                if (data.Length > Limit) return false;
                Directory.CreateDirectory(_folder);
                var name = DateTime.UtcNow.Ticks.ToString("D19", System.Globalization.CultureInfo.InvariantCulture)
                    + "-" + Guid.NewGuid().ToString("N");
                var temp = Path.Combine(_folder, name + ".pending");
                var hash = Digest(data);
                using (var file = new FileStream(temp, FileMode.CreateNew, FileAccess.Write, FileShare.None))
                    file.Write(data, 0, data.Length);
                try
                {
                    if (Digest(File.ReadAllBytes(temp)) != hash) return false;
                    File.Move(temp, Path.Combine(_folder, name + "-" + hash + ".json"));
                    return true;
                }
                finally
                {
                    if (File.Exists(temp)) File.Delete(temp);
                }
            }
            catch (Exception e) when (StorageError(e)) { return false; }
        }

        // 验证时不触发剧情动作。仅在候选会话完整恢复后让调用者替换当前局。
        public string Latest(SparkSession.Commit commit, out Campaign game, out SparkSession session)
        {
            game = null;
            session = null;
            const string failed = "书签无法读取，当前进度未改变。";
            const string empty = "这版故事还没有本机书签。";
            if (_folder == null) return failed;
            string[] files;
            try { files = Directory.GetFiles(_folder, "*.json"); }
            catch (DirectoryNotFoundException) { return empty; }
            catch (Exception e) when (StorageError(e)) { return failed; }

            Array.Sort(files, StringComparer.Ordinal);
            for (int i = files.Length-1; i >= 0; i--)
            {
                try
                {
                    var file = new FileInfo(files[i]);
                    if ((file.Attributes & FileAttributes.ReparsePoint) != 0 || file.Length > Limit) continue;
                    var data = File.ReadAllBytes(file.FullName);
                    if (!file.Name.EndsWith("-" + Digest(data) + ".json", StringComparison.Ordinal)) continue;
                    var saved = JsonUtility.FromJson<Campaign>(Encoding.UTF8.GetString(data));
                    var candidate = new SparkSession(commit);
                    if (saved == null || !candidate.Load(_source, saved.slot)) continue;
                    game = saved;
                    session = candidate;
                    return i == files.Length-1 ? "已回到上次留下的书签。" : "最新书签无法读取，已回到较早的书签。";
                }
                catch (Exception e) when (StorageError(e)) { continue; }
            }
            return files.Length == 0 ? empty : failed;
        }
    }
}
