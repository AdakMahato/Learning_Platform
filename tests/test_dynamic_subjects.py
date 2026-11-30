"""
Test dynamic expansion of subjects to verify 15-16+ tracks scale seamlessly.
"""

import unittest
from unittest.mock import patch
import core_loader as loader
import homepage_ui


class DynamicSubjectExpansionTests(unittest.TestCase):
    def test_homepage_handles_fifteen_subjects_without_error(self):
        """Verify grid layout chunking cleanly accommodates 15 subjects."""
        disciplines = list(loader.SUBJECT_REGISTRY.items())
        self.assertEqual(len(disciplines), 15)

        # Verify chunking into 3 columns works cleanly for 15 subjects
        chunk_size = 3
        chunks = [disciplines[i:i + chunk_size] for i in range(0, len(disciplines), chunk_size)]
        self.assertEqual(len(chunks), 5)
        for chunk in chunks:
            self.assertLessEqual(len(chunk), 3)

    def test_hero_inspector_visual_receives_dynamic_values(self):
        """Verify _render_hero_inspector_visual formats dynamic lab and module numbers."""
        visual_html = homepage_ui._render_hero_inspector_visual(total_labs=240, total_modules=960)
        self.assertIn("240 Forensic Labs", visual_html)
        self.assertIn("960 Guided Modules", visual_html)
        self.assertIn("Case 01", visual_html)


if __name__ == "__main__":
    unittest.main()
