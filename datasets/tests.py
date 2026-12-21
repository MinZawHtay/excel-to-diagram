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
        self.assertEqual(stats["missing_rows_removed"], 0)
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

    def test_drop_missing_rows_option(self):
        first = self.make_csv(
            "first.csv",
            "Employee,Department\nMg Mg,HR\nAung Aung,\n",
        )
        second = self.make_csv(
            "second.csv",
            "Employee,Department\nKyaw Kyaw,Service\n",
        )

        merged, stats = build_merged_dataset(
            [first, second],
            missing_strategy="drop",
        )

        self.assertEqual(len(merged), 2)
        self.assertGreater(stats["missing_before"], 0)
        self.assertEqual(stats["missing_rows_removed"], 1)
        self.assertEqual(stats["missing_after"], 0)
