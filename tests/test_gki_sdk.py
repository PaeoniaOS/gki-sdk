#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# SPDX-License-Identifier: MIT
"""Self-contained zero-blob unit tests for PaeoniaOS/gki-sdk."""

from __future__ import annotations

import os
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS_DIR = os.path.join(ROOT, "gki_porting_sdk", "tools")
sys.path.insert(0, TOOLS_DIR)

import _elfmod  # noqa: E402


def _make_minimal_dtb(prop_val: bytes = b"okay\x00") -> bytes:
    """Synthesize a minimal valid Flattened Device Tree (FDT v17) in memory."""
    strings = b"status\x00"
    aligned_val = prop_val + (b"\x00" * ((4 - (len(prop_val) % 4)) % 4))
    dt_struct = (
        struct.pack(">I", 1) + b"\x00\x00\x00\x00"
        + struct.pack(">III", 3, len(prop_val), 0) + aligned_val
        + struct.pack(">I", 2)
        + struct.pack(">I", 9)
    )
    mem_rsvmap = struct.pack(">QQ", 0, 0)
    off_mem_rsvmap = 40
    off_dt_struct = off_mem_rsvmap + len(mem_rsvmap)
    off_dt_strings = off_dt_struct + len(dt_struct)
    totalsize = off_dt_strings + len(strings)
    header = struct.pack(
        ">IIIIIIIIII",
        0xD00DFEED,
        totalsize,
        off_dt_struct,
        off_dt_strings,
        off_mem_rsvmap,
        17,
        16,
        0,
        len(strings),
        len(dt_struct),
    )
    return header + mem_rsvmap + dt_struct + strings


class TestGkiSdk(unittest.TestCase):
    def test_single_source_no_duplicate_top_tools(self) -> None:
        self.assertFalse(os.path.exists(os.path.join(ROOT, "tools")))
        self.assertTrue(os.path.isdir(TOOLS_DIR))

    def test_all_cli_scripts_compile_and_help(self) -> None:
        cli_scripts = [
            "abi-gate.py",
            "btf-diff.py",
            "dtbo-extract.py",
            "export-mod-symvers.py",
            "fdtdiff.py",
            "kcfi-ko-gate.py",
            "kmi-check.py",
            "mkdtboimg.py",
            "module-inventory.py",
        ]
        for script in cli_scripts:
            p = os.path.join(TOOLS_DIR, script)
            self.assertTrue(os.path.isfile(p), f"Missing {script}")
            proc = subprocess.run(
                [sys.executable, "-B", p, "--help"],
                capture_output=True,
                text=True,
                timeout=15,
            )
            self.assertIn(proc.returncode, (0, 2), f"{script} failed: {proc.stderr}")

    def test_mkdtboimg_and_dtbo_extract_roundtrip(self) -> None:
        dtb_a = _make_minimal_dtb(b"okay\x00")
        dtb_b = _make_minimal_dtb(b"disabled\x00")
        with tempfile.TemporaryDirectory() as td:
            f_a = os.path.join(td, "e0.dtbo")
            f_b = os.path.join(td, "e1.dtbo")
            img = os.path.join(td, "dtbo.img")
            Path(f_a).write_bytes(dtb_a)
            Path(f_b).write_bytes(dtb_b)
            subprocess.check_call(
                [sys.executable, "-B", os.path.join(TOOLS_DIR, "mkdtboimg.py"),
                 "--out", img, "--entry", f_a, "--entry", f_b]
            )
            info = subprocess.check_output(
                [sys.executable, "-B", os.path.join(TOOLS_DIR, "dtbo-extract.py"),
                 "--img", img, "--info"],
                text=True,
            )
            self.assertIn("entries=2", info)

    def test_fdtdiff_zero_and_nonzero_diff(self) -> None:
        dtb_a = _make_minimal_dtb(b"okay\x00")
        dtb_b = _make_minimal_dtb(b"disabled\x00")
        with tempfile.TemporaryDirectory() as td:
            f1 = os.path.join(td, "a.dtb")
            f2 = os.path.join(td, "b.dtb")
            Path(f1).write_bytes(dtb_a)
            Path(f2).write_bytes(dtb_a)
            out_same = subprocess.check_output(
                [sys.executable, "-B", os.path.join(TOOLS_DIR, "fdtdiff.py"), f1, f2],
                text=True,
            )
            self.assertIn("0", out_same)
            Path(f2).write_bytes(dtb_b)
            proc_diff = subprocess.run(
                [sys.executable, "-B", os.path.join(TOOLS_DIR, "fdtdiff.py"), f1, f2],
                capture_output=True,
                text=True,
            )
            self.assertIn("status", proc_diff.stdout)

    def test_kmi_check_strict_pass_and_crc_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            stock = os.path.join(td, "stock.symvers")
            ours = os.path.join(td, "our.symvers")
            Path(stock).write_text(
                "0x12345678\tprintk\tvmlinux\tEXPORT_SYMBOL\n",
                encoding="utf-8",
            )
            Path(ours).write_text(
                "0x12345678\tprintk\tvmlinux\tEXPORT_SYMBOL\n",
                encoding="utf-8",
            )
            pass_proc = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    os.path.join(TOOLS_DIR, "kmi-check.py"),
                    "--stock-symvers",
                    stock,
                    "--our-symvers",
                    ours,
                    "--strict-full-table",
                ],
                capture_output=True,
                text=True,
                timeout=15,
            )
            self.assertEqual(pass_proc.returncode, 0, pass_proc.stderr)

            Path(ours).write_text(
                "0xdeadbeef\tprintk\tvmlinux\tEXPORT_SYMBOL\n",
                encoding="utf-8",
            )
            fail_proc = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    os.path.join(TOOLS_DIR, "kmi-check.py"),
                    "--stock-symvers",
                    stock,
                    "--our-symvers",
                    ours,
                    "--strict-full-table",
                ],
                capture_output=True,
                text=True,
                timeout=15,
            )
            self.assertNotEqual(fail_proc.returncode, 0)
            self.assertIn("crc_diff=1", fail_proc.stderr)

    def test_elfmod_module_importable(self) -> None:
        self.assertTrue(hasattr(_elfmod, "KoElf"))


if __name__ == "__main__":
    unittest.main()
