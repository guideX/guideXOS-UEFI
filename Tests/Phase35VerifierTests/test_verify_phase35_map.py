from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "Tools" / "Phase35"))
from verify_phase35 import (  # noqa: E402
    PERSISTENT_READ_SYMBOL,
    Rejected,
    verify_phase35_map,
)


class Phase35MapContractTests(unittest.TestCase):
    def verify(self, map_text: str, response_text: str, mode: str) -> dict:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            map_path = root / "guidexos.map"
            response_path = root / "link.rsp"
            map_path.write_text(map_text, encoding="utf-8")
            response_path.write_text(response_text, encoding="utf-8")
            return verify_phase35_map(map_path, response_path, mode)

    def symbol_line(self, address: str = "0000000010041234") -> str:
        return (
            "0001:0000060c       "
            f"{PERSISTENT_READ_SYMBOL} {address} f contract.obj\n"
        )

    def test_read_mode_accepts_dedicated_pal_symbol(self) -> None:
        result = self.verify(
            self.symbol_line("000040100000160c"), " /OUT:guidexos.exe\n", "success"
        )
        self.assertEqual(result["persistentReadSymbolAddress"], "0x000040100000160c")
        self.assertFalse(result["foreignLinkInputs"])

    def test_read_mode_rejects_missing_dedicated_pal_symbol(self) -> None:
        with self.assertRaisesRegex(Rejected, "PERSISTENT_READ_PAL_SYMBOL_MISSING"):
            self.verify("0001:00000000 other_symbol\n", "", "success")

    def test_read_mode_rejects_symbol_outside_kernel_range(self) -> None:
        with self.assertRaisesRegex(Rejected, "PERSISTENT_READ_PAL_SYMBOL_RANGE"):
            self.verify(self.symbol_line("0000402000001234"), "", "success")

    def test_no_read_mode_accepts_absent_read_symbol(self) -> None:
        result = self.verify("0001:00000000 other_symbol\n", "", "no-read")
        self.assertIsNone(result["persistentReadSymbolAddress"])
        self.assertTrue(result["noReadMode"])

    def test_no_read_mode_rejects_unexpected_read_symbol(self) -> None:
        with self.assertRaisesRegex(Rejected, "PERSISTENT_READ_PAL_SYMBOL_UNEXPECTED"):
            self.verify(self.symbol_line(), "", "no-read")

    def test_all_modes_reject_windows_link_inputs(self) -> None:
        with self.assertRaisesRegex(Rejected, "WINDOWS_LINK_INPUT:kernel32.lib"):
            self.verify(self.symbol_line("000040100000160c"), "kernel32.lib\n", "success")
        with self.assertRaisesRegex(Rejected, "WINDOWS_LINK_INPUT:user32.dll"):
            self.verify("", "user32.dll\n", "no-read")


if __name__ == "__main__":
    unittest.main()
