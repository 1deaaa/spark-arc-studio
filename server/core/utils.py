import hashlib
import json
import os
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path


_project_binding: ContextVar[tuple[str, str, str] | None] = ContextVar("project_binding", default=None)


class UnsafePathError(ValueError):
    """调用方提供的路径超出允许范围或含有危险路径语义。"""


def safe_join(root, relative_path, *, allow_root=False):
    """解析目录内相对路径，同时检查实际路径，防止符号链接或目录联接逃逸。"""
    raw = os.fspath(relative_path).replace('\\', '/')
    parts = raw.split('/')
    if '\x00' in raw or ':' in raw or raw.startswith('/') or '..' in parts:
        raise UnsafePathError("路径必须是目录内的相对路径")
    if os.name == 'nt' and any(part not in {'', '.'} and part.rstrip(' .') != part for part in parts):
        raise UnsafePathError("路径组件不能以空格或句点结尾")
    root_path = os.path.abspath(root)
    candidate = os.path.abspath(os.path.join(root_path, *parts))
    root_real = os.path.normcase(os.path.realpath(root_path))
    candidate_real = os.path.normcase(os.path.realpath(candidate))
    try:
        inside = os.path.commonpath((root_real, candidate_real)) == root_real
    except ValueError:
        inside = False
    if not inside or (not allow_root and candidate_real == root_real):
        raise UnsafePathError("路径超出允许目录或指向目录本身")
    return candidate

# 一致的用户数据根目录，统一为 server/_userdata
USERDATA_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '../_userdata'))
SHARES_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "../shares_data"))
SYSTEM_CHARACTER_NARRATOR_ID = -1
SYSTEM_CHARACTER_UNKNOWN_ID = -2
SYSTEM_CHARACTER_IDS = {SYSTEM_CHARACTER_NARRATOR_ID, SYSTEM_CHARACTER_UNKNOWN_ID}
SYSTEM_CHARACTER_NAMES = {
    SYSTEM_CHARACTER_NARRATOR_ID: "旁白",
    SYSTEM_CHARACTER_UNKNOWN_ID: "?",
}
SYSTEM_CHARACTER_DESCRIPTIONS = {
    SYSTEM_CHARACTER_NARRATOR_ID: "# 旁白\n\n这是旁白，用于叙述和场景描述。",
    SYSTEM_CHARACTER_UNKNOWN_ID: "# ?\n\n这是尚未揭示姓名的出场角色，用于角色第一次出场但读者暂不知道名字时。",
}


def is_system_character_id(character_id) -> bool:
    """判断角色 ID 是否为系统保留角色。"""
    try:
        return int(character_id) in SYSTEM_CHARACTER_IDS
    except Exception:
        return False


def get_user_projects_root(user_id):
    """获取用户所有项目的根目录"""
    return os.path.join(USERDATA_ROOT, f'uid_{user_id}', 'projects')

def validate_project_name(project_name):
    """校验并规范化项目名，禁止把路径作为项目名传入。"""
    normalized = str(project_name or '').strip()
    if not normalized:
        raise UnsafePathError("项目名称不能为空")
    if normalized in {'.', '..'} or '/' in normalized or '\\' in normalized or '\x00' in normalized:
        raise UnsafePathError("项目名称不能包含路径分隔符或路径跳转符")
    return normalized

def get_project_path(user_id, project_name):
    """获取用户特定项目的路径"""
    projects_root = os.path.abspath(get_user_projects_root(user_id))
    normalized_name = validate_project_name(project_name)
    path = safe_join(projects_root, normalized_name)
    verify_bound_project()
    return path


def _instance_key(user: str, root: Path, *, destination: Path | None = None) -> str:
    if not root.is_dir() or root.resolve() != root.absolute():
        raise LookupError("项目不存在")
    info = root.stat()
    # 保持旧审批记录的键算法，避免升级后丢失未处理提案。
    identity = [user, str(destination or root), info.st_dev, info.st_ino, getattr(info, "st_birthtime_ns", None)]
    return hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()


def project_instance_key(user: str, project: str) -> str:
    return _instance_key(user, Path(get_project_path(user, project)))


def staged_project_instance_key(user: str, project: str, stage: Path) -> str:
    """同目录重命名保留目录实体。发布前按最终名称计算，名称冲突时须重算。"""
    target = Path(get_project_path(user, project))
    if stage.parent != target.parent or not stage.name.startswith(".spark-import-"):
        raise ValueError("项目暂存目录不可用")
    return _instance_key(user, stage, destination=target)


def verify_bound_project() -> None:
    """仅在长任务已绑定项目时校验，避免排队或模型等待期间同名目录被替换。"""
    binding = _project_binding.get()
    if binding is None:
        return
    user, path, expected = binding
    if _instance_key(user, Path(path)) != expected:
        raise LookupError("项目已更换，请核对当前作品后重新提交")


@contextmanager
def bind_project_instance(user: str, project: str, expected: str):
    path = get_project_path(user, project)
    token = _project_binding.set((user, path, expected))
    try:
        verify_bound_project()
        yield
    finally:
        _project_binding.reset(token)

def get_project_worldview_path(user_id, project_name):
    """获取用户特定项目的世界观文件路径"""
    return get_project_lorebook_path(user_id, project_name, '世界观.txt')

