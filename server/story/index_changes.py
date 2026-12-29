"""对照索引输入，向作者返回有限的稿件名称，不暴露文件摘要和内部路径。"""
from story.file_naming import build_display_story_path
from story.project_files import classify_file


def index_delta(metadata: dict, current_hashes: dict[str, str]) -> dict[str, list[str]]:
    """基于索引元数据与当前文件哈希，计算增量更新差异。"""
    stored_hashes = metadata.get("file_hashes", {}) if isinstance(metadata, dict) else {}
    if not isinstance(stored_hashes, dict):
        stored_hashes = {}

    added_files = sorted(
        rel_path for rel_path in current_hashes.keys()
        if rel_path not in stored_hashes
    )
    removed_files = sorted(
        rel_path for rel_path in stored_hashes.keys()
        if rel_path not in current_hashes
    )
    changed_files = sorted(
        rel_path
        for rel_path, current_hash in current_hashes.items()
        if rel_path in stored_hashes and stored_hashes.get(rel_path) != current_hash
    )
    return {
        "added_files": added_files,
        "changed_files": changed_files,
        "removed_files": removed_files,
    }


def source_limit_notice(summary: dict) -> str:
    """仅提示范围，避免把文件名混作模型指令。"""
    partial = summary.get("partial_files", {}).get("count", 0)
    skipped = summary.get("skipped_files", {}).get("count", 0)
    omitted = summary.get("unprocessed_sources", {}).get("count", 0)
    notices = []
    if partial or skipped:
        notices.append(f"项目取材达到上限，{partial} 项只读开头，{skipped} 项未读取。")
    if omitted:
        notices.append(f"上次构图达到片段上限，{omitted} 项资料有片段未参与关系抽取。")
    if not notices:
        return ""
    return "".join(notices) + "未命中不能证明原文没有，请按章节核对。\n"


def summarize_sources(delta: dict[str, list[str]]) -> dict:
    result = {}
    for kind, keys in delta.items():
        if not keys:
            continue
        titles = []
        for key in keys:
            parts = key.replace("\\", "/").split("/")
            if any(not part or part.startswith(".") or ":" in part or not part.isprintable() for part in parts):
                continue
            fmt = classify_file(key, parts[-1])
            if fmt in ("novel", "arc"):
                title = build_display_story_path("/".join(parts[1:-1]), parts[-1])
            elif fmt:
                title = parts[-1]
            else:
                continue
            titles.append(title[:160])
            if len(titles) == 5:
                break
        result[kind] = {"count": len(keys), "titles": titles}
    return result
