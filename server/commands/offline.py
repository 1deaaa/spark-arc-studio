"""终端专用样本读取，服务端不接收本地路径。"""
import json
from pathlib import Path

from pydantic import TypeAdapter

from story.route_check import Route, Scenario, check_route
from .catalog import CheckRouteInput


def run_route(args: CheckRouteInput):
    root = Path(args.bundle).resolve(strict=True)

    def read(name: str) -> str:
        path = (root / name).resolve(strict=True)
        if path.parent != root or not path.is_file() or path.stat().st_size > 4_194_304:
            raise ValueError("样例文件无效")
        return path.read_text(encoding="utf-8-sig")

    manifest = Scenario.model_validate_json(read("manifest.json"))
    routes = TypeAdapter(list[Route]).validate_python(json.loads(read("routes.json")))
    selected = [route for route in routes if route.id == args.route]
    if len(selected) != 1:
        raise ValueError("路线缺失或重复")
    return check_route(read("story.arc"), manifest, selected[0], revision=args.revision, variant=args.variant)
