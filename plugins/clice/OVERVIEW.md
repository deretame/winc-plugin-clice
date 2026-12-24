# clice

Use the [clice](https://github.com/clice-io/clice) C/C++ language server in Winc, and drive the
same engine from the project commands: build an index ahead of time, lint the project,
format it, show a file's compile command, list its dependencies and analyze its modules.

clice is built on LLVM/Clang but redesigned around crash-isolated worker processes, C++20
modules, compilation contexts for headers and non-self-contained files, and a persisted
project index. The plugin itself is declarative: it runs the `clice` you installed and never
downloads or installs anything. Winc's plugin model has no runtime and no download API, so
installing clice stays an explicit step.

## Requirements

The plugin starts `clice` by name, so `clice` must be on the `PATH` that Winc sees. When it
is missing, Winc's notice offers **Install** (pixi) and **How to Install** (the per-platform
steps below). A compilation database (`compile_commands.json`) is what clice reads to know
how each file compiles; for CMake projects, configure with
`-DCMAKE_EXPORT_COMPILE_COMMANDS=ON`.

| Platform | Install clice |
| -------- | ------------- |
| macOS    | Download `clice-<version>.aarch64-apple-darwin.tar.gz` or `x86_64-apple-darwin.tar.gz` from the [releases page](https://github.com/clice-io/clice/releases), extract it, and add the extracted `clice/bin` to `PATH`. With pixi: `pixi global install -c https://conda.clice.io clice` |
| Linux    | Download `clice-<version>.x86_64-unknown-linux-gnu.tar.gz` or the musl build from the [releases page](https://github.com/clice-io/clice/releases), extract it, and add `clice/bin` to `PATH`. With pixi: `pixi global install -c https://conda.clice.io clice`. Mason installs it with `:MasonInstall clice` |
| Windows  | Download `clice-<version>.x86_64-w64-mingw32.zip` or `aarch64-w64-mingw32.zip` from the [releases page](https://github.com/clice-io/clice/releases), extract it, and add the folder containing `clice.exe` (the archive's `clice/bin`) to `PATH`. With pixi: `pixi global install -c https://conda.clice.io clice` |

Verify the install in a terminal:

```shell
clice --version
clice --help
```

The release archive carries clice's own Clang resource directory in `lib/clang/...` next to
`bin`. Keep the archive layout when extracting; do not copy `clice.exe` alone. The **Install**
button re-checks the search path as soon as its command finishes, so no restart is needed; a
`PATH` you change yourself is picked up after Winc restarts.

### Install with pixi

The missing-clice notice offers **Install**, and the command palette offers **clice: Install
with pixi**; both run the official channel install:

```shell
pixi global install -c https://conda.clice.io clice
```

It needs [pixi](https://pixi.sh) 0.40 or later. pixi downloads the binary, verifies the
package and puts `clice` on `PATH`; Winc re-checks the search path when the command finishes,
so no restart is needed. The plugin still never downloads anything itself: the command is a
visible `pixi` invocation you approve, and the confirmation dialog says so. Without pixi, use
the release archive or conda from the table above and restart Winc after changing `PATH`.

clice asks the compiler of each compile command about its target, system headers and default
standard. That compiler must be available in the environment Winc starts clice with. For an
MSYS2 or Cygwin compiler on Windows, put its runtime's `bin` folder on the `PATH` of the
process that starts Winc, or configure the language with an `lsp.commands` object that sets
`env`.

## Language server

The plugin contributes `clice serve` for C, C++, Objective-C and Objective-C++. Winc uses it
when the plugin is enabled and no command is set for the language in
**Settings → Language Servers**. If you configured a command there, that command wins; set
`lsp.commands` to `clangd` if you want to keep clangd, or disable the plugin.

Enable **Settings → Modules → Language Servers** first. Opening a C or C++ file then asks
whether to start the server for the project; the status bar shows its state, diagnostics and
log.

clice reads the project's `compile_commands.json`. By default it looks in the project root and
each immediate subdirectory, such as `build/`. A `clice.toml`, `.clice/clice.toml` or
`.clice/clice.local.toml` changes what is loaded; see the
[configuration guide](https://docs.clice.io/clice/guide/config-guide). Files without a
compilation database can still work in the context of a file that includes them, and
compilation contexts can be switched from the code action menu.

## Commands

| Command | Where | What it does |
| ------- | ----- | ------------ |
| clice: Install with pixi | Command palette, missing-clice notice | Runs `pixi global install -c https://conda.clice.io clice`. Needs pixi; Winc re-checks clice when it finishes. |
| clice: Index Project | Toolbar, folder menu | Saves all files and runs `clice index -j <jobs>` in the background. The persisted index makes the next server start warm. |
| clice: Show Index Statistics | Folder menu | Runs `clice index stats` in the background: index size, translation units, shards and symbols. |
| clice: Lint Project | Toolbar, folder menu | Saves all files and runs `clice lint -j <jobs>` in the background. clang-tidy findings and compiler warnings appear as diagnostics with their check names. |
| clice: Format Project | Toolbar, folder menu | Asks for confirmation, saves all files and runs `clice format -j <jobs>`, rewriting every file of the build in place with its nearest `.clang-format`. |
| clice: Check Project Formatting | Folder menu | Runs `clice format --check -j <jobs>` and reports every place that needs formatting as a diagnostic, without writing files. |
| clice: Show Compile Command | File, tab and editor menus | Runs `clice command <file>` in the terminal: the entry from the compilation database and the resolved `-cc1` command. |
| clice: Show File Dependencies | File, tab and editor menus | Runs `clice query file-deps <file>` and opens the JSON in a new document: what the file includes and what includes it. |
| clice: Analyze Modules | Folder menu | Runs `clice analyze modules` and opens the JSON in a new document: module dependencies, cycles, hotspots and the code standing in the way of modules. |

Project commands appear when the project folder has `compile_commands.json`, a
`compile_commands.json` in an immediate subdirectory, `clice.toml`, `.clice/clice.toml` or
`.clice/clice.local.toml`. The file commands additionally need a C, C++, Objective-C or
Objective-C++ file.

File Dependencies and Analyze Modules read the persisted index; run **clice: Index Project**
after changing the compilation database or the project's sources.

Formatting the whole file with the language server still works through **Format Document**
(`Ctrl+Alt+L` on Windows and Linux); clice provides full and range formatting over LSP.

## Settings

| Setting | Default | Meaning |
| ------- | ------- | ------- |
| Parallel jobs | `0` | `-j` for index, lint and format. `0` uses `[workers] background` from the clice configuration for lint, and one worker per CPU for index and format. |

## Configuration

clice reads, in order, `.clice/clice.local.toml`, `.clice/clice.toml` and `clice.toml` in the
project root. Use it to add a compilation database elsewhere, group builds into
configurations, or keep vendored code out of lint and format:

```toml
[[rules]]
patterns = ["third_party/**", "gen/**"]
lint = false
format = false
```

The [configuration reference](https://docs.clice.io/clice/guide/configuration) lists every
option. clice's own docs cover [project setup](https://docs.clice.io/clice/guide/quick-start)
for CMake, Meson, Bazel, Make and other build systems.

## Troubleshooting

- **The plugin page says clice is missing.** Click **Install** to run the pixi command, or run
  `clice --version` in a terminal Winc can see, add the folder containing the executable to
  `PATH` and restart Winc.
- **No compilation database.** Configure with `cmake -B build
  -DCMAKE_EXPORT_COMPILE_COMMANDS=ON`, or generate one with `bear`, `compiledb`, Meson or your
  build system. clice also needs a compiler it can query.
- **Index reports 0 translation units.** Indexing is incremental. The first run builds every
  translation unit; a later run reports 0 when no source, header or compile command changed,
  which is not a failure. `clice index stats` shows the persisted counts. To rebuild from
  scratch, remove `.clice/cache` and run **clice: Index Project** again.
- **clice cannot find system headers or the compiler.** The compiler named by the compile
  command must be on the `PATH` of the Winc process, along with any runtime it needs.
- **Diagnostics are duplicated with clangd.** Both servers are running. Configure one command
  per language in **Settings → Language Servers**, or disable the plugin while you use clangd.
- **No definition of `std::mutex` or another standard type is found.** Winc does not start
  plugin servers while **Settings → Modules → Language Servers** is off, and it asks for the
  project's approval before the first start. Enable the module, open a C or C++ file and approve
  `clice serve` for the project; the plugin cannot switch the module on itself. Syntax
  highlighting alone comes from Winc's tree-sitter grammars, not from clice.
- **The server stops or crashes.** Open the clice output panel in the status bar. Session logs
  are under `<workspace>/.clice/logs/`; attach the newest one to a clice issue.
- **A project file is outside the index.** Run **clice: Index Project** after generating or
  changing the compilation database, or switch the file's compilation context from its code
  actions.

## Updates

`clice-version.json` in the repository records the release the plugin was last verified
against. The **Verify latest clice** GitHub workflow runs daily, downloads the newest stable
release, checks the CLI commands and the LSP handshake used here, and bumps the plugin version
with a changelog entry when a newer release passes. If a release breaks the CLI, the workflow
fails instead of updating the plugin.
