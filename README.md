# Winc plugin for clice

A [Winc](https://winc.si/) plugin that brings the [clice](https://github.com/clice-io/clice)
C/C++ language server to the editor, with project index, lint, format, compile-command, file
dependency and module analysis commands.

Plugin id: `deretame.clice`.

## Install

1. Update Winc to 0.3.798 or later.
2. Open **Settings → Plugins → Add plugin → Install from Git URL** and enter
   `https://github.com/deretame/winc-plugin-clice`.
3. Install the **clice** plugin, enable it and approve running `clice`.
4. Install clice itself. When it is missing, Winc's notice offers **Install** (the pixi
   command) and **How to Install** (the per-platform `PATH` steps). Without pixi, download a
   release archive from the [clice releases page](https://github.com/clice-io/clice/releases),
   extract it and put the folder containing the executable on `PATH`; on Windows that is the
   archive's `clice/bin` with `clice.exe`, and the archive layout must stay intact.

   Or install it with pixi, from the notice or **clice: Install with pixi** in the command
   palette:

   ```shell
   pixi global install -c https://conda.clice.io clice
   ```

   The plugin is declarative: the command only runs pixi after you approve it. Winc re-checks
   clice when the install finishes; a `PATH` you edit yourself is picked up after a restart.
   Verify with `clice --version`.

5. Generate a compilation database for the project. With CMake:

   ```shell
   cmake -B build -DCMAKE_EXPORT_COMPILE_COMMANDS=ON
   ```

6. Open a C or C++ file and enable the language server for the project when Winc asks.

The plugin is published through the [Winc Registry](https://github.com/DEEIX-AI/winc-registry) as
`deretame.clice`, pinned to a commit in this repository. After the registration is merged it
appears in **Settings → Plugins → Browse** and updates against the catalog version.

## What it adds

| Contribution | Detail |
| ------------ | ------ |
| Language server | `clice serve` for C, C++, Objective-C and Objective-C++. Completion, hover, definitions, references, rename, code actions, semantic tokens, inlay hints and formatting come from clice |
| Project commands | Index, index statistics, lint, format, format check, compile command, file dependencies and module analysis |
| Diagnostics | `clice lint` findings and `clice format --check` places map to file, line, column, severity and check code |
| Settings | Parallel jobs for index, lint and format |

The plugin runs only the installed `clice`; it never downloads or installs binaries. See
[`plugins/clice/README.md`](plugins/clice/README.md) for the plugin overview and
[`plugins/clice/OVERVIEW.md`](plugins/clice/OVERVIEW.md) for requirements, every command, setup
per platform, configuration and troubleshooting.

## How the server is selected

Winc uses `clice serve` when the plugin is enabled and no command is configured for the
language in **Settings → Language Servers**. A command configured there takes precedence; set
`lsp.commands` to `clangd` if you want to keep clangd, or disable the plugin. Both servers
running at once duplicate completion and diagnostics.

Enable **Settings → Modules → Language Servers** first. clice reads the project's
`compile_commands.json`, `clice.toml` or `.clice/clice.toml`.

## Updates

`clice-version.json` records the release the plugin was last verified against. The
[`Verify latest clice`](.github/workflows/update-clice.yml) workflow runs every day:

1. Ask GitHub for the newest stable clice release.
2. Download the release for the CI system.
3. Run the same `clice index`, `lint`, `format --check`, `command`, `query` and `analyze`
   commands the plugin runs, and parse the output with the plugin's own problem pattern.
4. Start `clice serve`, perform the LSP `initialize`/`shutdown` handshake and check the
   capabilities the editor relies on.
5. If everything passes, record the release, bump the plugin patch version and add a changelog
   entry. If a release breaks the CLI, the workflow fails and the plugin stays on the verified
   version.

Run it by hand from **Actions → Verify latest clice → Run workflow**. Choose `nightly` to track
pre-releases instead of stable, or `force` to re-verify the recorded version. Locally:

```shell
python3 scripts/update_clice.py --dry-run --force --binary /path/to/clice --tag v1.2.0
```

`--compiler` selects the compiler for the temporary smoke project (`c++` by default; use
`zig c++` where needed).

## Development

```shell
python3 -m pip install jsonschema
python3 scripts/validate.py
"C:\Program Files\Winc\winc.exe" plugin check plugins/clice
```

The plugin lives in `plugins/clice/`, the layout the Winc Registry requires: one directory per
plugin under `plugins/`, with `plugin.json`, `README.md`, `LICENSE` and every referenced file
inside it. `clice-version.json`, the scripts and the workflows stay at the repository root.

`validate.py` checks `plugins/clice/plugin.json` against the vendored Winc plugin schema, locale
parity, command references, setting references, problem-pattern groups and the repository
metadata. `winc plugin check` is Winc's own parser and is the final word on the manifest.

## 中文说明

这是一个把 [clice](https://github.com/clice-io/clice) 的 C/C++ 语言服务器接进
[Winc](https://winc.si/) 的声明式插件，并附带项目索引、lint、格式化、编译命令、文件依赖和模块
分析命令。

安装：

1. 在 Winc 中打开「设置 → 插件 → 添加插件 → 从 Git 地址安装」，输入
   `https://github.com/deretame/winc-plugin-clice`，安装并启用 clice 插件，批准运行 `clice`。
2. 安装 clice：缺失时 Winc 的提示会给出「安装」（pixi 命令）和「安装方法」（按系统的 `PATH`
   步骤）。没有 pixi 就下载 clice 的 releases 页面上的压缩包，解压后把可执行文件所在目录加入
   `PATH`（Windows 上是压缩包里的 `clice/bin`，需保留压缩包结构）。也可以用提示里的「安装」或
   命令面板的 **clice：用 pixi 安装** 执行
   `pixi global install -c https://conda.clice.io clice`；安装结束后 Winc 会自动重新检测，手动
   改 `PATH` 则需重启 Winc。
3. 为项目生成 `compile_commands.json`，CMake 用
   `cmake -B build -DCMAKE_EXPORT_COMPILE_COMMANDS=ON`。
4. 打开 C/C++ 文件，按提示为项目启用语言服务器。

插件通过 [Winc Registry](https://github.com/DEEIX-AI/winc-registry) 以 `deretame.clice` 发布，
注册文件固定到本仓库的某个提交；收录合并后可在「设置 → 插件 → 浏览」看到，并按目录版本更新。

插件只调用本机已安装的 `clice`，不会自行下载或安装任何程序。Winc 在语言未单独配置命令时使用
插件的 `clice serve`；如果「设置 → 语言服务器」里为 C/C++ 配置了命令，则以那里的命令为准。
与 clangd 同时运行会重复补全和诊断，二选一即可。

`clice-version.json` 记录插件最近验证过的 clice 版本；GitHub Actions 每天检查新版本，下载并对
CLI 与 LSP 做同样的冒烟验证，通过后自动更新版本标记和 changelog，失败则保持原版本并让 workflow
报错。插件位于 `plugins/clice/`（Winc Registry 要求每个插件一个 `plugins/<目录>`，清单、README、
LICENSE 和所有引用文件都在其中）。更多命令、配置和排错见
[`plugins/clice/OVERVIEW.md`](plugins/clice/OVERVIEW.md)。

## License

MIT
