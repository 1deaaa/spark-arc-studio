"""Web 播放器专用演出资源 manifest 与资产文件管理。

``presentation`` 节点及其资产不属于 Unity SDK 协议。Unity 导出统一依据
manifest 的 ``ignore.unity.nodeKeys`` 忽略整个节点字段。
"""

from __future__ import annotations

from collections import Counter
from contextlib import contextmanager
import hashlib
import json
import os
import shutil
import threading
import tempfile
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from core.json_state import load_json_file, save_json_file_atomic
from core.manuscript_lock import manuscript_lock
from core.utils import get_project_path


_WEB_DIGESTS = "web_image_digests.json"
MANIFEST_FILENAME = "presentation_manifest.json"
ASSET_ROOT = "assets/presentation"
BACKGROUND_DIR = f"{ASSET_ROOT}/backgrounds"
SPRITE_DIR = f"{ASSET_ROOT}/sprites"
ILLUSTRATION_DIR = f"{ASSET_ROOT}/illustrations"

ASSET_KIND_CONFIG = {
    "background": {
        "prefix": "bg",
        "dir": BACKGROUND_DIR,
    },
    "character_sprite": {
        "prefix": "sprite",
        "dir": SPRITE_DIR,
    },
    "scene_illustration": {
        "prefix": "ill",
        "dir": ILLUSTRATION_DIR,
    },
    "style_reference": {
        "prefix": "style",
        "dir": f"{ASSET_ROOT}/references",
    },
    "scene_reference": {
        "prefix": "scene_ref",
        "dir": f"{ASSET_ROOT}/references",
    },
}

MAX_IMAGE_BYTES = 25 * 1024 * 1024
SUPPORTED_IMAGE_TYPES = {
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/webp": ".webp",
}

_MANIFEST_LOCK = threading.RLock()


@contextmanager
def runtime_lock(root: str):
    """导出运行库与修改演出资源共用项目锁，跨进程互斥，进程内允许嵌套读取清单。"""
    with manuscript_lock(root, "runtime"), _MANIFEST_LOCK:
        yield


class PresentationAssetError(ValueError):
    """演出资源写入或读取失败。"""


class SpriteConflict(PresentationAssetError):
    """接收候选时，人物或立绘已发生变化。"""


def missing_sprite_roles(characters: dict[str, str], assets: dict) -> list[dict[str, str]]:
    """传入完整普通角色表。旧姓名绑定只在可唯一辨认时计入。"""
    counts = Counter(characters.values())
    covered = set()
    for asset in assets.values():
        if isinstance(asset, dict) and asset.get("type") == "character_sprite":
            raw = asset.get("characterId")
            key = str(raw if raw is not None else "").strip()
            if key:
                covered.add(str(int(key)) if key.isascii() and key.isdigit() and len(key) <= 20 else key)
    return [{"id": cid, "name": name} for cid, name in characters.items()
            if cid not in covered and (name not in covered or name.isdecimal() or counts[name] > 1)]


def verify_sprite_png(data: bytes) -> tuple[int, int]:
    from io import BytesIO
    from PIL import Image

    if len(data) > MAX_IMAGE_BYTES:
        raise PresentationAssetError("立绘超过大小限制")
    try:
        with Image.open(BytesIO(data), formats=["PNG"]) as image:
            if image.width * image.height > 24_000_000 or image.is_animated:
                raise PresentationAssetError("立绘仅接受 2400 万像素以内的静态图")
            low, high = image.convert("RGBA").getchannel("A").getextrema()
            if low == 255:
                raise PresentationAssetError("立绘没有透明区域")
            if high == 0:
                raise PresentationAssetError("立绘完全透明，没有可见主体")
            return image.size
    except PresentationAssetError:
        raise
    except (Image.DecompressionBombError, OSError, ValueError, SyntaxError) as exc:
        raise PresentationAssetError("请检查立绘 PNG 文件") from exc