def get_project_synopsis_path(user_id, project_name):
    """获取用户特定项目的梗概文件路径"""
    return os.path.join(get_project_path(user_id, project_name), '梗概.txt')

def get_project_beats_path(user_id, project_name):
    """获取用户特定项目的节拍表文件路径"""
    return os.path.join(get_project_path(user_id, project_name), '节拍表.txt')

def get_project_outline_path(user_id, project_name):
    """获取用户特定项目的大纲文件路径"""
    return safe_join(get_project_path(user_id, project_name), '大纲.txt')

def get_project_lorebook_path(user_id, project_name, file_name):
    """获取用户特定项目的世界观文件路径"""
    return safe_join(get_project_path(user_id, project_name), file_name)

def get_worldview_file_path(project_name):
    """获取项目的世界观文件路径（用于settings_routes.py）"""
    # 由于这个函数在settings_routes.py中被调用，而settings_routes.py没有用户ID，
    # 我们需要遍历所有用户目录来查找项目
    userdata_root = USERDATA_ROOT
    if not os.path.exists(userdata_root):
        return None
    
    for user_dir in os.listdir(userdata_root):
        if user_dir.startswith('uid_'):
            user_id = user_dir[4:]  # 提取用户ID
            project_path = get_project_path(user_id, project_name)
            if os.path.exists(project_path):
                return os.path.join(project_path, '世界观.txt')
    
    return None

def get_character_settings_dir(project_name):
    """获取项目的角色设定目录路径（用于settings_routes.py）"""
    # 由于这个函数在settings_routes.py中被调用，而settings_routes.py没有用户ID，
    # 我们需要遍历所有用户目录来查找项目
    userdata_root = USERDATA_ROOT
    if not os.path.exists(userdata_root):
        return None
    
    for user_dir in os.listdir(userdata_root):
        if user_dir.startswith('uid_'):
            user_id = user_dir[4:]  # 提取用户ID
            project_path = get_project_path(user_id, project_name)
            if os.path.exists(project_path):
                return os.path.join(project_path, 'chr')
    
    return None

def get_project_characters_path(user_id, project_name):
    """获取用户特定项目的角色设定目录路径"""
    return os.path.join(get_project_path(user_id, project_name), 'chr')

def get_project_stories_path(user_id, project_name):
    """获取用户特定项目的stories目录路径"""
    return safe_join(get_project_path(user_id, project_name), 'stories')


def managed_manuscript_project(path: Path) -> tuple[str, str] | None:
    """只为受管正文启用作品身份，排除离线导出、隐藏文件与其他文本。"""
    if path.suffix.lower() not in {".md", ".arc"}:
        return None
    target = path.absolute()
    root = Path(USERDATA_ROOT).absolute()
    if not target.is_relative_to(root):
        return None
    parts = target.relative_to(root).parts
    if (len(parts) < 5 or not parts[0].startswith("uid_") or parts[1] != "projects"
            or parts[3] != "stories" or any(part.startswith(".") for part in parts[4:])):
        return None
    user, project = parts[0][4:], parts[2]
    stories = Path(get_project_stories_path(user, project))
    if not user or target.resolve() != target or not target.is_relative_to(stories):
        raise UnsafePathError("正文不在受管项目目录内")
    return user, project

def ensure_project_directory(user_id, project_name):
    """确保项目目录存在"""
    project_path = get_project_path(user_id, project_name)
    if not os.path.exists(project_path):
        os.makedirs(project_path)
    return project_path

def ensure_project_worldview_file(user_id, project_name):
    """确保项目的世界观文件存在"""
    worldview_path = get_project_worldview_path(user_id, project_name)
    if not os.path.exists(worldview_path):
        # 创建默认的世界观文件
        with open(worldview_path, 'w', encoding='utf-8') as f:
            f.write("# 世界观设定\n\n在这里描述你的故事世界...")
    return worldview_path

def ensure_project_characters_directory(user_id, project_name):
    """确保项目的单文件角色仓库存在。"""
    characters_path = get_project_characters_path(user_id, project_name)
    os.makedirs(characters_path, exist_ok=True)
    from .character_store import ensure_character_store
    ensure_character_store(str(user_id), project_name)
        
    return characters_path

def ensure_project_stories_directory(user_id, project_name):
    """确保项目的stories目录存在"""
    stories_path = get_project_stories_path(user_id, project_name)
    if not os.path.exists(stories_path):
        os.makedirs(stories_path)
    return stories_path

def ensure_project_worldview_and_character_settings(user_id: str, project_name: str) -> None:
    """
    确保用户特定项目的世界观文件和角色设定目录存在
    :param user_id: 用户ID
    :param project_name: 项目名称
    """
    # 直接使用传入的 user_id 创建项目目录结构
    ensure_project_directory(user_id, project_name)
    ensure_project_worldview_file(user_id, project_name)
    ensure_project_characters_directory(user_id, project_name)


def strip_private_fields(data):
    """递归移除以双下划线开头的前端辅助字段（例如 __oid）。"""
    if isinstance(data, dict):
        for key in list(data.keys()):
            if isinstance(key, str) and key.startswith('__'):
                del data[key]
            else:
                strip_private_fields(data[key])
    elif isinstance(data, list):
        for item in data:
            strip_private_fields(item)
    return data
