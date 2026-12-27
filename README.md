**English** | [简体中文](README.zh-CN.md)

# PaeoniaOS/gki-sdk

[![CI](https://github.com/PaeoniaOS/gki-sdk/actions/workflows/ci.yml/badge.svg)](https://github.com/PaeoniaOS/gki-sdk/actions/workflows/ci.yml) [![Latest Release](https://img.shields.io/github/v/release/PaeoniaOS/gki-sdk?include_prereleases&label=Release)](https://github.com/PaeoniaOS/gki-sdk/releases) [![License: MIT](https://img.shields.io/badge/License-MIT-23644C)](LICENSE) [![Docs Portal](https://img.shields.io/badge/Docs-PaeoniaOS_Portal-D62846)](https://paeoniaos.com/tools/gki-sdk)

**Pure-Python Cross-Silicon GKI 6.x Kernel ABI, KMI, KCFI, BTF & DeviceTree Verification Toolkit**

> **Official Documentation**: [GKI SDK Reference — PaeoniaOS Docs Portal](https://paeoniaos.com/tools/gki-sdk)  
> **Project Scope & Compliance**: **Bringing HarmonyOS to more devices.** PaeoniaOS is **not a standalone operating system**; it is an open-source project porting HarmonyOS & OpenHarmony to non-native hardware (BSP, verification, recovery, and tooling). Currently under active development with zero proprietary firmware or prebuilt commercial images hosted; see [`LEGAL.md`](https://github.com/PaeoniaOS/.github/blob/main/LEGAL.md).

---

## 1. Overview

Porting OpenHarmony or custom Linux 6.6 / 6.18 kernels onto GKI devices can fail on boot when stock vendor or custom `.ko` modules hit `EXTENDED_MODVERSIONS` CRC drift, ARM64 GOT (`311/312`) relocation rejections, `.gnu.linkonce.this_module` size mismatches, or DeviceTree overlay regressions. `PaeoniaOS/gki-sdk` verifies these invariants offline on the host using only the Python standard library (`>= 3.9`, zero third-party dependencies, single-source under `gki_porting_sdk/tools/`).

---

## 2. Repository Directory Index & Included Tools

### Repository Layout (`24` Tracked Files)

| Path | Scope & Responsibility |
| :--- | :--- |
| [`gki_porting_sdk/`](gki_porting_sdk/) | Python package root (`__init__.py` package metadata and [`cli.py`](gki_porting_sdk/cli.py) console-script entry points). |
| [`gki_porting_sdk/tools/`](gki_porting_sdk/tools/) | Single-source pure-Python verification suite (`_elfmod.py` library + 9 standalone CLI scripts listed below). |
| [`tests/`](tests/) | Zero-blob offline host regression suite ([`test_gki_sdk.py`](tests/test_gki_sdk.py)) covering CLI help, DTBO round-trip, FDT diff, and `_elfmod`. |
| [`scripts/`](scripts/) | Repository hygiene, zero-blob, secret, and DCO 1.1 verification gate ([`check_hygiene.py`](scripts/check_hygiene.py)). |
| [`.github/`](.github/) | CI workflow ([`ci.yml`](.github/workflows/ci.yml)), PR assistant, stale lifecycle, `dependabot.yml`, and `CODEOWNERS`. |
| [`pyproject.toml`](pyproject.toml), [`LICENSE`](LICENSE), `.gitignore`, `README*.md` | Package metadata (`paeonia-gki-sdk`), MIT license text, ignore rules, and bilingual repository documentation. |

### Included Tools (`gki_porting_sdk/tools/`)

| Module | Installed CLI | Function |
| :--- | :--- | :--- |
| `_elfmod.py` | Library (`KoElf`) | Pure-Python ELF64 `.ko` parser supporting both classic `__versions` and Linux 6.18+ `EXTENDED_MODVERSIONS` (`__version_ext_crcs`). |
| `abi-gate.py` | `gki-abi-gate` | Verifies zero symbol CRC drift between stock vendor `.ko` modules and custom `vmlinux` / `Module.symvers`. |
| `kcfi-ko-gate.py` | `gki-kcfi-ko-gate` | Enforces ARM64 `.ko` structural invariants: zero GOT relocations (`311/312`), `.this_module` size, and KCFI sanity. |
| `kmi-check.py` | `gki-kmi-check` | Audits GKI KMI symbol list coverage (`abi_gki_aarch64*`) against custom kernel exports. |
| `btf-diff.py` | `gki-btf-diff` | Compares `.BTF` struct layouts and function prototypes between stock `Image` and custom `vmlinux`. |
| `module-inventory.py` | `gki-module-inventory` | Computes vendor `.ko` dependency DAGs, topological load groups, and missing symbol closures. |
| `export-mod-symvers.py` | `gki-export-mod-symvers` | Extracts standard `Module.symvers` tables from a directory of `.ko` modules without `modpost`. |
| `fdtdiff.py` | `gki-fdtdiff` | Structural node & property diff engine for `.dtb` and `.dtbo` overlays. |
| `mkdtboimg.py` | `gki-mkdtboimg` | Bit-exact Android `dt_table_header` `dtbo.img` packer. |
| `dtbo-extract.py` | `gki-dtbo-extract` | Inspects and extracts individual `.dtbo` entries (`id`, `rev`, flags) from `dtbo.img`. |

---

## 3. Quick Start (Installation & Offline Verification)

```bash
pip install -e .

# Verify zero vendor .ko CRC drift & zero ARM64 GOT relocations offline
# (prepare local out/vmlinux.symvers and extracted .ko directories first)
gki-abi-gate --our-symvers out/vmlinux.symvers \
  --moddir vendor_boot=work/vendor_boot_mods
gki-kcfi-ko-gate --dir out/kmod

# Run unit tests
python3 -m unittest discover -s tests -v
```

---

## 4. Related Repositories

- **Official Documentation Portal**: [GKI SDK Reference](https://paeoniaos.com/tools/gki-sdk) and [Device Porting Guide](https://paeoniaos.com/guide/porting-guide)
- **Silicon Kernel & DeviceTree Consumers**: [`PaeoniaOS-Devices/xiaomi-xring-o1-kernel`](https://github.com/PaeoniaOS-Devices/xiaomi-xring-o1-kernel), [`Hi-Jiajun/xiaomi-dijun-devicetree`](https://github.com/Hi-Jiajun/xiaomi-dijun-devicetree), and [`Hi-Jiajun/xiaomi-xring-o1-kernel-modules`](https://github.com/Hi-Jiajun/xiaomi-xring-o1-kernel-modules)

---

## 5. License & Compliance

- Released under the [MIT License](LICENSE) (`scripts/check_hygiene.py` is licensed under `Apache-2.0`).
- **Compliance & Contributing**: Source and configuration only (zero proprietary binaries); commits require DCO 1.1 sign-off (`git commit -s`); run `python3 scripts/check_hygiene.py` before opening a PR. See [`LEGAL.md`](https://github.com/PaeoniaOS/.github/blob/main/LEGAL.md) and [`CONTRIBUTING.md`](https://github.com/PaeoniaOS/.github/blob/main/CONTRIBUTING.md).
- **Non-Affiliation**: PaeoniaOS is not a standalone operating system; it is an independent open-source project porting HarmonyOS & OpenHarmony to non-native hardware, not affiliated with any silicon or device vendor; brand names are used solely for hardware compatibility identification.