def empty_manifest() -> dict[str, Any]:
    """返回 Web 专用 manifest 默认结构，并声明 Unity 的统一忽略边界。"""
    return {
        "schema": "sparkarc.presentation.v2",
        "version": 2,
        "targets": ["web"],
        "ignore": {
            "unity": {
                "actKeys": [],
                "nodeKeys": ["presentation", "show"],
                "assetTargets": ["web"],
            }
        },
        "assets": {},
        "runtime": {
            "web": {
                "cueBindings": {
                    "bg": {
                        "type": "background",
                        "fallback": "ambient",
                    },
                    "sprite": {
                        "type": "character_sprite",
                        "fallback": "hidden",
                    },
                    "illustration": {
                        "type": "scene_illustration",
                        "fallback": "background_and_sprite",
                    }
                }
            }
        },
    }


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _merge_manifest_defaults(default: Any, value: Any) -> Any:
    """递归补全 manifest 默认字段，同时保留用户自定义字段和值。"""
    if not isinstance(default, dict):
        return value
    if not isinstance(value, dict):
        return default

    merged = dict(default)
    for key, current in value.items():
        if key in default:
            merged[key] = _merge_manifest_defaults(default[key], current)
        else:
            merged[key] = current
    return merged


def _project_root(user_id: str, project_name: str) -> str:
    return get_project_path(str(user_id), project_name)


def _manifest_path(root: str) -> str:
    return os.path.join(root, MANIFEST_FILENAME)


def _snapshot_sidecar_dir(snapshot_path: str) -> str:
    base = os.path.splitext(os.path.basename(snapshot_path))[0]
    return os.path.join(os.path.dirname(snapshot_path), f"{base}_presentation")


def snapshot_sidecar_dir(snapshot_path: str) -> str:
    """返回快照对应的演出资源 sidecar 目录。"""
    return _snapshot_sidecar_dir(snapshot_path)


def _safe_join(root: str, rel_path: str) -> str:
    root_abs = os.path.abspath(root)
    normalized = str(rel_path or "").replace("\\", "/").lstrip("/")
    if not normalized or normalized.startswith("../") or "/../" in f"/{normalized}/":
        raise PresentationAssetError("资源路径非法")
    path = os.path.abspath(os.path.join(root_abs, normalized))
    if os.path.commonpath([root_abs, path]) != root_abs:
        raise PresentationAssetError("资源路径越界")
    return path


def _safe_presentation_asset_path(root: str, rel_path: str) -> str:
    normalized = str(rel_path or "").replace("\\", "/").lstrip("/")
    if not normalized.startswith(f"{ASSET_ROOT}/"):
        raise PresentationAssetError("只能访问演出资源目录")
    return _safe_join(root, normalized)


def detect_image_type(data: bytes, content_type: Optional[str]) -> tuple[str, str]:
    declared = str(content_type or "").split(";")[0].strip().lower()
    if declared in SUPPORTED_IMAGE_TYPES:
        return declared, SUPPORTED_IMAGE_TYPES[declared]
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png", ".png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg", ".jpg"
    if data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        return "image/webp", ".webp"
    raise PresentationAssetError("仅支持 PNG、JPEG 或 WebP 图片")


def load_manifest_from_root(root: str, *, strict: bool = False) -> dict[str, Any]:
    """从项目或快照根目录读取 manifest。"""
    with _MANIFEST_LOCK:
        path = _manifest_path(root)
        if strict and os.path.lexists(path) and (not os.path.isfile(path) or os.path.realpath(path) != os.path.abspath(path)):
            raise PresentationAssetError("演出清单不可读")
        if not os.path.isfile(path):
            return empty_manifest()
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception:
            if strict:
                raise PresentationAssetError("演出清单不可读")
            return empty_manifest()
        if strict and (not isinstance(data, dict) or not isinstance(data.get("assets", {}), dict)):
            raise PresentationAssetError("演出资源清单格式错误")
        if not isinstance(data, dict):
            return empty_manifest()
        manifest = _merge_manifest_defaults(empty_manifest(), data)
        manifest["schema"] = "sparkarc.presentation.v2"
        manifest["version"] = 2
        if not isinstance(manifest.get("assets"), dict):
            manifest["assets"] = {}
        if not isinstance(manifest.get("targets"), list):
            manifest["targets"] = ["web"]
        if not isinstance(manifest.get("ignore"), dict):
            manifest["ignore"] = empty_manifest()["ignore"]
        if not isinstance(manifest.get("runtime"), dict):
            manifest["runtime"] = empty_manifest()["runtime"]
        else:
            web_runtime = manifest["runtime"].get("web")
            if not isinstance(web_runtime, dict):
                web_runtime = empty_manifest()["runtime"]["web"]
                manifest["runtime"]["web"] = web_runtime
            web_runtime.pop("actBindings", None)
        return manifest


