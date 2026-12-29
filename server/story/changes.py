"""作者授权的改稿。请求和原文保存在个人状态目录，不随项目导出。"""
import hashlib
import json
import re
import time
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
from graphlib import TopologicalSorter
from pathlib import Path, PurePosixPath

from core.character_store import commit_profile_text
from story.review_source import MAX_PROFILE_REVIEW_BYTES, ReviewSource, OUTLINE_TARGET, WORLDVIEW_TARGET, outline_description, setting_changes, followup_phrase, profile_id, read_review_source
from core.json_state import json_state_lock, save_json_file_atomic
from core.manuscript_lock import manuscript_lock
from core.text_patch import PatchPlan, plan_patch
from core.text_revision import RevisionConflict, commit_text, read_text_snapshot
from core.project_private import private_folder
from core.utils import project_instance_key
from story.change_impact import check_impact, outline_impact, find_change_targets, locate_dialogue_edits, replay_edit, speaker_edits
from story.change_contract import ChangeImpact, REQUEST, ExternalProposal, BatchDecision, Channel, Decision, Edit, ProfileDialogueProposal, ProfileDraft, ImageComparison, ImageDraft, OutlineDraft, WorldDraft, Proposal, Relocation, ReplayEdit, SpeakerEdits
from story.file_naming import build_display_story_path, resolve_manuscript


class ChangeConflict(Exception):
    pass


GRANT_MINUTES = 60
GRANT_SECONDS = GRANT_MINUTES * 60


def _digest(data) -> str:
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def _selected_edits(proposal: Proposal, selected: list[int]) -> list[Edit]:
    if (not selected or len(set(selected)) != len(selected)
            or min(selected) < 0 or max(selected) >= len(proposal.edits)):
        raise ValueError("请选择有效修改")
    return [proposal.edits[i] for i in sorted(selected)]


def _candidate(user: str, project: str, target: ReviewSource, original: str, edits: list[Edit], *,
               replay: ReplayEdit | None = None, images: ImageComparison | None = None) -> tuple[PatchPlan, ChangeImpact]:
    for edit in edits:
        if edit.search == edit.replacement or any(c in edit.search + edit.replacement for c in "\r\n\0\v\f\x1c\x1d\x1e\x85\u2028\u2029"):
            raise ValueError("仅允许单行正文修改")
    plan = plan_patch(original, [(e.search, e.replacement) for e in edits], offsets=[e.offset for e in edits])
    if target.setting == "outline":
        if len(plan.content.encode()) > MAX_PROFILE_REVIEW_BYTES:
            raise ValueError("大纲超出送审上限")
        return plan, outline_impact(original, plan.content)
    if target.storage.lower().endswith(".arc") and not replay and edits[0].search.lstrip().lower().startswith("@show "):
        from story.image_changes import image_impact
        return plan, image_impact(user, project, original, plan.content, edits, images)
    impact = check_impact(target.storage, original, plan.content, replay=replay)
    if target.setting == "worldview":
        if not plan.content.strip() or len(plan.content.encode()) > MAX_PROFILE_REVIEW_BYTES:
            raise ValueError("世界观不能为空或超限")
        impact = ChangeImpact(kind="worldview", lines=impact.lines)
    elif target.character_name is not None:
        if not plan.content.strip() or len(plan.content.encode()) > MAX_PROFILE_REVIEW_BYTES:
            raise ValueError("角色设定不能为空或超限")
        impact = ChangeImpact(kind="character", lines=impact.lines, character_name=target.character_name)
    return plan, impact


def _novel_edits(source: str, edits: list[Edit], *, source_offsets: bool) -> list[Edit]:
    from story.novel_parser import parse_novel_document

    document = parse_novel_document(source)
    body = document["body"]
    start = source.find(body)
    # 旧格式可能重排过正文或夹有内部构思。不能在源文件中猜测第几次同名出现。
    if not body or start < 0 or source.find(body, start + 1) >= 0:
        raise ValueError("正文无法唯一映射到源稿")
    positions = []
    for edit in edits:
        if edit.offset is None:
            raise ValueError("缺少原句位置")
        positions.append(edit.offset - start if source_offsets else edit.offset)
    pairs = [(e.search, e.replacement) for e in edits]
    expected = plan_patch(body, pairs, offsets=positions)
    absolute = [start + pos for pos in positions]
    candidate = plan_patch(source, pairs, offsets=absolute)
    # JSON 转义或控制字段可能改变解析语义，必须证明候选只改了指定可见文字。
    if parse_novel_document(candidate.content) != {**document, "body": expected.content}:
        raise ValueError("改动不只影响指定的可见文字")
    return [edit.model_copy(update={"offset": pos}) for edit, pos in zip(edits, absolute, strict=True)]


