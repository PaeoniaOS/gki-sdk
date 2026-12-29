#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# SPDX-License-Identifier: MIT
"""Self-contained zero-blob unit tests covering all 9 CLI tools in PaeoniaOS/gki-sdk.

All binary fixtures (ELF64 .ko modules, vmlinux symbol/BTF blobs, FDT/DTBO overlays,
and Module.symvers tables) are synthesized in memory inside temporary directories so
zero compiled binaries or vendor blobs are ever stored in Git.
"""

from __future__ import annotations

import json
import os
import shutil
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

SHT_NULL = 0
SHT_PROGBITS = 1
SHT_SYMTAB = 2
SHT_STRTAB = 3
SHT_RELA = 4

SHF_ALLOC = 0x2
SHN_UNDEF = 0
SHN_ABS = 0xFFF1

STB_LOCAL = 0
STB_GLOBAL = 1
STB_WEAK = 2

R_AARCH64_CALL26 = 283
R_AARCH64_ADR_GOT_PAGE = 311


class _StringTable:
    def __init__(self) -> None:
        self._buf = bytearray(b"\x00")
        self._offsets: dict[str, int] = {"": 0}

    def add(self, text: str) -> int:
        if text in self._offsets:
            return self._offsets[text]
        off = len(self._buf)
        self._buf.extend(text.encode("ascii") + b"\x00")
        self._offsets[text] = off
        return off

    def to_bytes(self) -> bytes:
        return bytes(self._buf)


def _align8(buf: bytearray) -> None:
    rem = len(buf) % 8
    if rem:
        buf.extend(b"\x00" * (8 - rem))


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


def _make_overlay_dtbo(target_label: str = "soc_disp", status_val: bytes = b"okay\x00") -> bytes:
    """Synthesize a valid FDT overlay with /fragment@0 and /__fixups__."""
    st = _StringTable()
    # FDT string table does not require leading NUL, but _StringTable offsets are exact.
    off_target = st.add("target")
    off_status = st.add("status")
    off_label = st.add(target_label)

    def _begin(name: str) -> bytes:
        raw = name.encode("ascii") + b"\x00"
        pad = b"\x00" * ((4 - (len(raw) % 4)) % 4)
        return struct.pack(">I", 1) + raw + pad

    def _prop(name_off: int, val: bytes) -> bytes:
        pad = b"\x00" * ((4 - (len(val) % 4)) % 4)
        return struct.pack(">III", 3, len(val), name_off) + val + pad

    fixup_val = b"/fragment@0:target:0\x00"
    dt_struct = (
        _begin("")
        + _begin("fragment@0")
        + _prop(off_target, struct.pack(">I", 0xFFFFFFFF))
        + _begin("__overlay__")
        + _prop(off_status, status_val)
        + struct.pack(">I", 2)  # end __overlay__
        + struct.pack(">I", 2)  # end fragment@0
        + _begin("__fixups__")
        + _prop(off_label, fixup_val)
        + struct.pack(">I", 2)  # end __fixups__
        + struct.pack(">I", 2)  # end root
        + struct.pack(">I", 9)  # FDT_END
    )
    strings = st.to_bytes()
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