def get_project_background_catalog(user_id: str, project_name: str) -> list[dict[str, str]]:
    """返回可供编辑器与 Scriptwriter 绑定的项目背景白名单。"""
    manifest = load_project_manifest(user_id, project_name)
    assets = manifest.get("assets") if isinstance(manifest, dict) else {}
    if not isinstance(assets, dict):
        return []
    result: list[dict[str, str]] = []
    for asset_id, asset in assets.items():
        if (
            not isinstance(asset, dict)
            or asset.get("type") != "background"
            or asset.get("library") is not True
        ):
            continue
        normalized_id = str(asset.get("id") or asset_id or "").strip()
        if not normalized_id:
            continue
        result.append({
            "id": normalized_id,
            "title": str(asset.get("title") or normalized_id).strip(),
        })
    return sorted(result, key=lambda item: (item["title"], item["id"]))


def save_manifest_to_root(root: str, manifest: dict[str, Any]) -> None:
    """以原子替换方式保存 manifest，避免并发读取半写入 JSON。"""
    with _MANIFEST_LOCK:
        os.makedirs(root, exist_ok=True)
        payload = manifest if isinstance(manifest, dict) else empty_manifest()
        path = _manifest_path(root)
        temporary_path = f"{path}.{uuid.uuid4().hex}.tmp"
        try:
            with open(temporary_path, "w", encoding="utf-8") as f:
                json.dump(payload, f, ensure_ascii=False, indent=2)
                f.flush()
                os.fsync(f.fileno())
            os.replace(temporary_path, path)
        finally:
            if os.path.exists(temporary_path):
                os.remove(temporary_path)


def get_ignored_act_keys(manifest: dict[str, Any], target: str) -> set[str]:
    """读取指定运行目标应忽略的 act 键。"""
    target_key = str(target or "").strip().lower()
    if not target_key:
        return set()
    ignore = manifest.get("ignore") if isinstance(manifest, dict) else None
    target_rules = ignore.get(target_key) if isinstance(ignore, dict) else None
    raw_keys = target_rules.get("actKeys") if isinstance(target_rules, dict) else []
    if not isinstance(raw_keys, list):
        return set()
    return {str(key).strip() for key in raw_keys if str(key).strip()}


def get_ignored_node_keys(manifest: dict[str, Any], target: str) -> set[str]:
    """读取指定运行目标应忽略的节点级字段。"""
    target_key = str(target or "").strip().lower()
    if not target_key:
        return set()
    ignore = manifest.get("ignore") if isinstance(manifest, dict) else None
    target_rules = ignore.get(target_key) if isinstance(ignore, dict) else None
    raw_keys = target_rules.get("nodeKeys") if isinstance(target_rules, dict) else []
    if not isinstance(raw_keys, list):
        return set()
    return {str(key).strip() for key in raw_keys if str(key).strip()}


def filter_act_for_target(act: Optional[dict[str, Any]], manifest: dict[str, Any], target: str) -> dict[str, Any]:
    """按 manifest 规则过滤 act，供 Unity 等目标复用。"""
    if not isinstance(act, dict) or not act:
        return {}
    ignored_keys = get_ignored_act_keys(manifest, target)
    if not ignored_keys:
        return dict(act)
    return {key: value for key, value in act.items() if key not in ignored_keys}


def load_project_manifest(user_id: str, project_name: str) -> dict[str, Any]:
    """读取项目演出资源 manifest。"""
    return load_manifest_from_root(_project_root(user_id, project_name))


