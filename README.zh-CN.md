[English](README.md) | **简体中文**

# PaeoniaOS/gki-sdk

[![CI 状态](https://github.com/PaeoniaOS/gki-sdk/actions/workflows/ci.yml/badge.svg)](https://github.com/PaeoniaOS/gki-sdk/actions/workflows/ci.yml) [![许可证：MIT](https://img.shields.io/badge/%E8%AE%B8%E5%8F%AF%E8%AF%81-MIT-23644C)](LICENSE) [![文档站](https://img.shields.io/badge/%E6%96%87%E6%A1%A3-paeoniaos.com-D62846)](https://paeoniaos.com/zh/tools/gki-sdk)

纯 Python（`>= 3.9`，仅用标准库）Linux GKI 6.x 内核 ABI、KMI、KCFI、BTF 与设备树离线校验工具。刷机前在宿主机拦截 `EXTENDED_MODVERSIONS` 符号 CRC 漂移、ARM64 `GOT (311/312)` 重定位、`.gnu.linkonce.this_module` 尺寸不对齐与 DTBO 回归。

PaeoniaOS 不是独立操作系统或发行版，不托管厂商闭源固件或编译产物，详见 [`LEGAL.zh-CN.md`](https://github.com/PaeoniaOS/.github/blob/main/LEGAL.zh-CN.md)。

## 内置工具（`gki_porting_sdk/tools/`）

| 文件 | CLI 命令 | 功能 |
| :--- | :--- | :--- |
| `_elfmod.py` | 库（`KoElf`） | 纯 Python ELF64 `.ko` 解析器，支持经典 `__versions` 与 Linux 6.18+ `EXTENDED_MODVERSIONS`。 |
| `abi-gate.py` | `gki-abi-gate` | 核验原厂 `.ko` 闭包与自编 `vmlinux` / `Module.symvers` 符号 CRC 零漂移。 |
| `kcfi-ko-gate.py` | `gki-kcfi-ko-gate` | 拦截 ARM64 `GOT (311/312)` 重定位，核对 `.this_module` 尺寸与 KCFI 元信息。 |
| `kmi-check.py` | `gki-kmi-check` | 检查 GKI KMI 白名单（`abi_gki_aarch64*`）在自编内核中的导出覆盖情况。 |
| `btf-diff.py` | `gki-btf-diff` | 对比原厂 `Image` 与自编 `vmlinux` 的 `.BTF` 结构体布局与函数原型差异。 |
| `module-inventory.py` | `gki-module-inventory` | 计算 `.ko` 依赖图、拓扑加载顺序与缺失符号闭包。 |
| `export-mod-symvers.py` | `gki-export-mod-symvers` | 不依赖 `modpost` 从 `.ko` 目录提取标准 `Module.symvers`。 |
| `fdtdiff.py` | `gki-fdtdiff` | `.dtb` 与 `.dtbo` 节点及属性级结构对比。 |
| `mkdtboimg.py` | `gki-mkdtboimg` | 字节级对齐 Android `dt_table_header` 的 `dtbo.img` 打包工具。 |
| `dtbo-extract.py` | `gki-dtbo-extract` | 解析并解包 `dtbo.img` 中的单个 `.dtbo` 条目（`id`、`rev`、flags）。 |

## 快速开始

```bash
pip install -e .

# 离线检查原厂 .ko 符号 CRC 与树外 .ko 重定位
gki-abi-gate --our-symvers out/vmlinux.symvers \
  --moddir vendor_boot=work/vendor_boot_mods
gki-kcfi-ko-gate --dir out/kmod

# 运行单测与仓库门禁
python3 -m unittest discover -s tests -v
python3 scripts/check_hygiene.py
```

## 相关链接与协议

- 文档与下游仓：[`paeoniaos.com/zh/tools/gki-sdk`](https://paeoniaos.com/zh/tools/gki-sdk) | [`PaeoniaOS/PaeoniaOS`](https://github.com/PaeoniaOS/PaeoniaOS) | [`xiaomi-xring-o1-kernel`](https://github.com/PaeoniaOS-Devices/xiaomi-xring-o1-kernel) | [`xiaomi-dijun-devicetree`](https://github.com/Hi-Jiajun/xiaomi-dijun-devicetree)
- 协议与贡献：[MIT](LICENSE)（`scripts/check_hygiene.py` 为 `Apache-2.0`）。提交须带 DCO 1.1 签名（`git commit -s`），详见 [`CONTRIBUTING.zh-CN.md`](https://github.com/PaeoniaOS/.github/blob/main/CONTRIBUTING.zh-CN.md)。独立开源项目，与任何硬件厂商无隶属关系。
