"""Automated tests for the Faculty Feedback & Academic Evaluation System."""

import os
import sys
import unittest

import fitz  # PyMuPDF

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

import faculty_review_pdf as pdf_gen
import faculty_review_storage as storage


class FacultyReviewTests(unittest.TestCase):
    def setUp(self):
        storage._FACULTY_MEMORY_STORE.clear()

    def tearDown(self):
        storage._FACULTY_MEMORY_STORE.clear()

    def _sample_review(self, rid="rev001", subject_id="dbms", case_id=1, model_id="mod_1"):
        qset = storage.get_questions_for_context(subject_id, case_id, model_id)
        ratings = {}
        for q in qset["ratings"]:
            ratings[q["id"]] = {"score": 5, "note": f"Strong coverage for {q['label']}"}
        mcqs = {q["id"]: q["options"][0] for q in qset["mcqs"]}
        comments = {
            "appreciated": "Real-world concurrency anomaly framing is excellent.",
            "missing_concepts": "Could add a brief note on serializability graphs.",
            "inaccuracies": "None observed.",
            "modifications": "Minor typo in step 2.",
            "recommendations": "Include one extra boundary test.",
            "additional_observations": "Ready for student rollout.",
        }
        return {
            "review_id": rid,
            "faculty_info": {
                "name": "Dr. Ananya Verma",
                "email": "ananya.verma@thapar.edu",
                "department": "Computer Science & Engineering",
                "designation": "Associate Professor",
            },
            "subject_id": subject_id,
            "subject_name": "Database Management Systems",
            "course_code": "UCS310",
            "case_id": case_id,
            "case_title": "The Vanishing Hour",
            "model_id": model_id,
            "model_title": "Model 1: Incident Discovery",
            "evaluation_date": "2026-11-30",
            "status": "finalized",
            "ratings": ratings,
            "mcqs": mcqs,
            "comments": comments,
        }

    def test_dynamic_question_scoping(self):
        q_dbms = storage.get_questions_for_context("dbms", 1, "mod_1")
        q_sd = storage.get_questions_for_context("sd", 1, "mod_1")
        dbms_ids = {q["id"] for q in q_dbms["ratings"]}
        sd_ids = {q["id"] for q in q_sd["ratings"]}
        self.assertIn("dbms_query_rigor", dbms_ids)
        self.assertNotIn("dbms_query_rigor", sd_ids)
        self.assertEqual(len(q_sd["mcqs"]), 5)
        self.assertEqual(len(q_sd["open_ended"]), 6)

    def test_multi_faculty_isolation_and_duplicate_detection(self):
        r_a = self._sample_review(rid="rev_a1")
        storage.save_review(r_a, user_key="user:prof_a")

        self.assertEqual(len(storage.load_faculty_reviews("user:prof_a")), 1)
        self.assertEqual(len(storage.load_faculty_reviews("user:prof_b")), 0)

        dup = storage.find_existing_review("dbms", 1, "mod_1", user_key="user:prof_a")
        self.assertIsNotNone(dup)
        self.assertEqual(dup["review_id"], "rev_a1")

        self.assertIsNone(storage.find_existing_review("dbms", 1, "mod_1", user_key="user:prof_b"))

    def test_validation_and_corrupted_storage_recovery(self):
        empty_rev = {"review_id": "empty1", "faculty_info": {"name": "Dr. X"}, "subject_id": "dbms", "case_id": 1, "model_id": "mod_1"}
        ok_empty, errs = storage.validate_review(empty_rev)
        self.assertFalse(ok_empty)
        self.assertTrue(any("empty" in e.lower() for e in errs))

        with self.assertRaises(ValueError):
            pdf_gen.generate_faculty_review_pdf(empty_rev)

        recovered, warn = storage.safe_parse_reviews_json("{corrupted_json", "user:prof_a")
        self.assertEqual(recovered, [])
        self.assertIsNotNone(warn)

    def test_json_export_import(self):
        r1 = self._sample_review(rid="rev_exp_1")
        storage.save_review(r1, user_key="user:prof_a")
        exported = storage.export_reviews_json("user:prof_a")

        ok_imp, _ = storage.import_reviews_json(exported, user_key="user:prof_c")
        self.assertTrue(ok_imp)
        loaded_c = storage.load_faculty_reviews("user:prof_c")
        self.assertEqual(len(loaded_c), 1)
        self.assertEqual(loaded_c[0]["review_id"], "rev_exp_1")

    def test_pdf_generation_and_multipage_long_comments(self):
        rev = self._sample_review(rid="rev_pdf_1")
        long_para = (
            "Detailed academic evaluation paragraph: The transaction isolation trace clearly "
            "demonstrates write-skew and dirty-read prevention under strict 2PL. " * 25
        )
        rev["comments"]["appreciated"] = f"{long_para}\n\n{long_para}\n\n{long_para}"
        rev["comments"]["recommendations"] = f"{long_para}\n\n{long_para}"

        fname = pdf_gen.build_pdf_filename(rev)
        self.assertEqual(fname, "FacultyReview_dbms_Case01_mod_1_2026_11_30.pdf")

        pdf_bytes = pdf_gen.generate_faculty_review_pdf(rev)
        self.assertTrue(pdf_bytes.startswith(b"%PDF-"))

        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
        self.assertGreaterEqual(doc.page_count, 3)
        full_text = "\n".join(page.get_text() for page in doc)
        self.assertIn("THAPAR INSTITUTE OF ENGINEERING & TECHNOLOGY", full_text)
        self.assertIn("Dr. Ananya Verma", full_text)
        self.assertIn("Database Management Systems", full_text)
        self.assertIn("The Vanishing Hour", full_text)
        self.assertIn("6 / 6", full_text)
        self.assertIn("write-skew and dirty-read prevention", full_text)
        doc.close()

    def test_multi_case_and_module_drafts_do_not_overwrite(self):
        r_m1 = self._sample_review(rid="dbms_c1_m1", subject_id="dbms", case_id=1, model_id="mod_1")
        r_m1["comments"]["appreciated"] = "Case 1 Module 1 feedback."
        storage.save_review(r_m1, user_key="user:prof_a")

        r_m2 = self._sample_review(rid="dbms_c1_m2", subject_id="dbms", case_id=1, model_id="mod_2")
        r_m2["comments"]["appreciated"] = "Case 1 Module 2 feedback."
        storage.save_review(r_m2, user_key="user:prof_a")

        r_c2 = self._sample_review(rid="dbms_c2_m1", subject_id="dbms", case_id=2, model_id="mod_1")
        r_c2["comments"]["appreciated"] = "Case 2 Module 1 feedback."
        storage.save_review(r_c2, user_key="user:prof_a")

        self.assertEqual(
            storage.find_existing_review("dbms", 1, "mod_1", "user:prof_a")["comments"]["appreciated"],
            "Case 1 Module 1 feedback.",
        )
        self.assertEqual(
            storage.find_existing_review("dbms", 1, "mod_2", "user:prof_a")["comments"]["appreciated"],
            "Case 1 Module 2 feedback.",
        )
        self.assertEqual(
            storage.find_existing_review("dbms", 2, "mod_1", "user:prof_a")["comments"]["appreciated"],
            "Case 2 Module 1 feedback.",
        )

        # Consolidated single PDF across all cases & modules
        cons_bytes = pdf_gen.generate_consolidated_faculty_report_pdf(
            storage.load_faculty_reviews("user:prof_a"),
            scope_label="Database Management Systems",
        )
        self.assertTrue(cons_bytes.startswith(b"%PDF-"))
        doc = fitz.open(stream=cons_bytes, filetype="pdf")
        self.assertGreaterEqual(doc.page_count, 2)
        text = "\n".join(p.get_text() for p in doc)
        self.assertIn("Consolidated Faculty Evaluation Report", text)
        self.assertIn("Case 1 Module 1 feedback.", text)
        self.assertIn("Case 1 Module 2 feedback.", text)
        self.assertIn("Case 2 Module 1 feedback.", text)
        doc.close()


if __name__ == "__main__":
    unittest.main()
