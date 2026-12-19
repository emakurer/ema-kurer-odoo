import unittest
from pathlib import Path

from helpers import MODULE_ROOT


FORBIDDEN = (
    "b" + "urd",
    "f" + "irat",
)


class BrandGuardTests(unittest.TestCase):
    def test_module_files_omit_forbidden_brand_and_personal_names(self):
        skip_suffixes = {".png", ".pyc"}
        for path in MODULE_ROOT.rglob("*"):
            if not path.is_file() or path.suffix.lower() in skip_suffixes:
                continue
            text = path.read_text(encoding="utf-8", errors="ignore").lower()
            for token in FORBIDDEN:
                self.assertNotIn(token, text, f"{path} contains a forbidden name")


if __name__ == "__main__":
    unittest.main()
