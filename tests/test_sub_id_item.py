import unittest

from scripts.sub_id import generate_sub_id, sub_id_problem


class SubIdItemIdTests(unittest.TestCase):
    def test_generated_sub_id_has_item_id(self):
        self.assertIsNone(sub_id_problem(generate_sub_id("trash_bin", "41728392854"), "41728392854"))

    def test_variant_field_allowed(self):
        self.assertIsNone(sub_id_problem("STPPicks-Bin-41728392854-FB20261213-A", "41728392854"))

    def test_legacy_forms_rejected(self):
        for s in ("", "----", "STPPicksFB1205----", "STPPicks-TrashBinFB20261203---", "sytable-STP12110700"):
            self.assertIsNotNone(sub_id_problem(s, "24814615774"), s)

    def test_v1_glued_form_accepted(self):
        self.assertIsNone(sub_id_problem("STPPicks-24814615774FB20261208---", "24814615774"))

    def test_item_mismatch_rejected(self):
        self.assertIn("ไม่ตรง", sub_id_problem("STPPicks-Bin-41728392854-FB20261213---", "111111111"))


if __name__ == "__main__":
    unittest.main()
