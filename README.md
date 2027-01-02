**English** | [简体中文](README.zh-CN.md)

<p align="center">
  <img src="https://raw.githubusercontent.com/PaeoniaOS/.github/main/brand/paeonia-icon.svg" width="68" height="68" alt="PaeoniaOS Emblem" />
</p>

<h1 align="center">PaeoniaOS/gki-sdk</h1>

<p align="center">
  Zero-dependency pure-Python offline verifier for Linux GKI 6.x ABI, KMI, KCFI, BTF, and DeviceTree overlays
</p>

<p align="center">
  <a href="https://github.com/PaeoniaOS/gki-sdk/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/PaeoniaOS/gki-sdk/actions/workflows/ci.yml/badge.svg" /></a>
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/License-MIT-23644C" /></a>
  <a href="https://paeoniaos.com/tools/gki-sdk"><img alt="Docs" src="https://img.shields.io/badge/Docs-paeoniaos.com-D62846" /></a>
</p>

<p align="center">
  <a href="https://paeoniaos.com/tools/gki-sdk">SDK Reference</a> |
  <a href="https://paeoniaos.com/guide/byof-workflow">Build Pipeline</a> |
  <a href="https://github.com/PaeoniaOS/PaeoniaOS">Hub Repo</a> |
  <a href="https://github.com/PaeoniaOS/ohos-kernel-drivers">Kernel Drivers</a>
</p>

