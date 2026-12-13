# -*- coding: utf-8 -*-
"""静态先验知识清单加载与校验。

第一版只支持：
- 人工批准（status=approved）的 prompt_guidance 条目；
- manifest 文件哈希校验；
- 缺失 manifest 时显式禁用，不静默使用未审核知识。

本模块不连接 Kùzu、不做向量检索，也不把未验证的材料/工艺阈值变成硬约束。
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .config import PROJECT_ROOT

MANIFEST_SCHEMA_VERSION = "0.1.0"
PROMPT_TEMPLATE_VERSION = "v0.1.0-knowledge-0"

VALID_STATUSES = {"proposed", "approved", "conflicted", "deprecated"}
VALID_TYPES = {
    "geometry",
    "material",
    "process",
    "performance",
    "experiment",
    "literature",
    "meeting_decision",
}
VALID_USAGES = {"prompt_guidance", "hard_constraint"}
# 第一版不启用新的硬过滤规则；保留枚举是为了让未来扩展和错误提示更明确。
SUPPORTED_RUNTIME_USAGES = {"prompt_guidance"}
VALID_SOURCE_TYPES = {
    "paper",
    "dataset",
    "internal_experiment",
    "manufacturer",
    "simulation",
    "analytical",
    "meeting_minutes",
    "unverified",
}
VALID_EVIDENCE_METHODS = {
    "physical_test",
    "simulation",
    "analytical_derivation",
    "literature_review",
    "manufacturer_spec",
    "team_discussion",
    "unknown",
}

LOCATOR_FIELDS = (
    "url",
    "doi",
    "file_path",
    "page_or_table",
    "graph_node_id",
    "experiment_id",
    "source_id",
)

SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?$")


class KnowledgeValidationError(ValueError):
    """知识 manifest 或条目不符合当前 schema。"""


@dataclass(frozen=True)
class KnowledgeItem:
    knowledge_id: str
    version: str
    status: str
    type: str
    usage: str
    statement: str
    source_type: str
    evidence_method: str
    source_locator: Dict[str, Any]
    applicability: Dict[str, Any]
    reviewer: str = ""
    reviewed_at: str = ""
    conflicts_with: Tuple[str, ...] = ()
    notes: str = ""

    def to_log_dict(self) -> Dict[str, Any]:
        return {
            "knowledge_id": self.knowledge_id,
            "version": self.version,
            "status": self.status,
            "type": self.type,
            "usage": self.usage,
            "source_type": self.source_type,
            "evidence_method": self.evidence_method,
            "source_locator": self.source_locator,
            "applicability": self.applicability,
            "reviewer": self.reviewer,
            "reviewed_at": self.reviewed_at,
            "conflicts_with": list(self.conflicts_with),
            "notes": self.notes,
        }


@dataclass(frozen=True)
class KnowledgeContext:
    status: str
    manifest_path: Optional[str] = None
    manifest_sha256: Optional[str] = None
    schema_version: Optional[str] = None
    prompt_template_version: str = PROMPT_TEMPLATE_VERSION
    items: Tuple[KnowledgeItem, ...] = ()
    manifest: Dict[str, Any] = field(default_factory=dict)
    disabled_reason: Optional[str] = None

    @property
    def enabled(self) -> bool:
        return self.status == "enabled"

    def injected_items(self) -> Tuple[KnowledgeItem, ...]:
        """返回实际进入 prompt 的条目：approved + prompt_guidance，按 ID 稳定排序。"""
        if not self.enabled:
            return ()
        return tuple(
            sorted(
                (
                    item
                    for item in self.items
                    if item.status == "approved" and item.usage == "prompt_guidance"
                ),
                key=lambda item: item.knowledge_id,
            )
        )

    def injected_ids(self) -> List[str]:
        return [item.knowledge_id for item in self.injected_items()]

    def to_log_dict(self) -> Dict[str, Any]:
        injected = self.injected_items()
        approved_count = sum(item.status == "approved" for item in self.items)
        return {
            "status": self.status,
            "manifest_path": self.manifest_path,
            "manifest_sha256": self.manifest_sha256,
            "schema_version": self.schema_version,
            "prompt_template_version": self.prompt_template_version,
            "item_count": len(self.items),
            "approved_count": approved_count,
            "injected_count": len(injected),
            "injected_items": [item.to_log_dict() for item in injected],
            "disabled_reason": self.disabled_reason,
        }


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _resolve_project_path(path_str: str, manifest_path: Optional[Path] = None) -> Path:
    path = Path(path_str)
    if path.is_absolute():
        return path

    # 正式 manifest 位于 <project>/data/knowledge/，相对路径按项目根解析。
    # 测试临时目录保持同样结构；若项目根下不存在，再按 manifest 上三级解析。
    project_candidate = PROJECT_ROOT / path
    if project_candidate.exists():
        return project_candidate
    if manifest_path is not None:
        # manifest 位于 <root>/data/knowledge/，项目根是其上三级目录。
        manifest_root_candidate = manifest_path.parents[2] / path
        if manifest_root_candidate.exists():
            return manifest_root_candidate
    return project_candidate


def _require_str(value: Any, field_name: str, item_id: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise KnowledgeValidationError(f"知识条目 {item_id} 的 {field_name} 必须是非空字符串")
    return value.strip()


def _validate_semver(value: str, field_name: str, item_id: str) -> str:
    if not SEMVER_RE.fullmatch(value):
        raise KnowledgeValidationError(
            f"知识条目 {item_id} 的 {field_name}={value!r} 不是合法语义化版本，例如 0.1.0"
        )
    return value


def _validate_item(raw: Dict[str, Any], known_ids: set[str]) -> KnowledgeItem:
    if not isinstance(raw, dict):
        raise KnowledgeValidationError("知识条目必须是 JSON 对象")

    item_id = str(raw.get("knowledge_id") or "<missing-id>")
    knowledge_id = _require_str(raw.get("knowledge_id"), "knowledge_id", item_id)
    version = _validate_semver(
        _require_str(raw.get("version"), "version", knowledge_id),
        "version",
        knowledge_id,
    )
    status = _require_str(raw.get("status"), "status", knowledge_id)
    item_type = _require_str(raw.get("type"), "type", knowledge_id)
    usage = _require_str(raw.get("usage"), "usage", knowledge_id)
    statement = _require_str(raw.get("statement"), "statement", knowledge_id)
    source_type = _require_str(raw.get("source_type"), "source_type", knowledge_id)
    evidence_method = _require_str(raw.get("evidence_method"), "evidence_method", knowledge_id)

    if status not in VALID_STATUSES:
        raise KnowledgeValidationError(f"{knowledge_id}: 非法 status={status!r}")
    if item_type not in VALID_TYPES:
        raise KnowledgeValidationError(f"{knowledge_id}: 非法 type={item_type!r}")
    if usage not in VALID_USAGES:
        raise KnowledgeValidationError(f"{knowledge_id}: 非法 usage={usage!r}")
    if usage not in SUPPORTED_RUNTIME_USAGES:
        raise KnowledgeValidationError(
            f"{knowledge_id}: 第一版暂不支持 {usage}；请先完成数据依据、阈值和人工批准流程"
        )
    if source_type not in VALID_SOURCE_TYPES:
        raise KnowledgeValidationError(f"{knowledge_id}: 非法 source_type={source_type!r}")
    if evidence_method not in VALID_EVIDENCE_METHODS:
        raise KnowledgeValidationError(
            f"{knowledge_id}: 非法 evidence_method={evidence_method!r}"
        )

    source_locator = raw.get("source_locator")
    if not isinstance(source_locator, dict):
        raise KnowledgeValidationError(f"{knowledge_id}: source_locator 必须是对象")
    if not any(str(source_locator.get(key) or "").strip() for key in LOCATOR_FIELDS):
        raise KnowledgeValidationError(
            f"{knowledge_id}: source_locator 至少需要一个可定位字段：{', '.join(LOCATOR_FIELDS)}"
        )

    applicability = raw.get("applicability")
    if not isinstance(applicability, dict):
        raise KnowledgeValidationError(f"{knowledge_id}: applicability 必须是对象")

    reviewer = str(raw.get("reviewer") or "").strip()
    reviewed_at = str(raw.get("reviewed_at") or "").strip()
    if status == "approved":
        if not reviewer:
            raise KnowledgeValidationError(f"{knowledge_id}: approved 条目必须填写 reviewer")
        if not reviewed_at:
            raise KnowledgeValidationError(f"{knowledge_id}: approved 条目必须填写 reviewed_at")

    conflicts_with = raw.get("conflicts_with") or []
    if not isinstance(conflicts_with, list) or not all(isinstance(x, str) for x in conflicts_with):
        raise KnowledgeValidationError(f"{knowledge_id}: conflicts_with 必须是字符串列表")

    notes = str(raw.get("notes") or "")

    return KnowledgeItem(
        knowledge_id=knowledge_id,
        version=version,
        status=status,
        type=item_type,
        usage=usage,
        statement=statement,
        source_type=source_type,
        evidence_method=evidence_method,
        source_locator=source_locator,
        applicability=applicability,
        reviewer=reviewer,
        reviewed_at=reviewed_at,
        conflicts_with=tuple(x.strip() for x in conflicts_with if x.strip()),
        notes=notes,
    )


def _load_json(path: Path) -> Any:
    try:
        with path.open("r", encoding="utf-8") as handle:
            return json.load(handle)
    except FileNotFoundError as exc:
        raise KnowledgeValidationError(f"知识文件不存在：{path}") from exc
    except json.JSONDecodeError as exc:
        raise KnowledgeValidationError(f"知识文件 JSON 解析失败：{path}: {exc}") from exc


def load_knowledge_context(
    manifest_path: Optional[str | Path] = None,
    enabled: bool = True,
    required: bool = False,
) -> KnowledgeContext:
    """加载知识上下文。

    - enabled=False：返回 cli_disabled。
    - manifest 不存在且 required=False：返回 manifest_not_found，不阻断 mock 运行。
    - manifest 不存在且 required=True：抛出 KnowledgeValidationError。
    - manifest 或条目非法：抛出 KnowledgeValidationError，避免静默使用错误知识。
    """
    if not enabled:
        return KnowledgeContext(
            status="disabled",
            disabled_reason="cli_disabled",
        )

    if manifest_path is None:
        manifest_path = PROJECT_ROOT / "data" / "knowledge" / "KNOWLEDGE_MANIFEST.json"
    path = _resolve_project_path(str(manifest_path))

    if not path.exists():
        if required:
            raise KnowledgeValidationError(f"指定的知识 manifest 不存在：{path}")
        return KnowledgeContext(
            status="disabled",
            manifest_path=str(path),
            disabled_reason="manifest_not_found",
        )

    manifest_sha = sha256_file(path)
    manifest = _load_json(path)
    if not isinstance(manifest, dict):
        raise KnowledgeValidationError("KNOWLEDGE_MANIFEST.json 顶层必须是对象")

    schema_version = str(manifest.get("manifest_version") or "").strip()
    if not schema_version:
        raise KnowledgeValidationError("manifest 缺少 manifest_version")
    if not SEMVER_RE.fullmatch(schema_version):
        raise KnowledgeValidationError(
            f"manifest.manifest_version={schema_version!r} 不是合法语义化版本，例如 0.1.0"
        )

    prompt_version = str(
        manifest.get("prompt_template_version") or PROMPT_TEMPLATE_VERSION
    ).strip()
    if prompt_version != PROMPT_TEMPLATE_VERSION:
        raise KnowledgeValidationError(
            f"manifest.prompt_template_version={prompt_version!r}，"
            f"当前代码只支持 {PROMPT_TEMPLATE_VERSION!r}；请同步更新模板和测试"
        )

    knowledge_files = manifest.get("knowledge_files")
    if not isinstance(knowledge_files, list) or not knowledge_files:
        raise KnowledgeValidationError("manifest.knowledge_files 必须是非空列表")

    items: List[KnowledgeItem] = []
    seen_ids: set[str] = set()
    for file_entry in knowledge_files:
        if not isinstance(file_entry, dict):
            raise KnowledgeValidationError("knowledge_files 中每一项必须是对象")
        rel_path = file_entry.get("path")
        expected_sha = str(file_entry.get("sha256") or "").strip()
        if not isinstance(rel_path, str) or not rel_path.strip():
            raise KnowledgeValidationError("knowledge_files[].path 不能为空")
        if not expected_sha or expected_sha.startswith("TODO"):
            raise KnowledgeValidationError(
                f"知识文件 {rel_path} 缺少真实 SHA-256；模板中的 TODO 不能用于运行"
            )

        file_path = _resolve_project_path(rel_path, path)
        actual_sha = sha256_file(file_path)
        if actual_sha != expected_sha:
            raise KnowledgeValidationError(
                f"知识文件哈希不匹配：{rel_path}\n"
                f"manifest={expected_sha}\nactual  ={actual_sha}"
            )

        raw_items = _load_json(file_path)
        if not isinstance(raw_items, list):
            raise KnowledgeValidationError(f"知识文件顶层必须是数组：{rel_path}")

        expected_item_count = file_entry.get("item_count")
        if expected_item_count is not None and expected_item_count != len(raw_items):
            raise KnowledgeValidationError(
                f"{rel_path}: manifest item_count={expected_item_count}，"
                f"实际条目数={len(raw_items)}"
            )

        approved_in_file = 0
        for raw_item in raw_items:
            item = _validate_item(raw_item, seen_ids)
            if item.knowledge_id in seen_ids:
                raise KnowledgeValidationError(f"知识 ID 重复：{item.knowledge_id}")
            seen_ids.add(item.knowledge_id)
            if item.status == "approved":
                approved_in_file += 1
            items.append(item)

        expected_approved_count = file_entry.get("approved_count")
        if expected_approved_count is not None and expected_approved_count != approved_in_file:
            raise KnowledgeValidationError(
                f"{rel_path}: manifest approved_count={expected_approved_count}，"
                f"实际 approved 条目数={approved_in_file}"
            )

    items_by_id = {item.knowledge_id: item for item in items}
    for item in items:
        for conflict_id in item.conflicts_with:
            if conflict_id not in seen_ids:
                raise KnowledgeValidationError(
                    f"{item.knowledge_id} 引用了不存在的冲突条目：{conflict_id}"
                )

    # 两条都会进入 prompt 的 approved 知识若互相冲突，不能让模型自行裁决。
    for item in items:
        if item.status != "approved" or item.usage != "prompt_guidance":
            continue
        for conflict_id in item.conflicts_with:
            target = items_by_id[conflict_id]
            if target.status == "approved" and target.usage == "prompt_guidance":
                raise KnowledgeValidationError(
                    f"存在未解决的知识冲突：{item.knowledge_id} <-> {conflict_id}；"
                    "请先由团队标记 conflicted/deprecated 或修订条目"
                )

    return KnowledgeContext(
        status="enabled",
        manifest_path=str(path),
        manifest_sha256=manifest_sha,
        schema_version=schema_version,
        prompt_template_version=prompt_version,
        items=tuple(items),
        manifest=manifest,
        disabled_reason=None,
    )


def render_knowledge_section(context: Optional[KnowledgeContext]) -> str:
    """渲染进入 prompt 的已批准知识段落；无注入条目时返回空字符串。"""
    if context is None or not context.enabled:
        return ""
    injected = context.injected_items()
    if not injected:
        return ""

    lines = ["[已批准的设计知识]"]
    lines.append("以下内容是人工审核过的设计建议，不是模型输出，也不代表物理实测结论。")
    for item in injected:
        lines.append(f"- [{item.knowledge_id} {item.version}] {item.statement}")
    return "\n".join(lines)
