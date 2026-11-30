"""Curriculum integrity test verifying all 147 cases and 643 modules across 8 disciplines."""

import os
import sys
import unittest

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

import core_loader as loader


class CurriculumIntegrityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.subjects = [loader.load_subject_data(sid) for sid in loader.SUBJECT_REGISTRY]

    def test_all_fifteen_subjects_present(self):
        self.assertEqual(len(self.subjects), 15)
        expected_sids = {
            "dbms", "ai", "se", "cloud", "oop", "dsa", "sd", "ip",
            "cn", "ca", "cc", "cog", "ml", "qc", "toc"
        }
        actual_sids = {s["meta"]["id"] for s in self.subjects}
        self.assertEqual(actual_sids, expected_sids)

    def test_core_eight_counts_preserved(self):
        core_sids = {"dbms", "ai", "se", "cloud", "oop", "dsa", "sd", "ip"}
        core_subjects = [s for s in self.subjects if s["meta"]["id"] in core_sids]
        total_core_stories = sum(len(s["stories"]) for s in core_subjects)
        total_core_modules = sum(
            len(loader.get_case_modules(s["meta"]["id"], st["id"]))
            for s in core_subjects
            for st in s["stories"]
        )
        self.assertEqual(total_core_stories, 147, f"Expected 147 core stories, found {total_core_stories}")
        self.assertEqual(total_core_modules, 643, f"Expected 643 core modules, found {total_core_modules}")

    def test_total_expanded_curriculum_counts(self):
        total_stories = sum(len(s["stories"]) for s in self.subjects)
        total_modules = sum(
            len(loader.get_case_modules(s["meta"]["id"], st["id"]))
            for s in self.subjects
            for st in s["stories"]
        )
        self.assertGreaterEqual(total_stories, 755, f"Expected >= 755 stories, found {total_stories}")
        self.assertGreaterEqual(total_modules, 3000, f"Expected >= 3000 modules, found {total_modules}")

    def test_story_schemas_and_uniqueness(self):
        for s in self.subjects:
            sid = s["meta"]["id"]
            seen_ids = set()
            for story in s["stories"]:
                cid = story.get("id")
                self.assertIsNotNone(cid, f"Story in {sid} missing 'id': {story}")
                self.assertNotIn(cid, seen_ids, f"Duplicate story id {cid} in {sid}")
                seen_ids.add(cid)
                self.assertTrue(story.get("title"), f"Story {cid} in {sid} missing 'title'")

    def test_module_blocks_well_formed(self):
        for s in self.subjects:
            sid = s["meta"]["id"]
            for story in s["stories"]:
                cid = story["id"]
                episodes = loader.get_case_modules(sid, cid)
                self.assertGreater(len(episodes), 0, f"Case {cid} in {sid} has 0 episodes")
                for ep_idx, ep in enumerate(episodes, start=1):
                    self.assertIn("title", ep, f"Module {ep_idx} in {sid} Case {cid} missing 'title'")
                    blocks = ep.get("blocks", [])
                    self.assertIsInstance(blocks, list, f"Blocks in {sid} Case {cid} Mod {ep_idx} is not list")
                    for b_idx, block in enumerate(blocks):
                        self.assertIn("type", block, f"Block {b_idx} in {sid} Case {cid} Mod {ep_idx} missing 'type'")


if __name__ == "__main__":
    unittest.main()
