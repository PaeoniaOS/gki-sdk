[English](README.md) | **简体中文**

<p align="center">
  <img src="https://raw.githubusercontent.com/PaeoniaOS/.github/main/brand/paeonia-icon.svg" width="68" height="68" alt="PaeoniaOS 标志" />
</p>

<h1 align="center">PaeoniaOS/gki-sdk</h1>

<p align="center">
  零第三方依赖的纯 Python Linux GKI 6.x 内核 ABI、KMI、KCFI、BTF 与设备树离线校验工具集
</p>

<p align="center">
  <a href="https://github.com/PaeoniaOS/gki-sdk/actions/workflows/ci.yml"><img alt="CI 状态" src="https://github.com/PaeoniaOS/gki-sdk/actions/workflows/ci.yml/badge.svg" /></a>
  <a href="LICENSE"><img alt="许可证：MIT" src="https://img.shields.io/badge/%E8%AE%B8%E5%8F%AF%E8%AF%81-MIT-23644C" /></a>
  <a href="https://paeoniaos.com/zh/tools/gki-sdk"><img alt="文档站" src="https://img.shields.io/badge/%E6%96%87%E6%A1%A3-paeoniaos.com-D62846" /></a>
</p>

<p align="center">
  <a href="https://paeoniaos.com/zh/tools/gki-sdk">工具文档</a> |
  <a href="https://paeoniaos.com/zh/guide/byof-workflow">构建流程</a> |
  <a href="https://github.com/PaeoniaOS/PaeoniaOS">旗舰主仓</a> |
  <a href="https://github.com/PaeoniaOS/ohos-kernel-drivers">共享内核驱动</a>
</p>

> [!NOTE]
> PaeoniaOS **并非独立操作系统**或发行版，不开发新操作系统。本仓库仅提供纯 Python（`>= 3.9`，仅依赖标准库）离线校验工具，不含厂商闭源固件或编译产物，详见 [`LEGAL.zh-CN.md`](https://github.com/PaeoniaOS/.github/blob/main/LEGAL.zh-CN.md)。

在刷写内核或树外模块前，在宿主机离线拦截 `EXTENDED_MODVERSIONS` 符号 CRC 漂移、ARM64 `GOT (311/312)` 重定位、`.gnu.linkonce.this_module` 尺寸不匹配与 DTBO 回归。

## 在双轨构建流程中的位置

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/PaeoniaOS/.github/main/brand/diagrams/byof-build-flow-zh-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/PaeoniaOS/.github/main/brand/diagrams/byof-build-flow-zh-light.svg" />
    <img src="https://raw.githubusercontent.com/PaeoniaOS/.github/main/brand/diagrams/byof-build-flow-zh-light.svg" alt="PaeoniaOS 双轨构建与离线校验流程" width="100%" />
  </picture>
</p>

## 内置工具（`gki_porting_sdk/tools/`）

| CLI 命令 | 源码模块 | 检查职责 |
| :--- | :--- | :--- |
| `gki-abi-gate` | `abi-gate.py` | 校验原厂 `.ko` 模块闭包与自编 `vmlinux.symvers` 的符号 CRC 零漂移。 |
| `gki-kcfi-ko-gate` | `kcfi-ko-gate.py` | 拦截 ARM64 GOT 重定位，核对 `.this_module` 尺寸与 KCFI 元信息。 |
| `gki-kmi-check` | `kmi-check.py` | 核查 GKI KMI 符号列表在自编内核中的导出覆盖情况。 |
| `gki-btf-diff` | `btf-diff.py` | 对比原厂 `Image` 与自编 `vmlinux` 的 `.BTF` 结构体布局与函数原型差异。 |
| `gki-module-inventory` | `module-inventory.py` | 计算 `.ko` 依赖图、拓扑加载顺序与缺失符号闭包。 |
| `gki-export-mod-symvers` | `export-mod-symvers.py` | 不依赖 `modpost`，直接从 `.ko` 目录提取标准 `Module.symvers`。 |
| `gki-fdtdiff` | `fdtdiff.py` | 按节点与属性对 `.dtb` 与 `.dtbo` 执行结构化差异比对。 |
| `gki-mkdtboimg` | `mkdtboimg.py` | 按逐字节精确格式封装 Android `dtbo.img` 镜像。 |
| `gki-dtbo-extract` | `dtbo-extract.py` | 解析并提取 `dtbo.img` 中的单个 `.dtbo` 条目。 |
| `KoElf` 库 | `_elfmod.py` | 纯 Python ELF64 `.ko` 解析器，支持经典 `__versions` 与 `EXTENDED_MODVERSIONS`。 |

## 快速开始

```bash
pip install -e .

# 离线核验原厂 .ko 符号 CRC 与树外 .ko 重定位
gki-abi-gate --our-symvers out/vmlinux.symvers \
  --moddir vendor_boot=work/vendor_boot_mods
gki-kcfi-ko-gate --dir out/kmod
```

<details>
<summary>运行宿主机单测与仓库卫生门禁</summary>

```bash
python3 -m unittest discover -s tests -v
python3 scripts/check_hygiene.py
```

- 全部工具仅需 Python `>= 3.9` 标准库即可在宿主机离线运行。
- 同时服务于 **路线 A（纯开源）** 与 **路线 B（本地 BYOF）** 的内核构建校验环节。

</details>

## 相关链接与协议

- 文档与消费仓：[`paeoniaos.com/zh/tools/gki-sdk`](https://paeoniaos.com/zh/tools/gki-sdk) | [`PaeoniaOS/PaeoniaOS`](https://github.com/PaeoniaOS/PaeoniaOS) | [`xiaomi-xring-o1-kernel`](https://github.com/PaeoniaOS-Devices/xiaomi-xring-o1-kernel) | [`xiaomi-dijun-devicetree`](https://github.com/Hi-Jiajun/xiaomi-dijun-devicetree)
- 协议与贡献：[MIT](LICENSE)（`scripts/check_hygiene.py` 为 `Apache-2.0`）。提交须附带 DCO 1.1 签名（`git commit -s`），详见 [`CONTRIBUTING.zh-CN.md`](https://github.com/PaeoniaOS/.github/blob/main/CONTRIBUTING.zh-CN.md)。独立开源项目，与任何硬件厂商无隶属关系。
