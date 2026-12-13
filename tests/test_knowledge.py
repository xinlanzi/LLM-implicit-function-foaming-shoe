# -*- coding: utf-8 -*-
"""T4 静态知识加载与 prompt 注入测试。"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from optimizer.config import Config
from optimizer.knowledge import (
    KnowledgeValidationError,
    load_knowledge_context,
    render_knowledge_section,
    sha256_file,
)
from optimizer.optimizer import PROMPT_TEMPLATE_VERSION, build_prompt


def _item(knowledge_id: str = "K-GEO-001", status: str = "approved") -> dict:
    return {
        "knowledge_id": knowledge_id,
        "version": "0.1.0",
        "status": status,
        "type": "geometry",
        "usage": "prompt_guidance",
        "statement": "优先保持连续传力路径。",
        "source_type": "meeting_minutes",
        "evidence_method": "team_discussion",
        "source_locator": {
            "url": "https://example.invalid/meeting",
            "page_or_table": "测试章节",
        },
        "applicability": {"material": "unknown"},
        "reviewer": "test-reviewer" if status == "approved" else "",
        "reviewed_at": "2026-12-13" if status == "approved" else "",
        "conflicts_with": [],
        "notes": "unit test",
    }


class KnowledgeLoaderTests(unittest.TestCase):
    def _write_manifest(self, tmp: Path, items: list[dict], *, bad_hash: bool = False) -> Path:
        knowledge_dir = tmp / "data" / "knowledge"
        knowledge_dir.mkdir(parents=True)
        items_path = knowledge_dir / "geometry_rules.json"
        items_path.write_text(json.dumps(items, ensure_ascii=False), encoding="utf-8")
        digest = sha256_file(items_path)
        if bad_hash:
            digest = "0" * 64
        manifest = {
            "manifest_version": "0.1.0",
            "prompt_template_version": PROMPT_TEMPLATE_VERSION,
            "knowledge_files": [
                {
                    "path": "data/knowledge/geometry_rules.json",
                    "sha256": digest,
                    "item_count": len(items),
                    "approved_count": sum(x.get("status") == "approved" for x in items),
                }
            ],
        }
        manifest_path = knowledge_dir / "KNOWLEDGE_MANIFEST.json"
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
        return manifest_path

    def test_approved_items_are_loaded_and_sorted(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            manifest_path = self._write_manifest(
                tmp, [_item("K-GEO-002"), _item("K-GEO-001")]
            )
            ctx = load_knowledge_context(manifest_path)
            self.assertTrue(ctx.enabled)
            self.assertEqual(ctx.injected_ids(), ["K-GEO-001", "K-GEO-002"])
            self.assertEqual(ctx.schema_version, "0.1.0")
            self.assertEqual(ctx.prompt_template_version, PROMPT_TEMPLATE_VERSION)

    def test_non_approved_items_are_not_injected(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            manifest_path = self._write_manifest(
                tmp, [_item("K-GEO-001", "proposed")]
            )
            ctx = load_knowledge_context(manifest_path)
            self.assertEqual(ctx.injected_ids(), [])
            self.assertEqual(render_knowledge_section(ctx), "")

    def test_missing_manifest_is_disabled_by_default(self):
        with tempfile.TemporaryDirectory() as td:
            missing = Path(td) / "missing.json"
            ctx = load_knowledge_context(missing)
            self.assertFalse(ctx.enabled)
            self.assertEqual(ctx.disabled_reason, "manifest_not_found")

    def test_required_missing_manifest_raises(self):
        with tempfile.TemporaryDirectory() as td:
            missing = Path(td) / "missing.json"
            with self.assertRaises(KnowledgeValidationError):
                load_knowledge_context(missing, required=True)

    def test_cli_disabled(self):
        ctx = load_knowledge_context(None, enabled=False)
        self.assertFalse(ctx.enabled)
        self.assertEqual(ctx.disabled_reason, "cli_disabled")

    def test_hash_mismatch_raises(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            manifest_path = self._write_manifest(tmp, [_item()], bad_hash=True)
            with self.assertRaisesRegex(KnowledgeValidationError, "哈希不匹配"):
                load_knowledge_context(manifest_path)

    def test_approved_without_reviewer_raises(self):
        item = _item()
        item["reviewer"] = ""
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            manifest_path = self._write_manifest(tmp, [item])
            with self.assertRaisesRegex(KnowledgeValidationError, "reviewer"):
                load_knowledge_context(manifest_path)

    def test_missing_source_locator_raises(self):
        item = _item()
        item["source_locator"] = {"title": "只有标题不足以定位"}
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            manifest_path = self._write_manifest(tmp, [item])
            with self.assertRaisesRegex(KnowledgeValidationError, "source_locator"):
                load_knowledge_context(manifest_path)

    def test_duplicate_ids_raise(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            manifest_path = self._write_manifest(tmp, [_item(), _item()])
            with self.assertRaisesRegex(KnowledgeValidationError, "重复"):
                load_knowledge_context(manifest_path)

    def test_conflicting_approved_items_raise(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            first = _item("K-GEO-001")
            second = _item("K-GEO-002")
            first["conflicts_with"] = ["K-GEO-002"]
            second["conflicts_with"] = ["K-GEO-001"]
            manifest_path = self._write_manifest(tmp, [first, second])
            with self.assertRaisesRegex(KnowledgeValidationError, "知识冲突"):
                load_knowledge_context(manifest_path)

    def test_invalid_semver_raises(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            item = _item()
            item["version"] = "v1"
            manifest_path = self._write_manifest(tmp, [item])
            with self.assertRaisesRegex(KnowledgeValidationError, "语义化版本"):
                load_knowledge_context(manifest_path)

    def test_prompt_version_mismatch_raises(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            manifest_path = self._write_manifest(tmp, [_item()])
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["prompt_template_version"] = "v9.9.9-wrong"
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaisesRegex(KnowledgeValidationError, "prompt_template_version"):
                load_knowledge_context(manifest_path)

    def test_manifest_count_mismatch_raises(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            manifest_path = self._write_manifest(tmp, [_item()])
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["knowledge_files"][0]["item_count"] = 99
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaisesRegex(KnowledgeValidationError, "item_count"):
                load_knowledge_context(manifest_path)


class PromptInjectionTests(unittest.TestCase):
    def _examples(self):
        return [
            {
                "sid": "S001",
                "terms": [],
                "coeffs": [],
                "score": 0.5,
                "tags": "",
            }
        ]

    def test_empty_context_keeps_prompt_unchanged(self):
        cfg = Config()
        baseline = build_prompt(
            "high_support_high_elasticity", self._examples(), None, 1, cfg
        )
        disabled = load_knowledge_context(None, enabled=False)
        with_disabled = build_prompt(
            "high_support_high_elasticity",
            self._examples(),
            None,
            1,
            cfg,
            knowledge_context=disabled,
        )
        self.assertEqual(baseline, with_disabled)

    def test_approved_knowledge_is_rendered(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            knowledge_dir = tmp / "data" / "knowledge"
            knowledge_dir.mkdir(parents=True)
            items_path = knowledge_dir / "geometry_rules.json"
            items_path.write_text(
                json.dumps([_item()], ensure_ascii=False), encoding="utf-8"
            )
            manifest = {
                "manifest_version": "0.1.0",
                "prompt_template_version": PROMPT_TEMPLATE_VERSION,
                "knowledge_files": [
                    {
                        "path": "data/knowledge/geometry_rules.json",
                        "sha256": sha256_file(items_path),
                        "item_count": 1,
                        "approved_count": 1,
                    }
                ],
            }
            manifest_path = knowledge_dir / "KNOWLEDGE_MANIFEST.json"
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            ctx = load_knowledge_context(manifest_path)

            cfg = Config()
            prompt = build_prompt(
                "high_support_high_elasticity",
                self._examples(),
                None,
                1,
                cfg,
                knowledge_context=ctx,
            )
            self.assertIn("[已批准的设计知识]", prompt)
            self.assertIn("K-GEO-001", prompt)
            self.assertIn("优先保持连续传力路径。", prompt)
            second_prompt = build_prompt(
                "high_support_high_elasticity",
                self._examples(),
                None,
                1,
                cfg,
                knowledge_context=ctx,
            )
            self.assertEqual(prompt, second_prompt)

    def test_proposed_knowledge_is_not_rendered(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            knowledge_dir = tmp / "data" / "knowledge"
            knowledge_dir.mkdir(parents=True)
            items_path = knowledge_dir / "geometry_rules.json"
            items_path.write_text(
                json.dumps([_item(status="proposed")], ensure_ascii=False),
                encoding="utf-8",
            )
            manifest = {
                "manifest_version": "0.1.0",
                "prompt_template_version": PROMPT_TEMPLATE_VERSION,
                "knowledge_files": [
                    {
                        "path": "data/knowledge/geometry_rules.json",
                        "sha256": sha256_file(items_path),
                        "item_count": 1,
                        "approved_count": 0,
                    }
                ],
            }
            manifest_path = knowledge_dir / "KNOWLEDGE_MANIFEST.json"
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            ctx = load_knowledge_context(manifest_path)

            cfg = Config()
            examples = self._examples()
            baseline = build_prompt(
                "high_support_high_elasticity", examples, None, 1, cfg
            )
            prompt = build_prompt(
                "high_support_high_elasticity",
                examples,
                None,
                1,
                cfg,
                knowledge_context=ctx,
            )
            self.assertEqual(prompt, baseline)
            self.assertNotIn("K-GEO-001", prompt)
            self.assertNotIn("[已批准的设计知识]", prompt)


if __name__ == "__main__":
    unittest.main()