def _make_synthetic_ko(
    *,
    name: str = "demo_mod",
    vermagic: str = "6.18.67-4k SMP preempt mod_unload modversions aarch64",
    imports: list[str] | None = None,
    weak_undefs: list[str] | None = None,
    versions: dict[str, int] | None = None,
    use_legacy_versions: bool = False,
    exports: list[tuple[str, int, bool, str]] | None = None,
    this_module_size: int = 0x680,
    relocs: list[tuple[int, str, int, int]] | None = None,
    kcfi_typeids: dict[str, int] | None = None,
    modinfo_extra: list[str] | None = None,
    append_sig: bool = False,
    btf_blob: bytes | None = None,
    e_machine: int = 183,
) -> bytes:
    """Build a minimal valid 64-bit Little-Endian ELF64 relocatable object in memory."""
    imports = list(imports or [])
    weak_undefs = list(weak_undefs or [])
    versions = dict(versions or {})
    exports = list(exports or [])
    relocs = list(relocs or [])
    kcfi_typeids = dict(kcfi_typeids or {})
    modinfo_extra = list(modinfo_extra or [])

    shstr = _StringTable()
    strtab = _StringTable()

    # Section list: (name, sh_type, sh_flags, data, link, info, align, entsize)
    sections: list[dict] = [
        dict(name="", type=SHT_NULL, flags=0, data=b"", link=0, info=0, align=0, entsize=0),
        dict(name=".text", type=SHT_PROGBITS, flags=SHF_ALLOC | 0x4, data=b"\x1f\x20\x03\xd5" * 4, link=0, info=0, align=4, entsize=0),
    ]
    text_idx = 1

    if this_module_size >= 0:
        sections.append(
            dict(
                name=".gnu.linkonce.this_module",
                type=SHT_PROGBITS,
                flags=SHF_ALLOC | 0x1,
                data=b"\x00" * this_module_size,
                link=0,
                info=0,
                align=64,
                entsize=0,
            )
        )

    mi_items = [f"name={name}", f"vermagic={vermagic}", "license=GPL"] + modinfo_extra
    modinfo_bytes = b"\x00".join(s.encode("utf-8") for s in mi_items) + b"\x00"
    sections.append(
        dict(name=".modinfo", type=SHT_PROGBITS, flags=SHF_ALLOC, data=modinfo_bytes, link=0, info=0, align=1, entsize=0)
    )

    if versions:
        if use_legacy_versions:
            vbuf = bytearray()
            for sym, crc in versions.items():
                raw_name = sym.encode("ascii")[:55]
                vbuf.extend(struct.pack("<Q", crc))
                vbuf.extend(raw_name + b"\x00" * (56 - len(raw_name)))
            sections.append(
                dict(name="__versions", type=SHT_PROGBITS, flags=SHF_ALLOC, data=bytes(vbuf), link=0, info=0, align=8, entsize=0)
            )
        else:
            crc_buf = bytearray()
            name_buf = bytearray()
            for sym, crc in versions.items():
                crc_buf.extend(struct.pack("<I", crc))
                name_buf.extend(sym.encode("ascii") + b"\x00")
            sections.append(
                dict(name="__version_ext_crcs", type=SHT_PROGBITS, flags=SHF_ALLOC, data=bytes(crc_buf), link=0, info=0, align=4, entsize=0)
            )
            sections.append(
                dict(name="__version_ext_names", type=SHT_PROGBITS, flags=SHF_ALLOC, data=bytes(name_buf), link=0, info=0, align=1, entsize=0)
            )

    kcrctab_buf = bytearray()
    kcrctab_gpl_buf = bytearray()
    kstrtabns_buf = bytearray()
    kflagstab_buf = bytearray()
    export_sym_meta: list[tuple[str, bool, int, int | None, int]] = []
    for sym, crc, is_gpl, ns in exports:
        if is_gpl:
            crc_off = len(kcrctab_gpl_buf)
            kcrctab_gpl_buf.extend(struct.pack("<I", crc))
        else:
            crc_off = len(kcrctab_buf)
            kcrctab_buf.extend(struct.pack("<I", crc))
        ns_off: int | None = None
        if ns:
            ns_off = len(kstrtabns_buf)
            kstrtabns_buf.extend(ns.encode("ascii") + b"\x00")
        flag_off = len(kflagstab_buf)
        kflagstab_buf.append(0x01 if is_gpl else 0x00)
        export_sym_meta.append((sym, is_gpl, crc_off, ns_off, flag_off))

    kcrctab_idx = None
    kcrctab_gpl_idx = None
    kstrtabns_idx = None
    kflagstab_idx = None
    if kcrctab_buf:
        kcrctab_idx = len(sections)
        sections.append(dict(name="__kcrctab", type=SHT_PROGBITS, flags=SHF_ALLOC, data=bytes(kcrctab_buf), link=0, info=0, align=4, entsize=0))
    if kcrctab_gpl_buf:
        kcrctab_gpl_idx = len(sections)
        sections.append(dict(name="__kcrctab_gpl", type=SHT_PROGBITS, flags=SHF_ALLOC, data=bytes(kcrctab_gpl_buf), link=0, info=0, align=4, entsize=0))
    if kstrtabns_buf:
        kstrtabns_idx = len(sections)
        sections.append(dict(name="__ksymtab_strings", type=SHT_PROGBITS, flags=SHF_ALLOC, data=bytes(kstrtabns_buf), link=0, info=0, align=1, entsize=0))
    if kflagstab_buf:
        kflagstab_idx = len(sections)
        sections.append(dict(name="__kflagstab", type=SHT_PROGBITS, flags=SHF_ALLOC, data=bytes(kflagstab_buf), link=0, info=0, align=1, entsize=0))

    if btf_blob is not None:
        sections.append(dict(name=".BTF", type=SHT_PROGBITS, flags=SHF_ALLOC, data=btf_blob, link=0, info=0, align=8, entsize=0))

    # Build symbol table: null local symbol + global/weak symbols
    sym_records: list[tuple[int, int, int, int, int, int]] = [(0, 0, 0, 0, 0, 0)]
    sym_index_by_name: dict[str, int] = {}

    def _add_sym(sname: str, bind: int, st_type: int, shndx: int, val: int, size: int = 0) -> int:
        idx = len(sym_records)
        sym_records.append((strtab.add(sname), (bind << 4) | st_type, 0, shndx, val, size))
        sym_index_by_name[sname] = idx
        return idx

    for sname in imports:
        _add_sym(sname, STB_GLOBAL, 0, SHN_UNDEF, 0)
    for sname in weak_undefs:
        _add_sym(sname, STB_WEAK, 0, SHN_UNDEF, 0)
    for sym, is_gpl, crc_off, ns_off, flag_off in export_sym_meta:
        ksym_prefix = "__ksymtab_gpl_" if is_gpl else "__ksymtab_"
        _add_sym(ksym_prefix + sym, STB_GLOBAL, 1, text_idx, 0, 8)
        target_crc_idx = kcrctab_gpl_idx if is_gpl else kcrctab_idx
        assert target_crc_idx is not None
        _add_sym("__crc_" + sym, STB_GLOBAL, 1, target_crc_idx, crc_off, 4)
        if kflagstab_idx is not None:
            _add_sym("__flags_" + sym, STB_GLOBAL, 1, kflagstab_idx, flag_off, 1)
        if ns_off is not None and kstrtabns_idx is not None:
            _add_sym("__kstrtabns_" + sym, STB_GLOBAL, 1, kstrtabns_idx, ns_off, 1)
    for kname, kval in kcfi_typeids.items():
        _add_sym(kname, STB_GLOBAL, 0, SHN_ABS, kval, 0)
    for _off, rsym, _rtype, _radd in relocs:
        if rsym not in sym_index_by_name:
            _add_sym(rsym, STB_GLOBAL, 0, SHN_UNDEF, 0)

    symtab_bytes = b"".join(struct.pack("<IBBHQQ", *rec) for rec in sym_records)
    strtab_idx = len(sections)
    sections.append(dict(name=".strtab", type=SHT_STRTAB, flags=0, data=strtab.to_bytes(), link=0, info=0, align=1, entsize=0))
    symtab_idx = len(sections)
    sections.append(dict(name=".symtab", type=SHT_SYMTAB, flags=0, data=symtab_bytes, link=strtab_idx, info=1, align=8, entsize=24))

    if relocs:
        rela_buf = bytearray()
        for r_off, r_sym_name, r_type, r_addend in relocs:
            r_sym_idx = sym_index_by_name[r_sym_name]
            r_info = (r_sym_idx << 32) | (r_type & 0xFFFFFFFF)
            rela_buf.extend(struct.pack("<QQq", r_off, r_info, r_addend))
        sections.append(
            dict(name=".rela.text", type=SHT_RELA, flags=0, data=bytes(rela_buf), link=symtab_idx, info=text_idx, align=8, entsize=24)
        )

    shstr_idx = len(sections)
    sections.append(dict(name=".shstrtab", type=SHT_STRTAB, flags=0, data=b"", link=0, info=0, align=1, entsize=0))
    for sec in sections:
        sec["name_off"] = shstr.add(sec["name"])
    sections[shstr_idx]["data"] = shstr.to_bytes()

    blob = bytearray(64)  # Reserve ELF64 header
    for sec in sections:
        if sec["type"] == SHT_NULL:
            sec["off"] = 0
            continue
        _align8(blob)
        sec["off"] = len(blob)
        blob.extend(sec["data"])

    _align8(blob)
    e_shoff = len(blob)
    for sec in sections:
        blob.extend(
            struct.pack(
                "<IIQQQQIIQQ",
                sec["name_off"],
                sec["type"],
                sec["flags"],
                0,
                sec["off"],
                len(sec["data"]),
                sec["link"],
                sec["info"],
                sec["align"],
                sec["entsize"],
            )
        )

    e_ident = b"\x7fELF\x02\x01\x01" + b"\x00" * 9
    ehdr = struct.pack(
        "<16sHHIQQQIHHHHHH",
        e_ident,
        1,          # ET_REL
        e_machine,
        1,          # EV_CURRENT
        0,          # e_entry
        0,          # e_phoff
        e_shoff,
        0,          # e_flags
        64,         # e_ehsize
        0,          # e_phentsize
        0,          # e_phnum
        64,         # e_shentsize
        len(sections),
        shstr_idx,
    )
    blob[:64] = ehdr
    if append_sig:
        blob.extend(b"~Module signature appended~\n")
    return bytes(blob)


