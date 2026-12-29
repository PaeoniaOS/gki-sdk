**English** | [简体中文](README.zh-CN.md)

# PaeoniaOS/gki-sdk

[![CI](https://github.com/PaeoniaOS/gki-sdk/actions/workflows/ci.yml/badge.svg)](https://github.com/PaeoniaOS/gki-sdk/actions/workflows/ci.yml) [![License: MIT](https://img.shields.io/badge/License-MIT-23644C)](LICENSE) [![Docs](https://img.shields.io/badge/Docs-paeoniaos.com-D62846)](https://paeoniaos.com/tools/gki-sdk)

Pure-Python (`>= 3.9`, stdlib only) offline verifier for Linux GKI 6.x kernel ABI, KMI, KCFI, BTF, and DeviceTree overlays. Catches `EXTENDED_MODVERSIONS` CRC drift, ARM64 GOT (`311/312`) relocations, `.gnu.linkonce.this_module` size mismatches, and DTBO regressions on the host before flashing.

PaeoniaOS is not a standalone OS distribution and hosts zero vendor firmware or compiled binaries; see [`LEGAL.md`](https://github.com/PaeoniaOS/.github/blob/main/LEGAL.md).

## Tools (`gki_porting_sdk/tools/`)

| Module | CLI | Purpose |
| :--- | :--- | :--- |
| `_elfmod.py` | Library (`KoElf`) | ELF64 `.ko` parser for classic `__versions` and Linux 6.18+ `EXTENDED_MODVERSIONS` (`__version_ext_crcs`). |
| `abi-gate.py` | `gki-abi-gate` | Verifies zero symbol CRC drift between stock vendor `.ko` modules and custom `vmlinux` / `Module.symvers`. |
| `kcfi-ko-gate.py` | `gki-kcfi-ko-gate` | Rejects ARM64 GOT (`311/312`) relocations and checks `.this_module` size and KCFI metadata. |
| `kmi-check.py` | `gki-kmi-check` | Audits GKI KMI symbol lists (`abi_gki_aarch64*`) against custom kernel exports. |
| `btf-diff.py` | `gki-btf-diff` | Compares `.BTF` struct layouts and prototypes between stock `Image` and custom `vmlinux`. |
| `module-inventory.py` | `gki-module-inventory` | Computes vendor `.ko` dependency DAGs, topological load order, and missing symbol closures. |
| `export-mod-symvers.py` | `gki-export-mod-symvers` | Extracts `Module.symvers` from a `.ko` directory without `modpost`. |
| `fdtdiff.py` | `gki-fdtdiff` | Structural node and property diff for `.dtb` and `.dtbo` files. |
| `mkdtboimg.py` | `gki-mkdtboimg` | Bit-exact Android `dt_table_header` `dtbo.img` packer. |
| `dtbo-extract.py` | `gki-dtbo-extract` | Lists and extracts `.dtbo` entries (`id`, `rev`, flags) from `dtbo.img`. |

## Quickstart

```bash
pip install -e .

# Check vendor .ko CRC alignment and out-of-tree .ko relocations offline
gki-abi-gate --our-symvers out/vmlinux.symvers \
  --moddir vendor_boot=work/vendor_boot_mods
gki-kcfi-ko-gate --dir out/kmod

# Run host tests and hygiene gate
python3 -m unittest discover -s tests -v
python3 scripts/check_hygiene.py
```

## Links & License

- Docs & consumers: [`paeoniaos.com/tools/gki-sdk`](https://paeoniaos.com/tools/gki-sdk) | [`PaeoniaOS/PaeoniaOS`](https://github.com/PaeoniaOS/PaeoniaOS) | [`xiaomi-xring-o1-kernel`](https://github.com/PaeoniaOS-Devices/xiaomi-xring-o1-kernel) | [`xiaomi-dijun-devicetree`](https://github.com/Hi-Jiajun/xiaomi-dijun-devicetree)
- License & contributing: [MIT](LICENSE) (`scripts/check_hygiene.py` is `Apache-2.0`). Commits require DCO 1.1 sign-off (`git commit -s`); see [`CONTRIBUTING.md`](https://github.com/PaeoniaOS/.github/blob/main/CONTRIBUTING.md). Independent open-source project; not affiliated with any hardware vendor.