def upload_presentation_asset(
    *,
    user_id: str,
    project_name: str,
    asset_type: str,
    data: bytes,
    filename: str = "",
    content_type: Optional[str] = None,
    title: str = "",
    source: str = "upload",
    prompt: str = "",
    metadata: Optional[dict[str, Any]] = None,
    expected_missing_name: str | None = None,
) -> dict[str, Any]:
    """写入 Web 播放器专用演出图片资产，并注册到 manifest。"""
    if not data:
        raise PresentationAssetError("图片内容为空")
    if len(data) > MAX_IMAGE_BYTES:
        raise PresentationAssetError("图片不能超过 25MB")
    kind = str(asset_type or "").strip()
    config = ASSET_KIND_CONFIG.get(kind)
    if not config:
        raise PresentationAssetError(f"不支持的演出资源类型: {asset_type}")

    if expected_missing_name is not None:
        if kind != "character_sprite":
            raise PresentationAssetError("仅支持补交角色立绘")
        verify_sprite_png(data)
        content_type = "image/png"
    mime_type, ext = detect_image_type(data, content_type)
    root = _project_root(user_id, project_name)
    with runtime_lock(root):
        manifest = load_manifest_from_root(root, strict=expected_missing_name is not None)
        if expected_missing_name is not None:
            # 选图和提交可能相隔很久。与立绘写入共用项目锁，防止并发补交抢占默认图。
            from core.character_store import existing_character_records
            cid = (metadata or {}).get("characterId", "")
            records = existing_character_records(user_id, project_name)
            names = {key: row["name"] for key, row in records.items() if int(key) >= 0}
            if (not cid.isascii() or not cid.isdecimal() or not expected_missing_name.strip()
                    or records.get(cid, {}).get("name") != expected_missing_name
                    or not any(row["id"] == cid for row in missing_sprite_roles(names, manifest["assets"]))):
                raise SpriteConflict("角色已变更或已有立绘，请刷新后核对")
        asset_id = f"{config['prefix']}_{uuid.uuid4().hex[:12]}"
        rel_path = f"{config['dir']}/{asset_id}{ext}"
        abs_path = _safe_join(root, rel_path)
        os.makedirs(os.path.dirname(abs_path), exist_ok=True)
        temporary_path = f"{abs_path}.{uuid.uuid4().hex}.tmp"
        try:
            with open(temporary_path, "wb") as f:
                f.write(data)
                f.flush()
                os.fsync(f.fileno())
            os.replace(temporary_path, abs_path)
        finally:
            if os.path.exists(temporary_path):
                os.remove(temporary_path)

        clean_title = str(title or "").strip() or os.path.splitext(os.path.basename(filename or ""))[0] or asset_id
        asset = {
            "id": asset_id,
            "type": kind,
            "targets": ["web"],
            "source": source,
            "title": clean_title,
            "path": rel_path,
            "mimeType": mime_type,
            "prompt": str(prompt or "").strip(),
            "createdAt": _now_iso(),
        }
        if metadata:
            for key, value in metadata.items():
                if value is not None:
                    asset[key] = value
        manifest.setdefault("assets", {})[asset_id] = asset
        try:
            save_manifest_to_root(root, manifest)
        except Exception:
            if os.path.isfile(abs_path):
                os.remove(abs_path)
            raise
        return dict(asset)


def update_presentation_asset_metadata(
    user_id: str,
    project_name: str,
    asset_id: str,
    metadata: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, Any]]:
    """在 manifest 临界区内更新单个资产元数据，并返回资产与完整 manifest。"""
    clean_asset_id = str(asset_id or "").strip()
    if not clean_asset_id:
        raise PresentationAssetError("缺少演出资源 ID")
    root = _project_root(user_id, project_name)
    with runtime_lock(root):
        manifest = load_manifest_from_root(root)
        assets = manifest.setdefault("assets", {})
        current = assets.get(clean_asset_id) if isinstance(assets, dict) else None
        if not isinstance(current, dict):
            raise PresentationAssetError(f"演出资源不存在: {clean_asset_id}")
        updated = dict(current)
        for key, value in (metadata or {}).items():
            if value is not None:
                updated[key] = value
        assets[clean_asset_id] = updated
        save_manifest_to_root(root, manifest)
        return dict(updated), manifest


def remove_presentation_asset(
    user_id: str,
    project_name: str,
    asset_id: str,
    *,
    expected_source: Optional[str] = None,
) -> bool:
    """删除一次未提交成功的演出资产，并保持 manifest 与文件同步。"""
    clean_asset_id = str(asset_id or "").strip()
    if not clean_asset_id:
        return False
    root = _project_root(user_id, project_name)
    with runtime_lock(root):
        manifest = load_manifest_from_root(root)
        assets = manifest.setdefault("assets", {})
        current = assets.get(clean_asset_id) if isinstance(assets, dict) else None
        if not isinstance(current, dict):
            return False
        if expected_source and str(current.get("source") or "").strip() != expected_source:
            return False

        rel_path = str(current.get("path") or "").strip()
        asset_path = _safe_presentation_asset_path(root, rel_path) if rel_path else ""
        assets.pop(clean_asset_id, None)
        try:
            save_manifest_to_root(root, manifest)
            if asset_path and os.path.isfile(asset_path) and not os.path.islink(asset_path):
                os.remove(asset_path)
        except Exception:
            assets[clean_asset_id] = current
            save_manifest_to_root(root, manifest)
            raise
        return True


