# AGENTS.md - PaeoniaOS/gki-sdk

## 1. Identity & Real Status
- **Repository**: `PaeoniaOS/gki-sdk` (pure-Python `>= 3.9` zero-dependency offline verifier for Linux GKI 6.x ABI, KMI, KCFI/GOT, BTF, module closures, and DTBO overlays).
- **Project scope**: PaeoniaOS is **not a standalone OS**; this toolkit gates kernel and module builds offline on the host with zero vendor binaries.
- **Status**: Active production CLI package (`paeonia-gki-sdk`, `MIT` license; `scripts/check_hygiene.py` is `Apache-2.0`).

## 2. Directory Ownership & Key Symbols
- `gki_porting_sdk/cli.py` & `pyproject.toml`: Console entry points (`gki-abi-gate`, `gki-kcfi-ko-gate`, `gki-kmi-check`, `gki-btf-diff`, `gki-module-inventory`, `gki-export-mod-symvers`, `gki-fdtdiff`, `gki-mkdtboimg`, `gki-dtbo-extract`).
- `gki_porting_sdk/tools/_elfmod.py`: Shared pure-Python ELF64 `.ko` parser (`KoElf`), supporting 6.18 `__version_ext_*` and 6.6 `__versions`.
- `gki_porting_sdk/tools/`: Single-source implementation of all 9 CLI scripts (never recreate a duplicate top-level `tools/` directory).
- `tests/test_gki_sdk.py`: Self-contained synthetic-fixture unit test suite covering all 9 tools (positive and negative paths) plus `KoElf`.
- `scripts/check_hygiene.py`: Local zero-blob, secret, path-sanitization, and DCO 1.1 gate.

## 3. Clean-Container Verified Commands & CI Boundary
- `python3 -m py_compile gki_porting_sdk/*.py gki_porting_sdk/tools/*.py tests/*.py`: Syntax check across all Python modules.
- `python3 -m unittest discover -s tests -v`: Runs all 9 tools end-to-end against in-memory synthetic ELF64, BTF, KMI, and DTBO fixtures.
- `pip install --no-deps -e .` followed by `gki-* --help`: Verifies all 9 installed CLI entry points.
- `python3 scripts/check_hygiene.py`: Runs local hygiene and DCO 1.1 checks.
- **CI verifies**: Hygiene, DCO 1.1, Python compilation, editable packaging, and synthetic offline positive/negative tests for all 9 CLI tools.
- **CI does NOT verify**: Real OEM `.ko` modules, vendor `vmlinux` / `Image` binaries, device flashing, or on-device kernel module loading.

## 4. Hard Invariants
- **DCO 1.1**: Every non-merge commit requires `Signed-off-by:` (`git commit -s`).
- **SPDX firewall**: SDK modules and tests use `SPDX-License-Identifier: MIT` (`scripts/check_hygiene.py` uses `Apache-2.0`); zero third-party Python dependencies.
- **Cross-repo sync**: Update `README.md`, `README.zh-CN.md`, and `PaeoniaOS/docs/docs/{,zh/}tools/gki-sdk.md` whenever CLI flags or tools change.
- **Zero-blob & hygiene**: Synthesize all test fixtures in temporary directories at runtime; never commit `.ko`, `.dtb`, `.dtbo`, `.img`, or `.bin` files. Zero middle dots (`U+00B7`/`U+30FB`).

## 5. Anti-Hallucination & Known Limits
- `btf-diff.py` parses both raw embedded BTF and ELF64 `.BTF` sections in pure Python; `kcfi-ko-gate.py --vmlinux` and `kmi-check.py --vmlinux` invoke `nm`.
- Default `.gnu.linkonce.this_module` size expectation in `kcfi-ko-gate.py` is `0x680` (Linux 6.18 GKI); pass `--expect-this-module-size` for other kernels.
- `fdtdiff.py` is a structural diff tool, not a full `libfdt` replacement; it does not validate `rsvmap`.

## 6. PR Discipline
- Keep PRs in `Draft` until `unittest`, `py_compile`, `check_hygiene.py`, and bilingual README sync pass.
- Never write bare GitHub user handles or org-team mentions in commits, PR bodies, or docs.
- Preserve Scheme 1 single-maintainer `.github/CODEOWNERS`; never switch it to an org-team entry.
