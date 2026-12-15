# Winc plugin for clice

A [Winc](https://winc.si/) plugin that brings the [clice](https://github.com/clice-io/clice)
C/C++ language server to the editor, with project index, lint, format, compile-command, file
dependency and module analysis commands.

Plugin id: `deretame.clice`.

## Install

1. Update Winc to 0.2.713 or later.
2. Open **Settings → Plugins → Add plugin → Install from Git URL** and enter
   `https://github.com/deretame/winc-plugin-clice`.
3. Install the **clice** plugin, enable it and approve running `clice`.
4. Install clice itself and put it on `PATH`:

   ```shell
   clice --version
   ```

   Release archives are on the [clice releases page](https://github.com/clice-io/clice/releases).
   On Windows, extract the zip and add the folder containing `clice.exe` (the archive's
   `clice/bin`) to `PATH`. With pixi, run **clice: Install with pixi** from the command palette,
   or the same command yourself:

   ```shell
   pixi global install -c https://conda.clice.io clice
   ```

   The plugin is declarative and cannot download binaries itself; the command only runs pixi.
   Restart Winc afterwards.

5. Generate a compilation database for the project. With CMake:

   ```shell
   cmake -B build -DCMAKE_EXPORT_COMPILE_COMMANDS=ON
   ```

6. Open a C or C++ file and enable the language server for the project when Winc asks.

The plugin is also listed in Winc's community plugins after the repository is tagged with the
`winc-plugin` GitHub topic.

## What it adds

| Contribution | Detail |
| ------------ | ------ |
| Language server | `clice serve` for C, C++, Objective-C and Objective-C++. Completion, hover, definitions, references, rename, code actions, semantic tokens, inlay hints and formatting come from clice |
| Project commands | Index, index statistics, lint, format, format check, compile command, file dependencies and module analysis |
| Diagnostics | `clice lint` findings and `clice format --check` places map to file, line, column, severity and check code |
| Settings | Parallel jobs for index, lint and format |

The plugin runs only the installed `clice`; it never downloads or installs binaries. See
[`clice/OVERVIEW.md`](clice/OVERVIEW.md) for requirements, every command, setup per platform,
configuration and troubleshooting.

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
"C:\Program Files\Winc\winc.exe" plugin check clice
```

`validate.py` checks `plugin.json` against the vendored Winc plugin schema, locale parity,
command references, setting references, problem-pattern groups and the repository metadata.
`winc plugin check` is Winc's own parser and is the final word on the manifest.

## 中文说明

这是一个把 [clice](https://github.com/clice-io/clice) 的 C/C++ 语言服务器接进
[Winc](https://winc.si/) 的声明式插件，并附带项目索引、lint、格式化、编译命令、文件依赖和模块
分析命令。

安装：

1. 在 Winc 中打开「设置 → 插件 → 添加插件 → 从 Git 地址安装」，输入
   `https://github.com/deretame/winc-plugin-clice`，安装并启用 clice 插件，批准运行 `clice`。
2. 安装 clice 并加入 `PATH`（发布包见 clice 的 releases 页面，Windows 上把压缩包里的
   `clice/bin` 加入 `PATH`；装了 pixi 的话，在命令面板运行 **clice：用 pixi 安装**，或自己执行
   `pixi global install -c https://conda.clice.io clice`，完成后重启 Winc）。
3. 为项目生成 `compile_commands.json`，CMake 用
   `cmake -B build -DCMAKE_EXPORT_COMPILE_COMMANDS=ON`。
4. 打开 C/C++ 文件，按提示为项目启用语言服务器。

插件只调用本机已安装的 `clice`，不会自行下载或安装任何程序。Winc 在语言未单独配置命令时使用
插件的 `clice serve`；如果「设置 → 语言服务器」里为 C/C++ 配置了命令，则以那里的命令为准。
与 clangd 同时运行会重复补全和诊断，二选一即可。

`clice-version.json` 记录插件最近验证过的 clice 版本；GitHub Actions 每天检查新版本，下载并对
CLI 与 LSP 做同样的冒烟验证，通过后自动更新版本标记和 changelog，失败则保持原版本并让 workflow
报错。更多命令、配置和排错见 [`clice/OVERVIEW.md`](clice/OVERVIEW.md)。

## License

MIT