def _valid_focus(x: object, y: object) -> bool:
    return all(type(value) in (int, float) and 0 <= value <= 1 for value in (x, y))


def upload_background_asset(
    *,
    user_id: str,
    project_name: str,
    data: bytes,
    filename: str = "",
    content_type: Optional[str] = None,
    title: str = "",
    source: str = "upload",
    prompt: str = "",
    library: bool = False,
    focus_x: float | None = None,
    focus_y: float | None = None,
) -> dict[str, Any]:
    """写入背景及可选的相对构图点。原图保留完整像素。"""
    metadata: dict[str, Any] = {"library": True} if library else {}
    if focus_x is not None or focus_y is not None:
        if not _valid_focus(focus_x, focus_y):
            raise PresentationAssetError("背景构图点需同时提供横、纵坐标，范围为 0 到 1")
        metadata["focus"] = {"x": focus_x, "y": focus_y}
    return upload_presentation_asset(
        user_id=user_id,
        project_name=project_name,
        asset_type="background",
        data=data,
        filename=filename,
        content_type=content_type,
        title=title,
        source=source,
        prompt=prompt,
        metadata=metadata,
    )


def upload_character_sprite_asset(
    *,
    user_id: str,
    project_name: str,
    data: bytes,
    filename: str = "",
    content_type: Optional[str] = None,
    title: str = "",
    source: str = "upload",
    prompt: str = "",
    character_id: str = "",
    expression: str = "default",
    matting: Optional[dict[str, Any]] = None,
    expected_missing_name: str | None = None,
) -> dict[str, Any]:
    """写入角色立绘资产，并注册到 manifest。"""
    clean_character_id = str(character_id or "").strip()
    clean_expression = str(expression or "default").strip() or "default"
    metadata: dict[str, Any] = {
        "characterId": clean_character_id,
        "expression": clean_expression,
    }
    if matting:
        metadata["matting"] = dict(matting)
    return upload_presentation_asset(
        user_id=user_id,
        project_name=project_name,
        asset_type="character_sprite",
        expected_missing_name=expected_missing_name,
        data=data,
        filename=filename,
        content_type=content_type,
        title=title,
        source=source,
        prompt=prompt,
        metadata=metadata,
    )


def upload_scene_illustration_asset(
    *,
    user_id: str,
    project_name: str,
    data: bytes,
    filename: str = "",
    content_type: Optional[str] = None,
    title: str = "",
    source: str = "upload",
    prompt: str = "",
    scene_name: str = "",
    node_id: str = "",
) -> dict[str, Any]:
    """写入完整场景插图，并记录其创作定位。"""
    return upload_presentation_asset(
        user_id=user_id,
        project_name=project_name,
        asset_type="scene_illustration",
        data=data,
        filename=filename,
        content_type=content_type,
        title=title,
        source=source,
        prompt=prompt,
        metadata={
            "sceneName": str(scene_name or "").strip(),
            "nodeId": str(node_id or "").strip(),
        },
    )


def get_project_asset_path(user_id: str, project_name: str, rel_path: str) -> str:
    """返回项目演出资产绝对路径，并做目录边界检查。"""
    return _safe_presentation_asset_path(_project_root(user_id, project_name), rel_path)


def get_snapshot_asset_path(snapshot_path: str, rel_path: str) -> str:
    """返回快照演出资产绝对路径，并做目录边界检查。"""
    return _safe_presentation_asset_path(_snapshot_sidecar_dir(snapshot_path), rel_path)


def image_digest(path: str) -> str:
    with open(path, "rb") as stream:
        digest = hashlib.sha256()
        for chunk in iter(lambda: stream.read(262144), b""):
            digest.update(chunk)
        return digest.hexdigest()


