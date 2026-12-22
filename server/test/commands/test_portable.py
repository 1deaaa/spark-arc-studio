"""在不含服务源码的工作目录运行发布包。"""
import hashlib
import json
import os
import subprocess
import sys
import zipfile
from pathlib import Path

from commands.catalog import COMMANDS

BUILD = Path(__file__).resolve().parents[3] / "scripts/build_cli.py"


def test_portable_distribution(tmp_path):
    target = tmp_path / "portable.zip"
    second = tmp_path / "again.zip"
    for path in (target, second):
        subprocess.run([sys.executable, "-I", str(BUILD), str(path)], check=True, cwd=tmp_path, timeout=30)
    assert target.read_bytes() == second.read_bytes()
    with zipfile.ZipFile(target) as package:
        assert not any(part in name for name in package.namelist()
                       for part in ("_userdata", "/agents/", "routes_files", ".env", "__pycache__", "credentials"))
        package.extractall(tmp_path)
    root = tmp_path / "sparkarc-cli"
    hashes = json.loads((root / "SHA256.json").read_bytes())
    assert all(hashlib.sha256((root / name).read_bytes()).hexdigest() == digest for name, digest in hashes.items())
    sample = root / "client/src/examples/fog-harbor"
    env = {k: v for k, v in os.environ.items() if k.upper() in {"SYSTEMROOT", "PATH", "TEMP", "TMP", "WINDIR"}}

    def invoke(*args, code=0):
        result = subprocess.run([sys.executable, "-I", "-X", "utf8", str(root), *args],
                                capture_output=True, cwd=tmp_path, env=env, timeout=30)
        assert result.returncode == code, result.stderr.decode("utf8", "replace")
        return json.loads(result.stdout)

    assert invoke("capabilities") == [cmd.describe() for cmd in COMMANDS.values()]
    assert invoke("schema", "work.search") == COMMANDS["work.search"].describe()
    assert invoke("project", "list", "--json", code=3)["error"]["code"] == "auth_required"
    assert invoke("skill", "read", "--topic", "novel", "--json")["data"]
    assert invoke("bench", "run", "--json")["data"]["cases"]
    rows = invoke("adapt", "compare", "--input", str(sample / "adaptation.json"), "--json", code=5)["data"]["decisions"]
    assert [row["action"] for row in rows] == ["preview", "preserve", "preserve"]
    assert rows[-1]["locked"] and rows[-1]["review_after"] == [rows[0]["target"]]
    assert invoke("novel", "preview", "--file", str(sample / "novel.md"), "--json")["data"]["chapters"]
    args = ("check", "route", "--bundle", str(sample), "--route", "B2", "--revision", "fog-1", "--json")
    assert invoke(*args, "--variant", "broken", code=5)["data"]["findings"]
    assert invoke(*args, "--variant", "fixed")["data"]["findings"]
    assert invoke("game", "build", "--file", str(sample / "story.arc"), "--output", "bundle.json", "--json")["data"]
    assert (tmp_path / "bundle.json").is_file()
    checked = invoke("game", "check", "--package", "bundle.json", "--manifest",
                     str(root / "presenter/Portable/actions.json"), "--routes", str(sample / "routes.json"), "--json")["data"]
    assert checked["issues"] == []
    assert [row["id"] for row in checked["routes"] if row["completed"]] == ["A", "B1", "B2", "C"]

def test_reference_examples_parse_and_match_catalog(capsys):
    from commands.__main__ import build_parser, main
    from commands.catalog import PROPOSE

    parser = build_parser()
    assert main(["reference"]) == 0
    reference = capsys.readouterr().out
    for command in COMMANDS.values():
        args = command.describe()["example_argv"]
        parsed = parser.parse_args(args)
        assert parsed.name == command.name and parsed.json
        assert " ".join(args) in reference
        if command.mcp_name:
            assert f"control_{command.mcp_name}" in reference
        if command == PROPOSE:
            assert parsed.dry_run
        if "input" not in command.arguments.model_fields:
            command.arguments.model_validate({
                k: vars(parsed)[k] for k in command.arguments.model_fields if k in vars(parsed)
            })