> [!NOTE]
> PaeoniaOS is **not a standalone operating system** or distribution. This repository ships pure-Python (`>= 3.9`, stdlib only) verification tooling with zero vendor firmware or compiled binaries. See [`PaeoniaOS/.github/LEGAL.md`](https://github.com/PaeoniaOS/.github/blob/main/LEGAL.md).

Catch `EXTENDED_MODVERSIONS` symbol CRC drift, ARM64 GOT (`311/312`) relocations, `.gnu.linkonce.this_module` size mismatches, and DTBO regressions on your host machine before flashing a single image.

## Verification Pipeline Context

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/PaeoniaOS/.github/main/brand/diagrams/byof-build-flow-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/PaeoniaOS/.github/main/brand/diagrams/byof-build-flow-light.svg" />
    <img src="https://raw.githubusercontent.com/PaeoniaOS/.github/main/brand/diagrams/byof-build-flow-light.svg" alt="PaeoniaOS Dual-Route Build and Offline Verification Flow" width="100%" />
  </picture>
</p>

## Included Tools (`gki_porting_sdk/tools/`)

| CLI Command | Source Module | What It Checks |
| :--- | :--- | :--- |
| `gki-abi-gate` | `abi-gate.py` | Verifies zero symbol CRC drift between stock vendor `.ko` modules and custom `vmlinux.symvers`. |
| `gki-kcfi-ko-gate` | `kcfi-ko-gate.py` | Rejects ARM64 GOT relocations and checks `.this_module` size and KCFI metadata. |
| `gki-kmi-check` | `kmi-check.py` | Checks GKI KMI symbol lists against custom kernel exports. |
| `gki-btf-diff` | `btf-diff.py` | Compares `.BTF` struct layouts and prototypes between stock `Image` and custom `vmlinux`. |
| `gki-module-inventory` | `module-inventory.py` | Computes `.ko` dependency graphs, load order, and missing symbol closures. |
| `gki-export-mod-symvers` | `export-mod-symvers.py` | Extracts `Module.symvers` directly from a `.ko` directory without `modpost`. |
| `gki-fdtdiff` | `fdtdiff.py` | Diffs `.dtb` and `.dtbo` nodes, properties, and overlay fixups structurally. |
| `gki-mkdtboimg` | `mkdtboimg.py` | Packs bit-exact Android `dtbo.img` tables from compiled `.dtbo` files. |
| `gki-dtbo-extract` | `dtbo-extract.py` | Lists and extracts individual `.dtbo` entries from `dtbo.img`. |
| `KoElf` library | `_elfmod.py` | Pure-Python ELF64 `.ko` parser supporting classic `__versions` and `EXTENDED_MODVERSIONS`. |

## Quickstart (Verified Offline)

All commands below run out of the box on a fresh clone with Python `>= 3.9` (zero third-party packages and zero external kernel files required):

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e .

# 1. Run built-in unit tests and unified organization hygiene gate
python3 -m unittest discover -s tests -v
PYTHONDONTWRITEBYTECODE=1 python3 -O -B ../.github/scripts/hygiene_gate.py --root . --profile default

# 2. Try gki-mkdtboimg, gki-dtbo-extract, and gki-kmi-check on synthetic minimal inputs
DEMO="$(mktemp -d)"
python3 -c "import pathlib, tests.test_gki_sdk as t; pathlib.Path('$DEMO/e0.dtbo').write_bytes(t._make_minimal_dtb())"
gki-mkdtboimg --out "$DEMO/dtbo.img" --entry "$DEMO/e0.dtbo"
gki-dtbo-extract --img "$DEMO/dtbo.img" --info

printf '0x12345678\tprintk\tvmlinux\tEXPORT_SYMBOL\n' > "$DEMO/stock.symvers"
cp "$DEMO/stock.symvers" "$DEMO/our.symvers"
gki-kmi-check --stock-symvers "$DEMO/stock.symvers" --our-symvers "$DEMO/our.symvers" --strict-full-table
```

<details>
<summary>Checking real kernel builds &amp; current CI test scope</summary>

When checking your own kernel build artifacts, point the environment variables below at your local `vmlinux.symvers` and `.ko` directories:

```bash
gki-abi-gate --our-symvers "$OUR_VMLINUX_SYMVERS" \
  --moddir "vendor_boot=$VENDOR_BOOT_MODS_DIR"
gki-kcfi-ko-gate --dir "$OUT_KMOD_DIR"
```

- **Current unit-test & CI scope**: `tests/test_gki_sdk.py` exercises **all 9 CLI tools** (`gki-abi-gate`, `gki-kcfi-ko-gate`, `gki-kmi-check`, `gki-btf-diff`, `gki-module-inventory`, `gki-export-mod-symvers`, `gki-fdtdiff`, `gki-mkdtboimg`, `gki-dtbo-extract`) plus `KoElf` end-to-end across positive and negative paths using pure-Python in-memory synthetic ELF64, BTF, KMI, and DTBO fixtures.
- **Not verified in public CI**: Real OEM `.ko` / `vmlinux` / `Image` binaries, kernel compilation, or on-device module loading (run those locally on your host against your own build outputs).
- Works across both **Route A (Pure OSS)** and **Route B (Local BYOF)** kernel workflows.

</details>

## References & Credits

- [Android GKI Architecture](https://source.android.com/docs/core/architecture/kernel/generic-kernel-image) & [Android GKI Release Builds](https://source.android.com/docs/core/architecture/kernel/gki-release-builds) (`Apache-2.0` / `CC-BY-4.0`)
- [AOSP `kernel/common`](https://android.googlesource.com/kernel/common/) (`GPL-2.0-only`)
- [Device Tree Specification](https://www.devicetree.org/) (`Apache-2.0`)
- [Linux Kernel Archives](https://www.kernel.org/) & [Linux Kernel Documentation](https://docs.kernel.org/) (`GPL-2.0-only`)
- Full upstream reference catalog: [paeoniaos.com/community/references](https://paeoniaos.com/community/references)

## Links & License

- Docs & consumers: [`paeoniaos.com/tools/gki-sdk`](https://paeoniaos.com/tools/gki-sdk) | [`PaeoniaOS/PaeoniaOS`](https://github.com/PaeoniaOS/PaeoniaOS) | [`xiaomi-xring-o1-kernel`](https://github.com/PaeoniaOS-Devices/xiaomi-xring-o1-kernel) | [`xiaomi-dijun-devicetree`](https://github.com/Hi-Jiajun/xiaomi-dijun-devicetree)
- License & contributing: [MIT](LICENSE). Commits require DCO 1.1 sign-off (`git commit -s`); see [`CONTRIBUTING.md`](https://github.com/PaeoniaOS/.github/blob/main/CONTRIBUTING.md). Independent open-source project, unaffiliated with any hardware vendor.
