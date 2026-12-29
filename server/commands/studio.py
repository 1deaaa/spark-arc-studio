"""离线命令共用的工作台转换器入口，不执行用户目录下的脚本。"""
import json
from pathlib import Path

from story.game_package import PackageError


def compile_studio(payload: bytes, *, mode: str = "idea") -> dict:
    """终端和 Web 复用同一转换器，仅将正文作为标准输入。"""
    import os
    import subprocess

    root = Path(__file__).resolve().parents[2]
    script = root / "client/scripts/compile-idea.mjs"
    # 只在显式配置的绝对 PATH 目录查找，避免 Windows 默认优先运行作品目录下的同名文件。
    executable = "node.exe" if os.name == "nt" else "node"
    candidates = (Path(folder) / executable for folder in os.get_exec_path() if Path(folder).is_absolute())
    node = next((p for p in candidates if p.is_file() and os.access(p, os.X_OK)), None)
    if not node or not script.is_file() or script.resolve() != script:
        raise PackageError("请检查 Node.js 24 和随包发布的试演编译器")
    try:
        result = subprocess.run(
            [node, str(script), mode], cwd=script.parent, input=payload,
            env={k: v for k, v in os.environ.items() if k.upper() in {"SYSTEMROOT", "WINDIR", "LANG"}},
            capture_output=True, timeout=15,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise PackageError("试演编译器启动失败或超时，请检查 Node.js 24") from exc
    if mode == "proposal" and result.returncode == 4:
        raise PackageError("选项重复或超出范围，请逐字复制本次路线的 choices 首项，每项仅提交一次")
    if result.returncode == 3:
        raise PackageError("有幕次无法到达或所有路线都停在结局前，请核对连演的开局和入口")
    if result.returncode == 2:
        if mode == "series":
            raise PackageError("请检查三份系列设定的格式、系列名与模块重名")
        if mode == "proposal":
            raise PackageError("请检查改稿字段，每个 choice 必须是本次路线的首个选项且只能出现一次")
        raise PackageError("作品无法试演，请核对场景名、台词、选项和后续内容")
    if result.returncode:
        raise PackageError("试演编译器不可用，请核对 Node.js 24 和终端发行包")
    return json.loads(result.stdout)
