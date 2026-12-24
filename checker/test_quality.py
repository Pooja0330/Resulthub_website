import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from quality import is_non_exam_notice, is_personal_phd_result, is_vague_title


class QualityTests(unittest.TestCase):
    def test_non_exam_items_are_rejected(self):
        for title in (
            "Stock Exchange Disclosures Annual Secretarial Compliance Report AGMs & EGMs",
            "BEL - 2026 - 27 Q1 Financial Results",
            "Bid Corrigendum -I GEM/2026/B/8258856-C6",
            "Results Of The Tripurari Pournima State Level Boat Competition",
            "21 DEC 2026 Power Shutdown - Deulwada 21 DEC 2026 Foreign Students Under Iccr'S Scholarship Prog.",
            "Current Openings Recruitment Results Recruitment Results & Archive What are we looking for",
        ):
            self.assertTrue(is_non_exam_notice(title), title)

    def test_real_notices_are_kept(self):
        for title in (
            "SSC CGL Tier-I Result 2026",
            "Limited Departmental Competition Examination 2026 Result",
            "29 Sep 2026 Corrigendum dated 29.09.2026 in connection with CRP-CSA-XVI",
            "Examination postponed due to local festival",
            "Recruitment of Security Officer: Interview Schedule",
            "Rank Card of UGMAC-2026",
            "Notice Regarding Written Examination Schedule for Assistant Engineer",
        ):
            self.assertFalse(is_non_exam_notice(title), title)
            self.assertFalse(is_vague_title(title), title)

    def test_personal_phd_results(self):
        for title in ("Ph.D Notification for the result of Gayatri Swain", "PhD Result Notification-75 2026",
                      "Notice for Ph.D. Result Notification of Biswajit Dey"):
            self.assertTrue(is_personal_phd_result(title), title)
        for title in ("Dept of Law: Pre-PhD Admission Result 2026-27", "Interview schedule for Ph.D. Admission 2026-27",
                      "ICAR 2026 Score card - PhD", "Ph.D. Programs - 2026-27 : CBT Test Results"):
            self.assertFalse(is_personal_phd_result(title), title)

    def test_vague_titles(self):
        self.assertTrue(is_vague_title("Exam Schedule"))
        self.assertTrue(is_vague_title("Click here to Apply Online"))
        self.assertFalse(is_vague_title("GATE 2027 Admit Card"))


if __name__ == "__main__":
    unittest.main()
