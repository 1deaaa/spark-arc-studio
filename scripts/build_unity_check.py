"""通过正常的 Unity 导出链路，为独立验证工程生成专用数据库。"""
import argparse
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "presenter/UnitySDK/Examples/RuntimeChecks/settlement.arc"


def build() -> bytes:
    from core import utils
    from core.character_store import write_character_records
    from story.importer import import_project_stories_to_db

    with TemporaryDirectory() as temp, patch.object(utils, "USERDATA_ROOT", temp):
        owner, project = "1", "验收"
        folder = Path(utils.ensure_project_stories_directory(owner, project))
        write_character_records(owner, project, {})
        (folder / SOURCE.name).write_bytes(SOURCE.read_bytes())
        bindings = [{"act_name": "cue", "func_name": "RecordCue", "act_args": {"label": "gate"}}]
        (folder.parent / "action_bindings.json").write_text(json.dumps(bindings), encoding="utf-8")
        result = import_project_stories_to_db(owner, project, target="unity")
        if result["scenes"] != 2:
            raise ValueError("验收场景数量不符")
        return Path(result["db_path"]).read_bytes()


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT / "server"))
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="新建的验收数据库文件")
    output = parser.parse_args().output
    content = build()
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("xb") as handle:
        handle.write(content)
