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
> PaeoniaOS is **not a standalone operating system** or distribution. This repository ships pure-Python (`>= 3.9`, stdlib only) verification tooling with zero vendor firmware or compiled binaries. See [`LEGAL.md`](https://github.com/PaeoniaOS/.github/blob/main/LEGAL.md).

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

## Quickstart

```bash
pip install -e .

# Check vendor .ko CRC alignment and out-of-tree .ko relocations offline
gki-abi-gate --our-symvers out/vmlinux.symvers \
  --moddir vendor_boot=work/vendor_boot_mods
gki-kcfi-ko-gate --dir out/kmod
```

<details>
<summary>Host unit tests &amp; hygiene checks</summary>

```bash
python3 -m unittest discover -s tests -v
python3 scripts/check_hygiene.py
```

- All checks run purely offline on Linux with Python `>= 3.9` and zero third-party packages.
- Works across both **Route A (Pure OSS)** and **Route B (Local BYOF)** kernel workflows.

</details>

## Links & License

- Docs & consumers: [`paeoniaos.com/tools/gki-sdk`](https://paeoniaos.com/tools/gki-sdk) | [`PaeoniaOS/PaeoniaOS`](https://github.com/PaeoniaOS/PaeoniaOS) | [`xiaomi-xring-o1-kernel`](https://github.com/PaeoniaOS-Devices/xiaomi-xring-o1-kernel) | [`xiaomi-dijun-devicetree`](https://github.com/Hi-Jiajun/xiaomi-dijun-devicetree)
- License & contributing: [MIT](LICENSE) (`scripts/check_hygiene.py` is `Apache-2.0`). Commits require DCO 1.1 sign-off (`git commit -s`); see [`CONTRIBUTING.md`](https://github.com/PaeoniaOS/.github/blob/main/CONTRIBUTING.md). Independent open-source project, unaffiliated with any hardware vendor.