def snapshot_image_digests(snapshot: str, *, strict: bool = False) -> dict:
    path = os.path.join(_snapshot_sidecar_dir(snapshot), _WEB_DIGESTS)
    if strict and os.path.lexists(path):
        if os.path.realpath(path) != os.path.abspath(path):
            raise PresentationAssetError("封存记录不可读")
        with open(path, encoding="utf-8") as stream:
            values = json.load(stream)
        if not isinstance(values, dict):
            raise PresentationAssetError("封存记录不可读")
        return values
    return load_json_file(path, dict)


def image_origin(asset: dict) -> str:
    source = asset.get("source")
    return source if source in ("upload", "ai") else "unknown"


def seal_web_images(snapshot_path: str) -> None:
    sidecar = _snapshot_sidecar_dir(snapshot_path)
    # 只在封存时读取已复制的 Web 画面。独立存放，恢复原稿时不会带入过期摘要。
    digests = {}
    for asset in player_manifest(snapshot_path)["assets"].values():
        rel = asset["path"]
        if rel in digests:
            continue
        try:
            path = get_snapshot_asset_path(snapshot_path, rel)
            if os.path.isfile(path):
                digests[rel] = image_digest(path)
        except (OSError, PresentationAssetError):
            continue
    if digests:
        save_json_file_atomic(os.path.join(sidecar, _WEB_DIGESTS), digests)


def copy_presentation_snapshot(user_id: str, project_name: str, snapshot_path: str) -> Optional[str]:
    """把项目演出 manifest 与资产目录复制到快照 sidecar。"""
    with _MANIFEST_LOCK:
        project_root = _project_root(user_id, project_name)
        source_manifest = _manifest_path(project_root)
        source_assets = os.path.join(project_root, ASSET_ROOT.replace("/", os.sep))

        if not os.path.isfile(source_manifest) and not os.path.isdir(source_assets):
            return None

        sidecar = _snapshot_sidecar_dir(snapshot_path)
        if os.path.isdir(sidecar):
            shutil.rmtree(sidecar)
        os.makedirs(sidecar, exist_ok=True)

        if os.path.isfile(source_manifest):
            shutil.copy2(source_manifest, _manifest_path(sidecar))
        else:
            save_manifest_to_root(sidecar, empty_manifest())

        if os.path.isdir(source_assets):
            target_assets = os.path.join(sidecar, ASSET_ROOT.replace("/", os.sep))
            os.makedirs(os.path.dirname(target_assets), exist_ok=True)
            shutil.copytree(source_assets, target_assets, dirs_exist_ok=True)

        seal_web_images(snapshot_path)
        return sidecar


def restore_presentation_snapshot(user_id: str, project_name: str, snapshot_path: str) -> bool:
    """恢复快照 sidecar 中的演出 manifest 与资产目录。

    返回 ``False`` 表示该快照创建于演出资源 sidecar 引入之前；这种情况保留
    旧版本的数据库恢复行为。存在 sidecar 时则整体替换当前演出资源，避免
    ARC 中的 ``presentation`` 资产 ID 与当前 manifest 发生错配。
    """
    sidecar = _snapshot_sidecar_dir(snapshot_path)
    if not os.path.isdir(sidecar):
        return False

    source_manifest = _manifest_path(sidecar)
    if not os.path.isfile(source_manifest):
        raise PresentationAssetError("演出资源快照缺少 manifest")

    project_root = _project_root(user_id, project_name)
    if not os.path.isdir(project_root):
        raise PresentationAssetError("项目目录不存在")

    def remove_path(path: str) -> None:
        if os.path.isdir(path) and not os.path.islink(path):
            shutil.rmtree(path)
        elif os.path.lexists(path):
            os.remove(path)

    with runtime_lock(project_root):
        staging_root = tempfile.mkdtemp(prefix=".presentation-restore-", dir=project_root)
        backup_root = tempfile.mkdtemp(prefix=".presentation-backup-", dir=project_root)
        target_manifest = _manifest_path(project_root)
        target_assets = os.path.join(project_root, ASSET_ROOT.replace("/", os.sep))
        staged_manifest = _manifest_path(staging_root)
        staged_assets = os.path.join(staging_root, ASSET_ROOT.replace("/", os.sep))
        backup_manifest = _manifest_path(backup_root)
        backup_assets = os.path.join(backup_root, ASSET_ROOT.replace("/", os.sep))
        manifest_backed_up = False
        assets_backed_up = False
        manifest_installed = False
        assets_installed = False

        try:
            shutil.copy2(source_manifest, staged_manifest)
            source_assets = os.path.join(sidecar, ASSET_ROOT.replace("/", os.sep))
            if os.path.isdir(source_assets):
                os.makedirs(os.path.dirname(staged_assets), exist_ok=True)
                shutil.copytree(source_assets, staged_assets, dirs_exist_ok=True)
            elif os.path.exists(source_assets):
                raise PresentationAssetError("演出资源快照目录非法")

            if os.path.lexists(target_manifest):
                os.makedirs(os.path.dirname(backup_manifest), exist_ok=True)
                os.replace(target_manifest, backup_manifest)
                manifest_backed_up = True
            if os.path.lexists(target_assets):
                os.makedirs(os.path.dirname(backup_assets), exist_ok=True)
                os.replace(target_assets, backup_assets)
                assets_backed_up = True

            os.replace(staged_manifest, target_manifest)
            manifest_installed = True
            if os.path.isdir(staged_assets):
                os.makedirs(os.path.dirname(target_assets), exist_ok=True)
                os.replace(staged_assets, target_assets)
                assets_installed = True

            return True
        except Exception:
            if manifest_installed:
                remove_path(target_manifest)
            if assets_installed:
                remove_path(target_assets)
            if assets_backed_up and not os.path.lexists(target_assets):
                os.makedirs(os.path.dirname(target_assets), exist_ok=True)
                os.replace(backup_assets, target_assets)
            if manifest_backed_up and not os.path.lexists(target_manifest):
                os.replace(backup_manifest, target_manifest)
            raise
        finally:
            remove_path(staging_root)
            remove_path(backup_root)


