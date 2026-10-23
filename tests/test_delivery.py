"""Tests for delivery targets, YAML subset, note routing, and queues."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from literature_mcp.delivery import (
    _parse_simple_yaml,
    deliver_note,
    list_delivery_log,
    list_delivery_targets,
    list_note_queue,
    load_delivery_config,
    resolve_delivery_target,
)


EXAMPLE_YAML = """
defaults:
  notes_subdir: literature/notes
  cache_policy: factory_shared
targets:
  dea:
    project_root: "{dea}"
    bib: bib/dea.bib
    zotero_collection: "DEA"
    tags:
      - topic:dea
      - agent-reviewed
  endogeneity:
    project_root: "{endog}"
    bib: bib/endogeneity.bib
    zotero_collection: Endogeneity
    tags: ["topic:endogeneity", "agent-reviewed"]
"""


class TestParseSimpleYaml(unittest.TestCase):
    def test_nested_targets_and_block_list(self):
        parsed = _parse_simple_yaml(
            EXAMPLE_YAML.format(dea="D:/research/dea", endog="D:/research/endog")
        )
        self.assertEqual(parsed["defaults"]["notes_subdir"], "literature/notes")
        self.assertEqual(parsed["targets"]["dea"]["zotero_collection"], "DEA")
        self.assertEqual(
            parsed["targets"]["dea"]["tags"],
            ["topic:dea", "agent-reviewed"],
        )
        self.assertEqual(
            parsed["targets"]["endogeneity"]["tags"],
            ["topic:endogeneity", "agent-reviewed"],
        )


class TestDeliveryTargets(unittest.TestCase):
    def _workspace(self) -> tuple[Path, Path, Path, Path]:
        tmp = Path(tempfile.mkdtemp())
        dea = tmp / "dea-paper"
        endog = tmp / "endogeneity"
        (dea / "bib").mkdir(parents=True)
        (endog / "bib").mkdir(parents=True)
        (dea / "literature" / "notes").mkdir(parents=True)
        (endog / "literature" / "notes").mkdir(parents=True)
        (dea / "bib" / "dea.bib").write_text(
            '@article{mogstad2021a, title={2SLS}, author={Mogstad}, doi={10.1257/aer.20190221}}\n',
            encoding="utf-8",
        )
        (endog / "bib" / "endogeneity.bib").write_text(
            '@article{card1993, title={Schooling}, author={Card}}\n',
            encoding="utf-8",
        )
        config = tmp / "targets.yml"
        config.write_text(
            EXAMPLE_YAML.format(dea=str(dea).replace("\\", "/"), endog=str(endog).replace("\\", "/")),
            encoding="utf-8",
        )
        return tmp, dea, endog, config

    def test_list_and_resolve(self):
        _tmp, dea, _endog, config = self._workspace()
        listed = list_delivery_targets(config)
        self.assertTrue(listed["success"])
        self.assertEqual(listed["count"], 2)
        by_collection = resolve_delivery_target("DEA", path=config)
        self.assertTrue(by_collection["success"])
        self.assertEqual(by_collection["target_id"], "dea")
        self.assertEqual(Path(by_collection["project_root"]), dea)

    def test_deliver_note_and_log(self):
        tmp, dea, _endog, config = self._workspace()
        log_path = tmp / "delivery-log.json"
        source = tmp / "mogstad2021a.qmd"
        source.write_text("---\ntitle: draft\n---\n\nhello\n", encoding="utf-8")
        result = deliver_note(
            "mogstad2021a",
            "dea",
            source_path=str(source),
            config_path=config,
            log_path=log_path,
        )
        self.assertTrue(result["success"])
        dest = dea / "literature" / "notes" / "mogstad2021a.qmd"
        self.assertTrue(dest.is_file())
        self.assertIn("hello", dest.read_text(encoding="utf-8"))
        logged = list_delivery_log(target="dea", log_path=log_path)
        self.assertEqual(logged["count"], 1)
        self.assertEqual(logged["entries"][0]["citekey"], "mogstad2021a")

    def test_collection_queue_unread(self):
        _tmp, _dea, _endog, config = self._workspace()
        queue = list_note_queue("dea", config_path=config)
        self.assertTrue(queue["success"])
        self.assertEqual(queue["unread_count"], 1)
        self.assertEqual(queue["unread"][0]["citekey"], "mogstad2021a")
        self.assertEqual(queue["delivered_count"], 0)


if __name__ == "__main__":
    unittest.main()
