import unittest
import vcs


class VcsTest(unittest.TestCase):
    def setUp(self):
        self.db = vcs.connect(":memory:")
        vcs.add_pupil(self.db, "T001", "Test Pupil", "P5")

    def test_grade_boundaries(self):
        self.assertEqual(vcs.grade(90)[0], "D1")
        self.assertEqual(vcs.grade(89.5)[0], "D2")
        self.assertEqual(vcs.grade(39)[0], "F9")
        self.assertRaises(ValueError, vcs.grade, 101)

    def test_report_and_correction(self):
        for s in vcs.CORE:
            vcs.record_mark(self.db, "T001", s, 2026, 3, 50)
        vcs.record_mark(self.db, "T001", "english", 2026, 3, 95)
        r = vcs.report(self.db, "T001", 2026, 3)
        self.assertEqual((len(r["results"]), r["aggregate"], r["division"]), (4, 19, "2"))

    def test_incomplete_has_no_division(self):
        vcs.record_mark(self.db, "T001", "English", 2026, 3, 70)
        self.assertIsNone(vcs.report(self.db, "T001", 2026, 3)["division"])

    def test_attendance(self):
        for day, s in [("2026-11-02", "P"), ("2026-11-03", "A"), ("2026-11-04", "L"), ("2026-11-05", "E")]:
            vcs.mark_attendance(self.db, "T001", s, day)
        self.assertEqual(vcs.attendance_summary(self.db, "P5")[0][2:], (2, 1, 66.7))

    def test_bad_input(self):
        self.assertRaises(ValueError, vcs.mark_attendance, self.db, "NONE", "P")
        self.assertRaises(ValueError, vcs.mark_attendance, self.db, "T001", "X")


if __name__ == "__main__":
    unittest.main()