def _make_synthetic_btf(
    *,
    struct_name: str = "demo_ctx",
    members: list[tuple[str, int, int]] | None = None,
    struct_size_bits: int = 128,
    func_name: str = "demo_hook",
    func_param_types: list[tuple[str, int]] | None = None,
) -> bytes:
    """Synthesize a minimal valid BTF v1 binary blob (magic 0xEB9F) in memory.

    Type IDs:
      1 = INT u32
      2 = INT u64
      3 = PTR -> u32
      4 = STRUCT <struct_name>
      5 = FUNC_PROTO
      6 = FUNC <func_name>
    """
    st = _StringTable()
    members = members if members is not None else [("flags", 1, 0), ("ts", 2, 64)]
    func_param_types = func_param_types if func_param_types is not None else [("ctx", 3), ("flags", 1)]

    types = bytearray()
    # 1: INT u32
    types.extend(struct.pack("<IIII", st.add("u32"), 1 << 24, 4, 32))
    # 2: INT u64
    types.extend(struct.pack("<IIII", st.add("u64"), 1 << 24, 8, 64))
    # 3: PTR -> u32 (tid 1)
    types.extend(struct.pack("<III", 0, 2 << 24, 1))
    # 4: STRUCT
    types.extend(struct.pack("<III", st.add(struct_name), (4 << 24) | len(members), struct_size_bits))
    for mname, mtype, bit_off in members:
        types.extend(struct.pack("<III", st.add(mname), mtype, bit_off))
    # 5: FUNC_PROTO
    types.extend(struct.pack("<III", 0, (13 << 24) | len(func_param_types), 0))
    for pname, ptype in func_param_types:
        types.extend(struct.pack("<II", st.add(pname), ptype))
    # 6: FUNC -> proto tid 5
    types.extend(struct.pack("<III", st.add(func_name), 12 << 24, 5))

    strs = st.to_bytes()
    hdr = struct.pack("<HBBIIIII", 0xEB9F, 1, 0, 24, 0, len(types), len(types), len(strs))
    return hdr + bytes(types) + strs


