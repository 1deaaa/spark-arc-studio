"""随独立终端分发的离线交付示例。工作流只需读取退出码和两个报告。"""
import argparse
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]

HINTS = {
    "route_ending_missing": "没有读到预定的结局",
    "route_stop_missing": "原本应该停住的路线通过了",
    "route_counters_mismatch": "背包或任务状态和预期不同",
    "route_action_mismatch": "发生的游戏动作与预期不同",
    "route_action_missing": "预期动作没有发生",
    "route_marks_mismatch": "剧情标记与预期不同",
    "route_choice_required": "到了新的分岔，请补选项",
    "route_entry_event": "还在等待游戏事件",
    "route_entry_blocked": "进入场景的条件没有满足",
    "source_mismatch": "交付文件与原稿版本不同",
    "missing_action": "宿主没有登记此动作",
    "duplicate_action": "宿主登记了重名动作",
    "argument_count": "动作参数数量不符",
    "argument_type": "动作参数类型不符",
}


def game(command, *args):
    run = subprocess.run([sys.executable, "-I", "-X", "utf8", ROOT, "game", command, *args, "--json"],
                         stdout=subprocess.PIPE, timeout=120)
    return run.returncode, json.loads(run.stdout)


def verify(source, host, folder, report):
    kit = folder / "delivery"
    code, result = game("init", "--source", source, "--output", kit)
    report["export"] = result
    if code:
        return code
    unity, godot = kit / "Unity/Assets", kit / "Godot"
    report["identical"] = all((unity / name).read_bytes() == (godot / name).read_bytes()
                              for name in ("story.json", "routes.json"))
    if not report["identical"]:
        return 5
    # 两端的同一份字节只走一次路线。对比的是作品声明与独立提供的宿主接口。
    code, check = game("check", "--package", unity / "story.json", "--source", kit / "source/story.arc",
                       "--routes", unity / "routes.json", "--manifest", host,
                       "--previous-manifest", kit / "source/actions.json")
    report["host"] = check
    return code


def summary(report):
    yield "剧情交付静态检查" + ("通过" if report["exit"] == 0 else "未通过")
    yield "未启动游戏引擎，未运行宿主代码。"
    if "error" in report:
        yield report["error"]
    if report.get("identical") is False:
        yield "两端的剧情包或路线文件不一致。"
    result = report.get("host", report.get("export", {}))
    if "error" in result:
        yield result["error"]["message"]
        return
    data = result.get("data", {})
    check = data.get("check", data)
    if not check:
        return
    if report.get("identical"):
        yield "Unity 与 Godot 的剧情包和路线文件一致。"
    routes = check["routes"]
    passed = sum(row["completed"] for row in routes)
    held = sum(bool(row.get("stopped")) and row["completed"] for row in routes)
    yield f"版本 {check['revision'][:12]} · 通过 {passed}/{len(routes)} 条路线，含 {held} 条如期停留。"
    for issue in check["issues"][:12]:
        where = [issue.get("route_id"), issue.get("action")]
        if issue.get("source_line"):
            where.append(f"原稿第 {issue['source_line']} 行")
        yield " · ".join(filter(None, [*where, HINTS.get(issue["code"], issue["code"])]))
    if len(check["issues"]) > 12:
        yield "其余问题见 report.json。"
    if impact := check.get("bindings"):
        yield impact["summary"]
        for row in impact["actions"][:8]:
            yield "核对动作 " + row["action"] + " · " + "、".join(row["after"]["scenes"][:4])
        if impact["retest"]:
            yield "建议复测 " + "、".join(impact["retest"][:12])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--host", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if not (ROOT / "__main__.py").is_file():
        parser.error("请使用解压后 sparkarc-cli/scripts 里的脚本")
    args.output.mkdir(parents=True, exist_ok=False)
    report = {"format": "sparkarc.game-ci.v1"}
    try:
        report["exit"] = verify(args.source, args.host, args.output, report)
    except (OSError, subprocess.TimeoutExpired, json.JSONDecodeError) as exc:
        report.update(exit=2, error="未取得完整交付结果，请检查终端环境和导出目录。")
        print(exc, file=sys.stderr)
    (args.output / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf8")
    # 稿件和动作名称来自贡献者，缩进每一行，避免在工作流摘要中渲染其链接和标记。
    lines = [line for item in summary(report) for line in item.splitlines()]
    (args.output / "summary.md").write_text("".join("    " + line + "\n" for line in lines), encoding="utf8")
    return report["exit"]


if __name__ == "__main__":
    raise SystemExit(main())