def load_snapshot_manifest(snapshot_path: str) -> dict[str, Any]:
    """读取快照 sidecar 中的演出 manifest。"""
    return load_manifest_from_root(_snapshot_sidecar_dir(snapshot_path))


def player_manifest(snapshot_path: str, *, include_digests: bool = False) -> dict[str, Any]:
    """访客只需要播放器资源。生图参数、设计参考和作者在快照中的完整清单仍由原工程持有。"""
    manifest = web_manifest(load_snapshot_manifest(snapshot_path))
    if include_digests:
        digests = snapshot_image_digests(snapshot_path)
        if isinstance(digests, dict):
            for asset in manifest["assets"].values():
                value = digests.get(asset["path"])
                if isinstance(value, str) and len(value) == 64 and all(c in "0123456789abcdef" for c in value):
                    asset["fileDigest"] = value
    return manifest


def web_manifest(source: dict[str, Any]) -> dict[str, Any]:
    """项目选图和已发布快照共享公开类型及目录限制。"""
    manifest = empty_manifest()
    fields = ("id", "type", "path", "mimeType", "title", "characterId", "position", "expression", "createdAt")
    for key, asset in source["assets"].items():
        if not isinstance(asset, dict):
            continue
        kind = asset.get("type")
        if kind not in ("background", "character_sprite", "scene_illustration"):
            continue
        targets = asset.get("targets", ["web"])
        if not isinstance(targets, list) or "web" not in targets:
            continue
        rel_path = str(asset.get("path", "")).replace("\\", "/")
        if not rel_path.startswith(ASSET_KIND_CONFIG[kind]["dir"] + "/"):
            continue
        parts = rel_path.split("/")
        if any(part in {"", ".", ".."} for part in parts) or os.path.splitext(rel_path)[1].lower() not in {
                ".png", ".jpg", ".jpeg", ".webp"}:
            continue
        manifest["assets"][key] = {k: asset[k] for k in fields if k in asset and isinstance(asset[k], (str, int))}
        manifest["assets"][key]["path"] = rel_path
        focus = asset.get("focus")
        if kind == "background" and isinstance(focus, dict) and _valid_focus(focus.get("x"), focus.get("y")):
            manifest["assets"][key]["focus"] = {"x": focus["x"], "y": focus["y"]}
    return manifest


def remove_presentation_snapshot(snapshot_path: Optional[str]) -> None:
    """删除快照 sidecar。"""
    if not snapshot_path:
        return
    sidecar = _snapshot_sidecar_dir(snapshot_path)
    if os.path.isdir(sidecar):
        shutil.rmtree(sidecar, ignore_errors=True)
