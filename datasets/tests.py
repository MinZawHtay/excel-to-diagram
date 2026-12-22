from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase

from .merge_services import build_merged_dataset


class MultiFileMergeTests(SimpleTestCase):
    def make_csv(self, name, content):
        return SimpleUploadedFile(name, content.encode("utf-8"), content_type="text/csv")

    def test_merges_files_and_removes_exact_duplicate_rows(self):
        corehr = self.make_csv(
            "corehr.csv",
            "Employee,Department,Holding\nMg Mg,HR,UMG\nAung Aung,IT,UMG\n",
        )
        aftersales = self.make_csv(
            "aftersales.csv",
            "Employee,Department,Holding\nMg Mg,HR,UMG\nKyaw Kyaw,Service,UMG\n",
        )

        merged, stats = build_merged_dataset([corehr, aftersales])

        self.assertEqual(len(merged), 3)
        self.assertEqual(stats["duplicates_removed"], 1)
        self.assertEqual(stats["missing_after"], 0)
        self.assertEqual(stats["files_merged"], 2)

    def test_duplicate_key_can_be_selected_by_employee(self):
        first = self.make_csv(
            "first.csv",
            "Employee,Department,Holding\nMg Mg,HR,UMG\n",
        )
        second = self.make_csv(
            "second.csv",
            "Employee,Department,Holding\nMg Mg,IT,UMG\n",
        )

        merged, stats = build_merged_dataset(
            [first, second],
            duplicate_columns="Employee",
        )

        self.assertEqual(len(merged), 1)
        self.assertEqual(stats["duplicates_removed"], 1)

    def test_auto_fills_numeric_median_and_text_mode_and_removes_empty_column(self):
        first = self.make_csv(
            "first.csv",
            "Employee,Department,Score,Unused\nMg Mg,HR,10,\nAung Aung,,30,\n",
        )
        second = self.make_csv(
            "second.csv",
            "Employee,Department,Score,Unused\nKyaw Kyaw,HR,,\n",
        )

        merged, stats = build_merged_dataset([first, second])

        self.assertEqual(merged["Score"].tolist(), [10.0, 30.0, 20.0])
        self.assertEqual(merged["Department"].tolist(), ["HR", "HR", "HR"])
        self.assertNotIn("Unused", merged.columns)
        self.assertEqual(stats["missing_filled"], 2)
        self.assertEqual(stats["empty_columns_removed"], 1)
        self.assertEqual(stats["missing_after"], 0)