@dataclass
class _Prepared:
    path: str
    original: str
    plan: PatchPlan
    item: dict


class ChangeBook:
    def __init__(self, user: str, project: str):
        self.user, self.project = user, project
        self.folder = private_folder(user, project, "changes")
        self.grant = self.folder / "access.json"

    @contextmanager
    def _locked_project(self):
        # 排队等待审批期间同名目录可能已重建，旧授权与提案不随名称迁移。
        with json_state_lock(str(self.grant)), manuscript_lock(str(self.grant), "review"):
            if private_folder(self.user, self.project, "changes") != self.folder:
                raise ChangeConflict("项目已变化，请重新授权")
            yield

    def _record(self, key: str) -> Path:
        if not re.fullmatch(REQUEST, key):
            raise ValueError("无效的请求编号")
        return self.folder / ("change-" + _digest(key) + ".json")

    def _load(self, key: str) -> dict:
        path = self._record(key)
        if not path.is_file():
            raise LookupError("提案不存在")
        item = json.loads(path.read_text(encoding="utf-8"))
        if item["status"] in {"applying", "verify"}:
            proposal = Proposal.model_validate(item["proposal"])
            try:
                target = read_review_source(self.user, self.project, proposal.path)
                snapshot = target.snapshot
            except (LookupError, ValueError, FileNotFoundError):
                # 稿件移走或暂时超限时保留待核对记录，其他稿件仍可审阅。
                return {**item, "status": "verify"}
            # 崩溃可能发生在原子替换和保存回执之间。此处仅核对，不重放写入。
            if snapshot.revision == proposal.base:
                item["status"] = "pending"
                if "proposal_impact" in item:
                    item["impact"] = item.pop("proposal_impact")
                item.pop("selected", None)
            elif (_digest(snapshot.content) == item["candidate_digest"]
                  and target.character_name == (item.get("impact") or {}).get("character_name")):
                item.update(status="committed", revision=snapshot.revision)
            else:
                item["status"] = "conflict"
            save_json_file_atomic(str(path), item)
        return item

    def _access(self) -> dict:
        try:
            data = json.loads(self.grant.read_text(encoding="utf-8"))
        except (FileNotFoundError, ValueError):
            return {}
        if not isinstance(data, dict):
            return {}
        latest = time.time() + GRANT_SECONDS
        return {key: value for key, value in data.items()
                if key in {"until", "mcp_until"} and type(value) in (int, float)
                and 0 <= value <= latest}

    @staticmethod
    def _field(channel: Channel) -> str:
        return {"cli": "until", "mcp": "mcp_until"}[channel]

    def _enabled(self, channel: Channel) -> bool:
        return self._access().get(self._field(channel), 0) > time.time()

    def enabled(self, channel: Channel) -> bool:
        with self._locked_project():
            return self._enabled(channel)

    def revoke_access(self):
        """只撤销当前项目的两个改稿授权，不碰账号密钥与待审内容。"""
        with self._locked_project():
            save_json_file_atomic(str(self.grant), {})

    def authorize(self, enabled: bool, channel: Channel = "cli", *, minutes: int = GRANT_MINUTES):
        if type(minutes) is not int or not 1 <= minutes <= GRANT_MINUTES:
            raise ValueError("授权时长超出范围")
        with self._locked_project():
            access = self._access()
            access[self._field(channel)] = time.time() + minutes * 60 if enabled else 0
            save_json_file_atomic(str(self.grant), access)

    def external(self, operation: str, *, channel: Channel = "cli", **args):
        with self._locked_project():
            if not self._enabled(channel):
                raise PermissionError("项目未授权")
            draft = ExternalProposal.model_validate(args["input"]) if operation == "propose" else None
            scope = project_instance_key(self.user, self.project)
            expected = draft.review_scope if draft else args.get("review_scope")
            if expected is not None and expected != scope:
                raise ChangeConflict("改稿所属项目已变化，请核对作品后重新读取")
            if operation == "inspect":
                snapshot = read_review_source(self.user, self.project, args["path"]).snapshot
                return {**vars(snapshot), "review_scope": scope}
            if operation == "status":
                return self._load(args["request_id"])
            if draft:
                # 项目校验先于回执复用；校验字段不改变旧提案摘要及跨入口幂等语义。
                proposal = Proposal.model_validate(draft.model_dump(exclude={"review_scope"}))
                return self._propose(proposal, args["request_id"], args["dry_run"], channel)
            raise ValueError("无效操作")

    def propose_native(self, proposal: Proposal):
        """同一版本的相同建议重试沿用原提案；审批始终由作者完成。"""
        key = "native-" + _digest(proposal.model_dump(exclude_none=True))[:32]
        with self._locked_project():
            return self._propose(proposal, key, False, "native")

    def propose_novel_edits(self, data: Proposal):
        """查前文给出可见正文坐标，审阅与撤销始终使用源稿坐标。"""
        with self._locked_project():
            return self._novel_proposal(data)

    @staticmethod
    def term_key(data: Proposal) -> str:
        # 在可见正文坐标上建立稳定编号。即使已采纳导致源稿变化，也能先找到回执。
        return "term-" + _digest(data.model_dump(exclude_none=True))[:40]

    def _term_receipt(self, key: str):
        if not self._record(key).exists():
            return None
        item = self._load(key)
        if item["source"] != "author":
            raise ChangeConflict("改稿编号已被占用")
        return {"request_id": key, "status": item["status"], "selected": item.get("selected")}

    def term_receipts(self, proposals: list[Proposal]):
        with self._locked_project():
            return [self._term_receipt(self.term_key(data)) for data in proposals]

    def submit_term(self, data: Proposal, *, separate: tuple[Proposal, ...] = ()):
        with self._locked_project():
            key = self.term_key(data)
            previous = self._term_receipt(key)
            if previous:
                return previous
            # 一起送审前在同一把锁里核对组成清单，避免预览后有人已单独送审。
            if any(self._term_receipt(self.term_key(item)) for item in separate):
                raise ChangeConflict("部分改动已单独送审")
            self._novel_proposal(data, key)
            return self._term_receipt(key)

    def _novel_proposal(self, data: Proposal, key: str | None = None):
        path = resolve_manuscript(self.user, self.project, data.path, exact=True)
        if path.lower().endswith(".arc"):
            raise ValueError("只接受小说正文试改")
        if data.requires:
            self._check_setting_edits(data)
        snapshot = read_text_snapshot(path)
        if snapshot.revision != data.base:
            raise ChangeConflict("原稿已变化")
        source = snapshot.content
        edits = _novel_edits(source, data.edits, source_offsets=False)
        proposal = data.model_copy(update={"edits": edits})
        key = key or "novel-" + _digest(proposal.model_dump(exclude_none=True))[:32]
        return self._propose(proposal, key, False, "author")

    def propose_image_draft(self, data: ImageDraft):
        from story.image_changes import image_edits

        with self._locked_project():
            if not data.path.lower().endswith(".arc"):
                raise ValueError("请选择独立剧本")
            target = read_review_source(self.user, self.project, data.path)
            if not target.storage.lower().endswith(".arc") or target.snapshot.revision != data.base:
                raise ChangeConflict("剧本已变化")
            proposal = Proposal(path=data.path, base=data.base, edits=image_edits(target.snapshot.content, data))
            return self._propose(proposal, "image-" + data.request_id, False, "author")

    def propose_outline_draft(self, data: OutlineDraft):
        with self._locked_project():
            snapshot = read_review_source(self.user, self.project, OUTLINE_TARGET).snapshot
            if data.base != snapshot.revision:
                raise ChangeConflict("大纲已变化")
            original, offsets = outline_description(snapshot.content, data.group, data.unit)
            if data.original != original:
                raise ChangeConflict("场景描述与原稿不符")
            edits = setting_changes(original, data.content, line_offsets=offsets)
            proposal = Proposal(path=OUTLINE_TARGET, base=data.base, edits=edits)
            return self._propose(proposal, "outline-" + data.request_id, False, "author")

    def propose_world_draft(self, data: WorldDraft):
        """试改只发送所在模块，按整篇版本和原文位置核对后进入审批。"""
        with self._locked_project():
            snapshot = read_review_source(self.user, self.project, WORLDVIEW_TARGET).snapshot
            if snapshot.revision != data.base or not snapshot.content.startswith(data.original, data.offset):
                raise ChangeConflict("世界观版本或原句已变化")
            edits = setting_changes(data.original, data.content, offset=data.offset)
            proposal = Proposal(path=WORLDVIEW_TARGET, base=data.base, edits=edits)
            return self._propose(proposal, "world-" + data.request_id, False, "author")

    def propose_profile_draft(self, data: ProfileDraft):
        """按作者打开时的人物内容核对。只生成待审记录，不保存角色。"""
        with self._locked_project():
            path = f"character:{data.character_id}"
            target = read_review_source(self.user, self.project, path)
            if target.character_name != data.name or target.snapshot.content != data.original:
                raise ChangeConflict("角色已变更")
            proposal = Proposal(path=path, base=target.snapshot.revision,
                                edits=setting_changes(data.original, data.content))
            return self._propose(proposal, "profile-" + data.request_id, False, "author")

    def propose_profile_dialogues(self, data: ProfileDialogueProposal):
        with self._locked_project():
            self._check_setting_edits(data)
            path = resolve_manuscript(self.user, self.project, data.path, exact=True)
            if not path.lower().endswith(".arc"):
                raise ValueError("请选择剧本中的对白")
            snapshot = read_text_snapshot(path)
            if snapshot.revision != data.base:
                raise ChangeConflict("原稿已变化")
            edits = locate_dialogue_edits(snapshot.content, data.edits, whole_line=False)
            proposal = Proposal(**data.model_dump(exclude={"edits"}), edits=edits)
            key = "dialogue-" + _digest(proposal.model_dump(exclude_none=True))[:32]
            return self._propose(proposal, key, False, "author")

    def _check_setting_edits(self, data: Proposal):
        """从设定带入的替换必须已完整采纳。正文仍走独立的提案和审批。"""
        if len(data.requires or []) != 1:
            raise ValueError("一次只对照一份设定提案")
        parent = self._load(data.requires[0])
        original = Proposal.model_validate(parent["proposal"])
        if profile_id(original.path) is None and original.path not in (WORLDVIEW_TARGET, OUTLINE_TARGET):
            raise ValueError("仅接受角色、世界观或大纲设定作为先行提案")
        self._check_dependencies(data, {})
        approved = {(edit.search, edit.replacement) for edit in original.edits}
        for edit in original.edits:
            if phrase := followup_phrase(edit):
                approved.add((phrase["search"], phrase["replacement"]))
        if any((edit.search, edit.replacement) not in approved for edit in data.edits):
            raise ValueError("改动与已采纳的设定不一致")

    def _dialogue_source(self, data: ReplayEdit | SpeakerEdits) -> str:
        from story.work_inventory import read_inventory_source

        identity = data.unit_id if isinstance(data, SpeakerEdits) else None
        _, path, snapshot, _ = read_inventory_source(self.user, self.project, data.path, identity,
                                                     exact=identity is not None)
        if not path.lower().endswith(".arc"):
            raise ValueError("仅支持剧本对白")
        if snapshot.revision != data.base:
            raise ChangeConflict("原稿已变化")
        return snapshot.content

    def propose_speaker_edits(self, data: SpeakerEdits):
        with self._locked_project():
            edits = speaker_edits(self._dialogue_source(data), data)
            proposal = Proposal(path=data.path, base=data.base, edits=edits, group=data.speaker[:80])
            return self._propose(proposal, data.request_id, False, "author")

    def propose_replay_edit(self, data: ReplayEdit):
        with self._locked_project():
            edit = replay_edit(self._dialogue_source(data), data)
            proposal = Proposal(path=data.path, base=data.base, edits=[edit])
            return self._propose(proposal, data.request_id, False, "author", replay=data)

    def _propose(self, proposal: Proposal, key: str, preview: bool, source: str, *,
                 replay: ReplayEdit | None = None, relocated_from: str | None = None):
        record = self._record(key)
        fingerprint = _digest([proposal.model_dump(exclude_none=True), source])
        if not preview and record.exists():
            previous = self._load(key)
            # 两个外部入口重试共享回执，并保留首次提交来源。逆向提案仅允许作者流程复用。
            origin = previous["source"]
            if ((origin != source and {origin, source} != {"cli", "mcp"})
                    or previous["digest"] != _digest([proposal.model_dump(exclude_none=True), origin])):
                raise ChangeConflict("请求编号已被使用")
            return previous
        prerequisites = proposal.requires or []
        if key in prerequisites or len(prerequisites) != len(set(prerequisites)):
            raise ValueError("先行提案不能重复或依赖自身")
        for dependency in prerequisites:
            if self._load(dependency)["status"] not in {"pending", "committed"}:
                raise ChangeConflict("先行提案已不可用")
        target = read_review_source(self.user, self.project, proposal.path)
        current = target.snapshot
        if current.revision != proposal.base:
            raise ChangeConflict("基线已变更")
        plan, impact = _candidate(self.user, self.project, target, current.content, proposal.edits, replay=replay)
        locations = [{"line": current.content.count("\n", 0, pos) + 1,
                      "column": pos - current.content.rfind("\n", 0, pos)} for pos in plan.starts]
        item = {"request_id": key, "digest": fingerprint, "proposal": proposal.model_dump(exclude_none=True),
                "source": source, "impact": impact.model_dump(exclude_none=True), "locations": locations, "status": "preview" if preview else "pending"}
        if relocated_from:
            item["relocated_from"] = relocated_from
        if not preview:
            if sum(1 for _ in self.folder.glob("change-*.json")) >= 1000:
                raise ValueError("项目提案数量超限")
            # 提案提交后作者可能立即改稿，等到审批才保存就无法还原三方对照。
            self._save_baseline(item, current.content)
            save_json_file_atomic(str(record), item)
        return item

    def _activity(self):
        # 只取目录元数据。刷新提示不重读长篇原稿、工具内容或补丁正文。
        records = [(file, file.stat()) for file in self.folder.glob("change-*.json")]
        records.sort(key=lambda pair: (pair[1].st_mtime_ns, pair[0].name), reverse=True)
        access = self._access()
        now = time.time()
        permissions = {"enabled": access.get(self._field("cli"), 0) > now,
                       "mcp_enabled": access.get(self._field("mcp"), 0) > now}
        permissions["grant_ends"] = {channel: access[self._field(channel)] for channel in ("cli", "mcp")
                                     if access.get(self._field(channel), 0) > now}
        cursor = _digest([permissions, [(p.name, st.st_mtime_ns, st.st_size, st.st_ino) for p, st in records]])
        return records, {**permissions, "cursor": cursor}

    def activity(self, *, include_grants: bool = False):
        with self._locked_project():
            state = self._activity()[1]
            if not include_grants:
                state.pop("grant_ends")
            return state

    def inbox(self, offset: int = 0, pinned: list[str] | None = None, *, include_activity: bool = False,
              reference: str | None = None):
        with self._locked_project():
            records, state = self._activity()
            paths = [p for p, _ in records]
            items = []
            details = {}
            for path, stat in records[offset:offset + 10]:
                item = json.loads(path.read_text(encoding="utf-8"))
                if item["status"] in {"applying", "verify"}:
                    item = self._load(item["request_id"])
                items.append(item)
                if not include_activity:
                    continue
                file = PurePosixPath(item["proposal"]["path"].replace("\\", "/"))
                directory = "" if file.parent == PurePosixPath(".") else str(file.parent)
                details[item["request_id"]] = {"updated": stat.st_mtime,
                                               "display_path": (item.get("impact") or {}).get("character_name")
                                               or build_display_story_path(directory, file.name)}
                if (item.get("impact") or {}).get("kind") in {"character", "worldview", "outline"}:
                    edits = Proposal.model_validate(item["proposal"]).edits
                    details[item["request_id"]]["phrases"] = {
                        index: phrase for index, edit in enumerate(edits) if (phrase := followup_phrase(edit))
                    }
            result = {"enabled": state["enabled"], "mcp_enabled": state["mcp_enabled"],
                      "items": items, "total": len(paths)}
            if include_activity:
                result.update(cursor=state["cursor"], details=details, grant_ends=state["grant_ends"])
            # 另允许跟踪一份对读参照，不增加审批批次的容量。两类记录共用本次快照和依赖检查。
            if pinned and len(pinned) > 10:
                raise ValueError("单批最多十份提案")
            pages = {path: index // 10 + 1 for index, path in enumerate(paths)}
            visible = {item["request_id"] for item in items}
            retained = []
            tracked = dict.fromkeys(pinned or [])
            if reference is not None:
                tracked[reference] = None
            for key in tracked:
                if key not in visible and self._record(key) in pages:
                    item = self._load(key)
                    if item["status"] == "pending":
                        retained.append(item)
            if tracked:
                result["pinned"] = retained
            parents = dict.fromkeys(key for item in [*items, *retained] if item["status"] == "pending"
                                    for key in item["proposal"].get("requires") or [])
            if parents:
                result["dependencies"] = {key: self._dependency_status(key) for key in parents}
            if tracked or parents:
                result["pages"] = {key: pages[path] for key in {*parents, *tracked}
                                   if (path := self._record(key)) in pages}
            return result

    def _verified(self, key: str, digest: str):
        item = self._load(key)
        proposal = Proposal.model_validate(item["proposal"])
        if digest != item["digest"] or digest != _digest([proposal.model_dump(exclude_none=True), item["source"]]):
            raise ChangeConflict("提案已变化")
        return item, proposal

    def _dependency_status(self, key: str, prepared: dict[str, _Prepared] | None = None) -> str:
        try:
            if prepared and key in prepared:
                parent = prepared[key].item
            else:
                parent = self._load(key)
                if parent["status"] != "committed":
                    return parent["status"]
                target = read_review_source(self.user, self.project, parent["proposal"]["path"])
                if target.snapshot.revision != parent["revision"]:
                    return "stale"
            if len(parent["selected"]) != len(parent["proposal"]["edits"]):
                return "partial"
            return "committed"
        except (LookupError, OSError, ValueError):
            if prepared is not None:
                raise
            return "unavailable"

    def _check_dependencies(self, proposal: Proposal, prepared: dict[str, _Prepared]):
        for key in proposal.requires or []:
            status = self._dependency_status(key, prepared)
            if status == "stale":
                raise ChangeConflict("先行提案的正文已变化")
            if status == "partial":
                raise ChangeConflict("先行提案只采纳了一部分")
            if status != "committed":
                raise ChangeConflict("请先完整采纳先行提案")

    def _prepare(self, decision: Decision, item: dict, proposal: Proposal):
        selected = sorted(decision.selected)
        if item["status"] == "committed" and selected == item["selected"]:
            return None
        if item["status"] != "pending":
            raise ChangeConflict("提案已处理或需要核对")
        edits = _selected_edits(proposal, selected)
        target = read_review_source(self.user, self.project, proposal.path)
        current, raw = target.snapshot, target.raw
        if current.revision != proposal.base:
            raise ChangeConflict("基线已变更")
        plan, impact = _candidate(self.user, self.project, target, current.content, edits)
        if impact.image_swap and impact.image_swap.fingerprint != (item["impact"].get("image_swap") or {}).get("fingerprint"):
            raise ChangeConflict("演出素材已变化，请重新提交换图方案")
        if "impact" in item and len(selected) != len(proposal.edits):
            item["proposal_impact"] = item["impact"]
        item.update(status="applying", impact=impact.model_dump(exclude_none=True), selected=selected, candidate_digest=_digest(plan.content),
                    result_starts=plan.result_starts)
        if raw != current.content and "\r" in raw:
            # 提案只允许行内替换。回执和逆向坐标保留规范化视图，写盘沿用逐行的原换行符。
            endings = iter(re.findall(r"\r\n?|\n", raw))
            output = re.sub("\n", lambda _: next(endings), plan.content)
            plan = PatchPlan(output, plan.starts, plan.result_starts)
        return _Prepared(target.storage, current.content, plan, item)

    def _commit(self, change: _Prepared):
        item = change.item
        proposal = Proposal.model_validate(item["proposal"])
        self._check_dependencies(proposal, {})
        record = str(self._record(item["request_id"]))
        save_json_file_atomic(record, item)
        try:
            cid = profile_id(proposal.path)
            if cid is not None:
                saved = commit_profile_text(self.user, self.project, cid, change.plan.content, proposal.base)
            elif proposal.path == OUTLINE_TARGET:
                from agents.structure_artifacts import commit_outline_description
                saved = commit_outline_description(self.user, self.project, change.plan.content, proposal.base)
            else:
                saved = commit_text(change.path, change.plan.content, expected=proposal.base)
        except RevisionConflict as exc:
            item["status"] = "conflict"
            save_json_file_atomic(record, item)
            raise ChangeConflict("文件已变更") from exc
        except OSError:
            item["status"] = "verify"
            save_json_file_atomic(record, item)
            raise
        item.update(status="committed", revision=saved.revision)
        save_json_file_atomic(record, item)
        return item

    def _lock_images(self, stack: ExitStack, items):
        if any((item.get("impact") or {}).get("image_swap") for item in items):
            from core.utils import get_project_path
            from story.presentation_manifest import runtime_lock
            stack.enter_context(runtime_lock(get_project_path(self.user, self.project)))

    def decide(self, decision: Decision):
        with self._locked_project(), ExitStack() as stack:
            item, proposal = self._verified(decision.request_id, decision.digest)
            if decision.action == "reverse" and item["status"] == "committed":
                offsets = item.get("result_starts", [None] * len(item["selected"]))
                reverse = Proposal(path=proposal.path, base=item["revision"], edits=[
                    Edit(search=proposal.edits[i].replacement, replacement=proposal.edits[i].search, offset=pos)
                    for i, pos in zip(item["selected"], offsets, strict=True)])
                return self._propose(reverse, "undo-" + _digest(decision.request_id)[:32], False, "reverse")
            if decision.action == "apply":
                self._lock_images(stack, [item])
                change = self._prepare(decision, item, proposal)
                if not change:
                    return item
                self._check_dependencies(proposal, {})
                self._save_original(change)
                return self._commit(change)
            if decision.action != "reject" or item["status"] not in {"pending", "rejected"}:
                raise ChangeConflict("提案已处理或需要核对")
            if item["status"] == "pending":
                item["status"] = "rejected"
                save_json_file_atomic(str(self._record(decision.request_id)), item)
            return item

    def _backup(self, key: str) -> Path:
        return self.folder / ("base-" + _digest(key) + ".json")

    def _save_baseline(self, item: dict, content: str):
        save_json_file_atomic(str(self._backup(item["request_id"])), {
            "digest": item["digest"], "checksum": _digest(content), "content": content,
        })

    def _save_original(self, change: _Prepared):
        self._save_baseline(change.item, change.original)
        change.item["has_backup"] = True

    def _read_baseline(self, item: dict) -> str:
        path = self._backup(item["request_id"])
        if not path.is_file():
            raise LookupError("没有恢复点")
        saved = json.loads(path.read_text(encoding="utf-8"))
        if (not isinstance(saved, dict) or saved.get("digest") != item["digest"]
                or not isinstance(saved.get("content"), str) or _digest(saved["content"]) != saved.get("checksum")):
            raise ChangeConflict("恢复点无法核对")
        return saved["content"]

    def original(self, key: str):
        with self._locked_project():
            item = self._load(key)
            return {"content": self._read_baseline(item), "path": item["proposal"]["path"]}

    def _relocatable(self, key: str, digest: str, revision: str) -> Proposal:
        item, proposal = self._verified(key, digest)
        if (item.get("impact") or {}).get("image_swap"):
            raise ChangeConflict("请按最新剧本重新核对换图来源")
        if profile_id(proposal.path) is not None:
            raise ChangeConflict("请按最新角色档案重新提议")
        if item["status"] != "pending" or revision == proposal.base:
            raise ChangeConflict("仅可对照已过期的待审提案")
        return proposal

    def relocation_targets(self, key: str, digest: str, revision: str, index: int, start: int):
        with self._locked_project():
            proposal = self._relocatable(key, digest, revision)
            edit = _selected_edits(proposal, [index])[0]
            result = find_change_targets(self.user, self.project, proposal.path, edit.search, start, with_context=True)
            if result["base"] != revision:
                raise ChangeConflict("对照期间作品又有更新")
            return result

    def relocate(self, data: Relocation):
        """在新稿上按作者逐句指定的位置另建待审提案，保留旧提案、依赖与出处。"""
        with self._locked_project():
            old = self._relocatable(data.request_id, data.digest, data.revision)
            targets = sorted(data.targets, key=lambda target: target.index)
            selected = _selected_edits(old, [target.index for target in targets])
            edits = [e.model_copy(update={"offset": target.offset})
                     for e, target in zip(selected, targets, strict=True)]
            source = read_review_source(self.user, self.project, old.path)
            if source.snapshot.revision != data.revision:
                raise ChangeConflict("对照期间作品又有更新")
            if not source.setting and not source.storage.lower().endswith(".arc"):
                edits = _novel_edits(source.snapshot.content, edits, source_offsets=True)
            proposal = old.model_copy(update={"base": data.revision, "edits": edits})
            key = "move-" + _digest([data.request_id, data.digest, proposal.model_dump()])[:32]
            return self._propose(proposal, key, False, "author", relocated_from=data.request_id)

    def compare(self, key: str, digest: str, selected: list[int] | None = None, *, include_revision: bool = False):
        """作者按需读取三份文本。旧记录只有当前版本仍等于基线时才能补出原文。"""
        with self._locked_project():
            item, proposal = self._verified(key, digest)
            target = read_review_source(self.user, self.project, proposal.path)
            current = target.snapshot
            if target.character_name != (item.get("impact") or {}).get("character_name"):
                raise ChangeConflict("角色已变化，请重新核对")
            stale = current.revision != proposal.base
            try:
                original = self._read_baseline(item)
            except LookupError:
                if stale:
                    raise ChangeConflict("旧提案缺少可核对的原稿") from None
                original = current.content
            edits = proposal.edits
            if item["status"] == "committed":
                edits = [edits[i] for i in item["selected"]]
                stale = current.revision != item["revision"]
            if selected is not None:
                if item["status"] != "pending":
                    raise ChangeConflict("提案状态已变化，请重新核对")
                edits = _selected_edits(proposal, selected)
            images = ImageComparison() if (item.get("impact") or {}).get("image_swap") else None
            plan, impact = _candidate(self.user, self.project, target, original, edits, images=images)
            directory = PurePosixPath(proposal.path.replace("\\", "/")).parent
            display_path = target.character_name or build_display_story_path(
                "" if directory == PurePosixPath(".") else str(directory), Path(target.storage).name)
            result = {"display_path": display_path, "original": original, "current": current.content, "candidate": plan.content,
                      "stale": stale, "status": item["status"]}
            if images and impact.image_swap:
                if impact.image_swap.fingerprint != item["impact"]["image_swap"]["fingerprint"]:
                    raise ChangeConflict("演出素材已变化，请重新提交换图方案")
                result["images"] = images.model_dump()
            if include_revision:
                result["revision"] = current.revision
            if selected is not None:
                result.update(impact=impact.model_dump(exclude_none=True), selected=sorted(selected))
            return result

    def apply_batch(self, batch: BatchDecision):
        """按依赖预检全部稿件，先存恢复点，再逐份提交；遇到中断保留各自回执。"""
        with self._locked_project(), ExitStack() as stack:
            requests = {d.request_id: d for d in batch.items}
            if len(requests) != len(batch.items) or any(d.action != "apply" for d in batch.items):
                raise ValueError("批量审批只接受不同编号的采纳请求")
            records = {key: self._verified(key, d.digest) for key, d in requests.items()}
            self._lock_images(stack, (item for item, _ in records.values()))
            graph = TopologicalSorter({key: [p for p in proposal.requires or [] if p in records]
                                       for key, (_, proposal) in records.items()})
            prepared = {}
            paths = set()
            order = tuple(graph.static_order())
            for key in order:
                item, proposal = records[key]
                change = self._prepare(requests[key], item, proposal)
                if not change:
                    continue
                path = Path(change.path).resolve()
                if path in paths:
                    raise ChangeConflict("每份正文只能选择一个提案")
                paths.add(path)
                self._check_dependencies(proposal, prepared)
                prepared[key] = change

            for change in prepared.values():
                self._save_original(change)

            results = []
            halted = False
            for key in order:
                status = "committed"
                if key in prepared:
                    if halted:
                        status = "skipped"
                    else:
                        try:
                            self._commit(prepared[key])
                        except (ChangeConflict, LookupError, ValueError):
                            status, halted = "conflict", True
                        except OSError:
                            status, halted = "verify", True
                results.append({"request_id": key, "status": status})
            return {"items": results, "complete": not halted}
