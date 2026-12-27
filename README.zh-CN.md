[English](README.md) | **简体中文**

# PaeoniaOS/gki-sdk

[![CI 状态](https://github.com/PaeoniaOS/gki-sdk/actions/workflows/ci.yml/badge.svg)](https://github.com/PaeoniaOS/gki-sdk/actions/workflows/ci.yml) [![最新版本](https://img.shields.io/github/v/release/PaeoniaOS/gki-sdk?include_prereleases&label=%E7%89%88%E6%9C%AC)](https://github.com/PaeoniaOS/gki-sdk/releases) [![开源许可证：MIT](https://img.shields.io/badge/%E8%AE%B8%E5%8F%AF%E8%AF%81-MIT-23644C)](LICENSE) [![官方文档站](https://img.shields.io/badge/%E6%96%87%E6%A1%A3-PaeoniaOS_%E4%B8%AD%E6%96%87%E9%97%A8%E6%88%B7-D62846)](https://paeoniaos.com/zh/tools/gki-sdk)

**纯 Python 零外部依赖跨芯片 GKI 6.x 内核 ABI、KMI、KCFI、BTF 与设备树离线校验工具箱**

> **官方文档专题**：[GKI SDK 工具链文档：PaeoniaOS 文档站](https://paeoniaos.com/zh/tools/gki-sdk)  
> **项目定位与合规说明**：**把鸿蒙带到更多设备。** PaeoniaOS **并非独立操作系统**，而是将 HarmonyOS 与 OpenHarmony 移植到非原生硬件的开源项目（提供硬件适配层、内核校验、图形恢复与测试工具）。当前处于早期迭代阶段，公开仓库不托管闭源固件或商业预编译镜像；完整合规与非官方关联说明见 [`LEGAL.zh-CN.md`](https://github.com/PaeoniaOS/.github/blob/main/LEGAL.zh-CN.md)。

---

## 1. 简介

在现代 Android GKI 6.6 / 6.18 平台上编译自定义 Linux 内核或树外 `.ko` 扩展模块时，符号 CRC 漂移（`EXTENDED_MODVERSIONS`）、ARM64 `GOT (311/312)` 重定位、`.this_module` 尺寸不对齐或设备树叠加层异常，都会导致真机拒绝加载模块或启动失败。`PaeoniaOS/gki-sdk` 仅依赖 Python 标准库（`>= 3.9`，零第三方依赖，源码单一归口于 `gki_porting_sdk/tools/`），可在刷机前于宿主机本地离线完成内核二进制兼容性与设备树校验。

---

## 2. 仓库目录索引与内置工具列表

### 仓库目录结构（共 `24` 个受管文件）

| 目录 / 文件路径 | 职责与包含内容 |
| :--- | :--- |
| [`gki_porting_sdk/`](gki_porting_sdk/) | Python 包根目录（`__init__.py` 包元信息与 [`cli.py`](gki_porting_sdk/cli.py) 命令行入口包装层）。 |
| [`gki_porting_sdk/tools/`](gki_porting_sdk/tools/) | 单源纯 Python 校验工具集（`_elfmod.py` 核心解析库 + 下方 9 个独立 CLI 脚本）。 |
| [`tests/`](tests/) | 零二进制离线主机回归单测套件（[`test_gki_sdk.py`](tests/test_gki_sdk.py)），覆盖 CLI 自检、DTBO 打包拆包、FDT 对比与 `_elfmod`。 |
| [`scripts/`](scripts/) | 仓库卫生、零二进制、防凭据泄露与 DCO 1.1 校验门禁（[`check_hygiene.py`](scripts/check_hygiene.py)）。 |
| [`.github/`](.github/) | CI 校验工作流（[`ci.yml`](.github/workflows/ci.yml)）、PR 助手、Stale 生命周期、`dependabot.yml` 与 `CODEOWNERS`。 |
| [`pyproject.toml`](pyproject.toml)、[`LICENSE`](LICENSE)、`.gitignore`、`README*.md` | 包配置（`paeonia-gki-sdk`）、MIT 许可证全文、忽略规则与中英双语根文档。 |

### 内置工具列表（`gki_porting_sdk/tools/`）

| 源码文件 | 安装后 CLI 命令 | 功能说明 |
| :--- | :--- | :--- |
| `_elfmod.py` | Python 库（`KoElf`） | 纯 Python ELF64 `.ko` 解析库，原生支持经典 `__versions` 与 Linux 6.18+ `EXTENDED_MODVERSIONS`。 |
| `abi-gate.py` | `gki-abi-gate` | 核验原厂 `.ko` 模块闭包与自编 `vmlinux` / `Module.symvers` 符号 CRC 零漂移。 |
| `kcfi-ko-gate.py` | `gki-kcfi-ko-gate` | 拦截导致 `-ENOEXEC` 的 ARM64 `GOT (311/312)` 重定位，并核验 `.this_module` 尺寸与 KCFI 契约。 |
| `kmi-check.py` | `gki-kmi-check` | 核对 GKI KMI 符号白名单（`abi_gki_aarch64*`）导出覆盖率。 |
| `btf-diff.py` | `gki-btf-diff` | 直接扫描对比原厂 `Image` 与自编 `vmlinux` 的 `.BTF` 结构体与原型差异。 |
| `module-inventory.py` | `gki-module-inventory` | 纯 Python 计算全量 `.ko` 拓扑加载顺序与缺失符号依赖闭包。 |
| `export-mod-symvers.py` | `gki-export-mod-symvers` | 无需 `modpost` 从 `.ko` 目录离线生成标准 `Module.symvers` 文本表。 |
| `fdtdiff.py` | `gki-fdtdiff` | FDT / DTBO 设备树节点与属性级精确结构对比器。 |
| `mkdtboimg.py` | `gki-mkdtboimg` | 字节级对齐 Android `dt_table_header` 布局的 `dtbo.img` 打包工具。 |
| `dtbo-extract.py` | `gki-dtbo-extract` | `dtbo.img` 条目头解析与无损拆包工具。 |

---

## 3. 快速上手（安装与离线校验）

```bash
pip install -e .

# 离线核验原厂 .ko 零 CRC 漂移与自定义模块零 GOT 重定位
# （请先在本地准备好自编 out/vmlinux.symvers 与解包后的 .ko 目录）
gki-abi-gate --our-symvers out/vmlinux.symvers \
  --moddir vendor_boot=work/vendor_boot_mods
gki-kcfi-ko-gate --dir out/kmod

# 运行单测
python3 -m unittest discover -s tests -v
```

---

## 4. 相关仓库

- **官方文档站点**：[GKI SDK 工具参考](https://paeoniaos.com/zh/tools/gki-sdk) 与 [设备移植指南](https://paeoniaos.com/zh/guide/porting-guide)
- **下游内核与设备树仓**：[`PaeoniaOS-Devices/xiaomi-xring-o1-kernel`](https://github.com/PaeoniaOS-Devices/xiaomi-xring-o1-kernel)、[`Hi-Jiajun/xiaomi-dijun-devicetree`](https://github.com/Hi-Jiajun/xiaomi-dijun-devicetree) 与 [`Hi-Jiajun/xiaomi-xring-o1-kernel-modules`](https://github.com/Hi-Jiajun/xiaomi-xring-o1-kernel-modules)

---

## 5. 开源许可证与合规

- 采用 [MIT License](LICENSE) 开源发布（`scripts/check_hygiene.py` 采用 `Apache-2.0`）。
- **开源合规与贡献**：仅接收纯文本源码与配置（不含任何闭源固件或编译二进制），提交须附带 DCO 1.1 签名（`git commit -s`），提交 PR 前可运行 `python3 scripts/check_hygiene.py` 自检，详见 [`LEGAL.zh-CN.md`](https://github.com/PaeoniaOS/.github/blob/main/LEGAL.zh-CN.md) 与 [`CONTRIBUTING.zh-CN.md`](https://github.com/PaeoniaOS/.github/blob/main/CONTRIBUTING.zh-CN.md)。
- **项目定位与非官方声明**：PaeoniaOS 并非独立操作系统，而是将 HarmonyOS 与 OpenHarmony 移植到非原生硬件的独立开源项目，与各芯片及终端厂商无隶属或背书关系，文中品牌名称仅用于硬件兼容说明。