class TestGkiSdk(unittest.TestCase):
    def _run_tool(self, script: str, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-B", os.path.join(TOOLS_DIR, script), *args],
            capture_output=True,
            text=True,
            timeout=15,
        )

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
            proc = self._run_tool(script, "--help")
            self.assertIn(proc.returncode, (0, 2), f"{script} failed: {proc.stderr}")

    def test_elfmod_parses_ext_and_legacy_versions_and_rejects_bad_file(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p_ext = Path(td) / "ext.ko"
            p_ext.write_bytes(
                _make_synthetic_ko(
                    name="ext_mod",
                    imports=["printk", "foo_sym"],
                    versions={"printk": 0x12345678, "foo_sym": 0xCAFEBABE},
                    exports=[("bar_sym", 0xAABBCCDD, True, "DEMO_NS")],
                )
            )
            elf = _elfmod.KoElf(str(p_ext))
            self.assertEqual(elf.versions(), {"printk": 0x12345678, "foo_sym": 0xCAFEBABE})
            self.assertEqual(elf.imports(), ["foo_sym", "printk"])
            self.assertEqual(elf.exports(), {"bar_sym"})
            self.assertEqual(
                elf.export_details()["bar_sym"],
                (0xAABBCCDD, "EXPORT_SYMBOL_GPL", "DEMO_NS"),
            )

            p_leg = Path(td) / "leg.ko"
            p_leg.write_bytes(
                _make_synthetic_ko(
                    name="leg_mod",
                    versions={"printk": 0x11112222},
                    use_legacy_versions=True,
                )
            )
            self.assertEqual(_elfmod.KoElf(str(p_leg)).versions(), {"printk": 0x11112222})

            p_bad = Path(td) / "bad.ko"
            p_bad.write_bytes(b"NOT_AN_ELF_FILE")
            with self.assertRaises(ValueError):
                _elfmod.KoElf(str(p_bad))

    def test_abi_gate_pass_and_failures(self) -> None:
        vermagic = "6.18.67-4k SMP preempt mod_unload modversions aarch64"
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            mod_dir = td_path / "vendor_boot"
            mod_dir.mkdir()
            symvers = td_path / "vmlinux.symvers"
            symvers.write_text("0x12345678\tprintk\tvmlinux\tEXPORT_SYMBOL\n", encoding="utf-8")

            (mod_dir / "provider.ko").write_bytes(
                _make_synthetic_ko(
                    name="provider",
                    vermagic=vermagic,
                    imports=["printk"],
                    versions={"printk": 0x12345678},
                    exports=[("prov_api", 0x55667788, False, "")],
                )
            )
            (mod_dir / "consumer.ko").write_bytes(
                _make_synthetic_ko(
                    name="consumer",
                    vermagic=vermagic,
                    imports=["printk", "prov_api"],
                    versions={"printk": 0x12345678, "prov_api": 0x55667788},
                )
            )
            json_out = td_path / "abi.json"
            md_out = td_path / "abi.md"
            ok = self._run_tool(
                "abi-gate.py",
                "--our-symvers", str(symvers),
                "--moddir", f"vendor_boot={mod_dir}",
                "--expect-vermagic", vermagic,
                "--json", str(json_out),
                "--out", str(md_out),
            )
            self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
            report = json.loads(json_out.read_text(encoding="utf-8"))
            self.assertTrue(report["passed"])
            self.assertEqual(report["modules"], 2)

            # Negative 1: kernel CRC drift
            bad_crc = td_path / "consumer_bad_crc.ko"
            bad_crc.write_bytes(
                _make_synthetic_ko(
                    name="consumer",
                    vermagic=vermagic,
                    imports=["printk", "prov_api"],
                    versions={"printk": 0xDEADBEEF, "prov_api": 0x55667788},
                )
            )
            fail_crc = self._run_tool(
                "abi-gate.py",
                "--our-symvers", str(symvers),
                "--moddir", f"vendor_boot={mod_dir}",
                "--replace", f"vendor_boot:consumer.ko={bad_crc}",
                "--json", str(json_out),
            )
            self.assertNotEqual(fail_crc.returncode, 0)
            rep_crc = json.loads(json_out.read_text(encoding="utf-8"))
            self.assertFalse(rep_crc["passed"])
            self.assertEqual(len(rep_crc["kernel_crc_mismatch"]), 1)

            # Negative 2: unresolved import + vermagic mismatch
            bad_imp = td_path / "consumer_missing.ko"
            bad_imp.write_bytes(
                _make_synthetic_ko(
                    name="consumer",
                    vermagic="6.18.67-4k-dirty SMP preempt mod_unload modversions aarch64",
                    imports=["printk", "missing_sym"],
                    versions={"printk": 0x12345678},
                )
            )
            fail_imp = self._run_tool(
                "abi-gate.py",
                "--our-symvers", str(symvers),
                "--moddir", f"vendor_boot={mod_dir}",
                "--replace", f"vendor_boot:consumer.ko={bad_imp}",
                "--expect-vermagic", vermagic,
                "--json", str(json_out),
            )
            self.assertNotEqual(fail_imp.returncode, 0)
            rep_imp = json.loads(json_out.read_text(encoding="utf-8"))
            self.assertIn("vendor_boot:consumer.ko", rep_imp["unresolved"])
            self.assertEqual(len(rep_imp["vermagic_mismatch"]), 1)

            # Negative 3: unsigned module hitting protected symbol with --fail-on-protected
            prot = td_path / "protected.txt"
            prot.write_text("printk\n", encoding="utf-8")
            fail_prot = self._run_tool(
                "abi-gate.py",
                "--our-symvers", str(symvers),
                "--moddir", f"vendor_boot={mod_dir}",
                "--protected-list", str(prot),
                "--fail-on-protected",
            )
            self.assertNotEqual(fail_prot.returncode, 0)

    def test_kcfi_ko_gate_pass_and_failures(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            good_ko = td_path / "good.ko"
            good_ko.write_bytes(
                _make_synthetic_ko(
                    name="good",
                    this_module_size=0x680,
                    relocs=[(0, "printk", R_AARCH64_CALL26, 0)],
                    kcfi_typeids={"__kcfi_typeid_demo_fn": 0x11223344},
                    append_sig=True,
                )
            )
            json_out = td_path / "kcfi.json"
            ok = self._run_tool("kcfi-ko-gate.py", "--ko", str(good_ko), "--json", str(json_out))
            self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
            res = json.loads(json_out.read_text(encoding="utf-8"))
            self.assertTrue(res["passed"])
            self.assertEqual(res["modules"][0]["got_relocation_count"], 0)
            self.assertTrue(res["modules"][0]["signed_pkcs7"])

            # Negative 1: wrong .this_module size
            bad_sz = td_path / "bad_sz.ko"
            bad_sz.write_bytes(_make_synthetic_ko(name="bad_sz", this_module_size=0x640))
            fail_sz = self._run_tool("kcfi-ko-gate.py", "--ko", str(bad_sz))
            self.assertNotEqual(fail_sz.returncode, 0)
            self.assertIn("0x640", fail_sz.stderr)

            # Negative 2: forbidden ARM64 GOT relocation (311) + weak undefined symbol
            bad_got = td_path / "bad_got.ko"
            bad_got.write_bytes(
                _make_synthetic_ko(
                    name="bad_got",
                    this_module_size=0x680,
                    weak_undefs=["weak_opt_sym"],
                    relocs=[(8, "printk", R_AARCH64_ADR_GOT_PAGE, 0)],
                )
            )
            fail_got = self._run_tool("kcfi-ko-gate.py", "--ko", str(bad_got), "--json", str(json_out))
            self.assertNotEqual(fail_got.returncode, 0)
            rep_got = json.loads(json_out.read_text(encoding="utf-8"))
            self.assertEqual(rep_got["modules"][0]["got_relocation_count"], 1)
            self.assertEqual(rep_got["modules"][0]["weak_undef_symbols"], ["weak_opt_sym"])

            # Optional vmlinux KCFI typeid cross-check when nm is available on host
            if shutil.which("nm"):
                vmlinux_ok = td_path / "vmlinux_ok"
                vmlinux_ok.write_bytes(
                    _make_synthetic_ko(
                        name="vmlinux",
                        kcfi_typeids={"__kcfi_typeid_demo_fn": 0x11223344},
                    )
                )
                self.assertEqual(
                    self._run_tool("kcfi-ko-gate.py", "--ko", str(good_ko), "--vmlinux", str(vmlinux_ok)).returncode,
                    0,
                )
                vmlinux_bad = td_path / "vmlinux_bad"
                vmlinux_bad.write_bytes(
                    _make_synthetic_ko(
                        name="vmlinux",
                        kcfi_typeids={"__kcfi_typeid_demo_fn": 0x99887766},
                    )
                )
                fail_kcfi = self._run_tool("kcfi-ko-gate.py", "--ko", str(good_ko), "--vmlinux", str(vmlinux_bad))
                self.assertNotEqual(fail_kcfi.returncode, 0)
                self.assertIn("KCFI typeid mismatches=1", fail_kcfi.stderr)

    def test_export_mod_symvers_pass_and_crc_conflict(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            d1 = td_path / "d1"
            d2 = td_path / "d2"
            d1.mkdir()
            d2.mkdir()
            (d1 / "alpha.ko").write_bytes(
                _make_synthetic_ko(
                    name="alpha",
                    exports=[
                        ("alpha_pub", 0x01020304, False, ""),
                        ("alpha_gpl", 0x05060708, True, "ALPHA_NS"),
                    ],
                )
            )
            out_sym = td_path / "vendor-modules.symvers"
            ok = self._run_tool("export-mod-symvers.py", "--moddir", f"vendor_dlkm={d1}", "--out", str(out_sym))
            self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
            txt = out_sym.read_text(encoding="utf-8")
            self.assertIn("0x01020304\talpha_pub\tvendor_dlkm/alpha\tEXPORT_SYMBOL\t", txt)
            self.assertIn("0x05060708\talpha_gpl\tvendor_dlkm/alpha\tEXPORT_SYMBOL_GPL\tALPHA_NS", txt)

            # Negative: conflicting CRC across two modules exporting same symbol
            (d2 / "beta.ko").write_bytes(
                _make_synthetic_ko(
                    name="beta",
                    exports=[("alpha_pub", 0xDEADBEEF, False, "")],
                )
            )
            conflict = self._run_tool(
                "export-mod-symvers.py",
                "--moddir", f"vendor_dlkm={d1}",
                "--moddir", f"odm_dlkm={d2}",
                "--out", str(out_sym),
            )
            self.assertNotEqual(conflict.returncode, 0)
            self.assertIn("CRC", conflict.stderr)

    def test_module_inventory_full_and_closure_and_errors(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            vb = td_path / "vendor_boot"
            vd = td_path / "vendor_dlkm"
            vb.mkdir()
            vd.mkdir()
            symvers = td_path / "Module.symvers"
            symvers.write_text("0x12345678\tprintk\tvmlinux\tEXPORT_SYMBOL\n", encoding="utf-8")

            (vb / "base.ko").write_bytes(
                _make_synthetic_ko(
                    name="base",
                    imports=["printk"],
                    versions={"printk": 0x12345678},
                    exports=[("base_init_hw", 0x11111111, False, "")],
                    modinfo_extra=["parmtype=debug:int", "parm=debug:enable verbose logs", "firmware=base_fw.bin"],
                )
            )
            (vd / "helper.ko").write_bytes(
                _make_synthetic_ko(
                    name="helper",
                    imports=["printk"],
                    versions={"printk": 0x12345678},
                )
            )
            (vd / "top.ko").write_bytes(
                _make_synthetic_ko(
                    name="top",
                    imports=["printk", "base_init_hw"],
                    versions={"printk": 0x12345678, "base_init_hw": 0x11111111},
                    modinfo_extra=["depends=base", "softdep=pre: helper"],
                )
            )

            inv_md = td_path / "inv.md"
            cls_md = td_path / "closure.md"
            cls_json = td_path / "closure.json"
            ok = self._run_tool(
                "module-inventory.py",
                "--kernel-symvers", str(symvers),
                "--tree", f"vendor_boot:{vb}",
                "--tree", f"vendor_dlkm:{vd}",
                "--out", str(inv_md),
                "--closure", "top",
                "--closure-out", str(cls_md),
                "--closure-json", str(cls_json),
            )
            self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
            inv_data = json.loads((td_path / "inv.md.json").read_text(encoding="utf-8"))
            self.assertEqual(inv_data["unresolved"], {})
            self.assertEqual(inv_data["vers_mismatch_count"], 0)
            self.assertGreaterEqual(inv_data["dep_edges"], 1)

            cls_data = json.loads(cls_json.read_text(encoding="utf-8"))
            order = [item["modname"] for item in cls_data["ordered"]]
            self.assertEqual(cls_data["count"], 3)
            self.assertLess(order.index("base"), order.index("top"))
            self.assertLess(order.index("helper"), order.index("top"))
            base_entry = [item for item in cls_data["ordered"] if item["modname"] == "base"][0]
            self.assertEqual(base_entry["firmware"], ["base_fw.bin"])
            self.assertEqual(base_entry["parmtypes"][0]["name"], "debug")

            # Negative: unknown closure target exits non-zero
            bad_target = self._run_tool(
                "module-inventory.py",
                "--tree", f"vendor_boot:{vb}",
                "--closure", "nonexistent_mod",
            )
            self.assertNotEqual(bad_target.returncode, 0)

            # Negative: unresolved import & CRC drift surfaced in inventory JSON
            (vd / "broken.ko").write_bytes(
                _make_synthetic_ko(
                    name="broken",
                    imports=["printk", "missing_kernel_sym"],
                    versions={"printk": 0x99999999},
                )
            )
            inv_bad = td_path / "inv_bad.md"
            ok_bad = self._run_tool(
                "module-inventory.py",
                "--kernel-symvers", str(symvers),
                "--tree", f"vendor_dlkm:{vd}",
                "--out", str(inv_bad),
            )
            self.assertEqual(ok_bad.returncode, 0, ok_bad.stderr)
            bad_data = json.loads((td_path / "inv_bad.md.json").read_text(encoding="utf-8"))
            self.assertIn("vendor_dlkm/broken.ko", bad_data["unresolved"])
            self.assertEqual(bad_data["vers_mismatch_count"], 1)

    def test_btf_diff_raw_and_elf_and_invalid_input(self) -> None:
        btf_a = _make_synthetic_btf(
            members=[("flags", 1, 0), ("ts", 2, 64)],
            struct_size_bits=128,
            func_param_types=[("ctx", 3), ("flags", 1)],
        )
        btf_b = _make_synthetic_btf(
            members=[("flags", 1, 0), ("ts", 2, 64), ("extra", 1, 128)],
            struct_size_bits=192,
            func_param_types=[("ctx", 3), ("flags", 2)],
        )
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            raw_a = td_path / "Image.a"
            raw_a_copy = td_path / "Image.a2"
            raw_b = td_path / "Image.b"
            raw_a.write_bytes(b"\x00" * 64 + btf_a + b"\x00" * 16)
            raw_a_copy.write_bytes(b"\x00" * 32 + btf_a + b"\x00" * 8)
            raw_b.write_bytes(b"\x00" * 64 + btf_b + b"\x00" * 16)

            same = self._run_tool(
                "btf-diff.py",
                "--a", str(raw_a),
                "--b", str(raw_a_copy),
                "--struct", "demo_ctx",
                "--func", "demo_hook",
            )
            self.assertEqual(same.returncode, 0, same.stderr)
            self.assertIn("== struct demo_ctx", same.stdout)
            self.assertNotIn("仅自编", same.stdout)

            diff = self._run_tool(
                "btf-diff.py",
                "--a", str(raw_a),
                "--b", str(raw_b),
                "--struct", "demo_ctx",
                "--func", "demo_hook",
            )
            self.assertEqual(diff.returncode, 0, diff.stderr)
            self.assertIn("extra", diff.stdout)
            self.assertIn("u64", diff.stdout)

            # ELF64 .BTF section path (pure Python, zero readelf dependency)
            elf_b = td_path / "vmlinux_btf"
            elf_b.write_bytes(_make_synthetic_ko(name="vmlinux", btf_blob=btf_b))
            elf_diff = self._run_tool(
                "btf-diff.py",
                "--a", str(raw_a),
                "--b", str(elf_b),
                "--struct", "demo_ctx",
            )
            self.assertEqual(elf_diff.returncode, 0, elf_diff.stderr)
            self.assertIn("extra", elf_diff.stdout)

            # Negative: file without BTF magic exits non-zero
            bad_img = td_path / "no_btf.bin"
            bad_img.write_bytes(b"\x00" * 128)
            fail_btf = self._run_tool("btf-diff.py", "--a", str(bad_img), "--b", str(raw_a))
            self.assertNotEqual(fail_btf.returncode, 0)

    def test_mkdtboimg_and_dtbo_extract_roundtrip_and_errors(self) -> None:
        dtb_a = _make_minimal_dtb(b"okay\x00")
        dtb_b = _make_minimal_dtb(b"disabled\x00")
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            f_a = td_path / "e0.dtbo"
            f_b = td_path / "e1.dtbo"
            img = td_path / "dtbo.img"
            out_dir = td_path / "unpacked"
            f_a.write_bytes(dtb_a)
            f_b.write_bytes(dtb_b)

            pack_proc = self._run_tool(
                "mkdtboimg.py",
                "--out", str(img),
                "--entry", f"{f_a}:id=0x090f0000,rev=1",
                "--entry", f"{f_b}:id=0x090f0001,rev=2",
            )
            self.assertEqual(pack_proc.returncode, 0, pack_proc.stderr)

            mk_info = self._run_tool("mkdtboimg.py", "--info", str(img))
            self.assertEqual(mk_info.returncode, 0, mk_info.stderr)
            self.assertIn("count=2", mk_info.stdout)
            self.assertIn("0x090f0000", mk_info.stdout)

            ext_proc = self._run_tool("dtbo-extract.py", "--img", str(img), "--info", "--out", str(out_dir))
            self.assertEqual(ext_proc.returncode, 0, ext_proc.stderr)
            self.assertIn("entries=2", ext_proc.stdout)
            self.assertEqual((out_dir / "entry00_id090f0000_rev1.dtbo").read_bytes(), dtb_a)
            self.assertEqual((out_dir / "entry01_id090f0001_rev2.dtbo").read_bytes(), dtb_b)

            # Negative: invalid magic rejected by dtbo-extract, invalid FDT rejected by mkdtboimg
            bad_img = td_path / "bad_dtbo.img"
            bad_img.write_bytes(struct.pack(">8I", 0xDEADBEEF, 32, 32, 32, 0, 32, 2048, 0))
            self.assertNotEqual(self._run_tool("dtbo-extract.py", "--img", str(bad_img), "--info").returncode, 0)
            bad_fdt = td_path / "bad.dtbo"
            bad_fdt.write_bytes(b"NOT_FDT" * 8)
            self.assertNotEqual(
                self._run_tool("mkdtboimg.py", "--out", str(td_path / "x.img"), "--entry", str(bad_fdt)).returncode,
                0,
            )

    def test_fdtdiff_regular_overlay_dump_and_error(self) -> None:
        dtb_a = _make_minimal_dtb(b"okay\x00")
        dtb_b = _make_minimal_dtb(b"disabled\x00")
        ov_a = _make_overlay_dtbo("soc_disp", b"okay\x00")
        ov_b = _make_overlay_dtbo("soc_disp", b"disabled\x00")
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            f1 = td_path / "a.dtb"
            f2 = td_path / "b.dtb"
            f1.write_bytes(dtb_a)
            f2.write_bytes(dtb_a)

            same = self._run_tool("fdtdiff.py", str(f1), str(f2))
            self.assertEqual(same.returncode, 0, same.stderr)
            self.assertIn("属性差异: 0", same.stdout)

            f2.write_bytes(dtb_b)
            jout = td_path / "diff.json"
            diff = self._run_tool("fdtdiff.py", str(f1), str(f2), "--json", str(jout))
            self.assertEqual(diff.returncode, 0, diff.stderr)
            self.assertIn("status", diff.stdout)
            self.assertEqual(len(json.loads(jout.read_text(encoding="utf-8"))["prop_diffs"]), 1)

            dump = self._run_tool("fdtdiff.py", "--dump", str(f1))
            self.assertEqual(dump.returncode, 0, dump.stderr)
            self.assertIn("status", dump.stdout)

            # Overlay mode with /__fixups__ resolution
            fo1 = td_path / "o1.dtbo"
            fo2 = td_path / "o2.dtbo"
            fo1.write_bytes(ov_a)
            fo2.write_bytes(ov_b)
            ov_diff = self._run_tool("fdtdiff.py", str(fo1), str(fo2), "--overlay")
            self.assertEqual(ov_diff.returncode, 0, ov_diff.stderr)
            self.assertIn("fragment->&soc_disp/__overlay__", ov_diff.stdout)

            # Negative: corrupt non-FDT file exits non-zero
            bad = td_path / "corrupt.dtb"
            bad.write_bytes(b"BAD!" * 12)
            self.assertNotEqual(self._run_tool("fdtdiff.py", str(bad), str(f1)).returncode, 0)

    def test_kmi_check_strict_pass_kmi_and_failures(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            stock = td_path / "stock.symvers"
            ours = td_path / "our.symvers"
            kmi = td_path / "abi_gki_aarch64"
            out_md = td_path / "kmi_report.md"

            stock.write_text(
                "0x12345678\tprintk\tvmlinux\tEXPORT_SYMBOL\n"
                "0x87654321\tkmalloc\tvmlinux\tEXPORT_SYMBOL\n",
                encoding="utf-8",
            )
            ours.write_text(stock.read_text(encoding="utf-8"), encoding="utf-8")
            kmi.write_text("[abi_symbol_list]\n  printk\n  kmalloc\n", encoding="utf-8")

            ok = self._run_tool(
                "kmi-check.py",
                "--stock-symvers", str(stock),
                "--our-symvers", str(ours),
                "--kmi", str(kmi),
                "--expect-count", "2",
                "--require-symbol", "printk=0x12345678",
                "--strict-full-table",
                "--out", str(out_md),
            )
            self.assertEqual(ok.returncode, 0, ok.stderr)
            rep = json.loads((td_path / "kmi_report.md.json").read_text(encoding="utf-8"))
            self.assertEqual(rep["crc_diff"], 0)
            self.assertEqual(rep["kmi_missing"], [])

            # Negative 1: CRC drift
            ours.write_text(
                "0xdeadbeef\tprintk\tvmlinux\tEXPORT_SYMBOL\n"
                "0x87654321\tkmalloc\tvmlinux\tEXPORT_SYMBOL\n",
                encoding="utf-8",
            )
            fail_crc = self._run_tool(
                "kmi-check.py",
                "--stock-symvers", str(stock),
                "--our-symvers", str(ours),
                "--kmi", str(kmi),
                "--strict-full-table",
            )
            self.assertNotEqual(fail_crc.returncode, 0)
            self.assertIn("crc_diff=1", fail_crc.stderr)

            # Negative 2: missing KMI symbol & expect-count mismatch
            ours.write_text("0x12345678\tprintk\tvmlinux\tEXPORT_SYMBOL\n", encoding="utf-8")
            fail_miss = self._run_tool(
                "kmi-check.py",
                "--stock-symvers", str(stock),
                "--our-symvers", str(ours),
                "--kmi", str(kmi),
                "--expect-count", "2",
                "--strict-full-table",
            )
            self.assertNotEqual(fail_miss.returncode, 0)
            self.assertIn("kmi_missing=1", fail_miss.stderr)


if __name__ == "__main__":
    unittest.main()
