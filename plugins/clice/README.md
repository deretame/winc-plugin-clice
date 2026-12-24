# clice

A [Winc](https://winc.si/) plugin that brings the [clice](https://github.com/clice-io/clice)
C/C++ language server to the editor, with project index, lint, format, compile-command, file
dependency and module analysis commands.

Plugin id: `deretame.clice`.

## Requirements

- Winc 0.3.798 or later, with **Settings → Modules → Language Servers** enabled.
- `clice` on `PATH`. The plugin only runs the installed `clice`; it never downloads or
  installs binaries.
- A compilation database (`compile_commands.json`) or a `clice.toml` / `.clice/clice.toml` in
  the project.

## Install clice

```shell
pixi global install -c https://conda.clice.io clice
```

Without pixi, download a release archive from the
[clice releases page](https://github.com/clice-io/clice/releases), extract it and put the folder
containing the executable on `PATH`. On Windows that is the archive's `clice/bin` with
`clice.exe`, and the archive layout must stay intact. Verify with `clice --version`.

When clice is missing, the plugin notice offers **Install** (the pixi command above) and
**How to Install** (the per-platform `PATH` steps). Winc re-checks clice when the install
finishes; a `PATH` you edit yourself is picked up after a restart.

## Install the plugin

In Winc open **Settings → Plugins → Add plugin → Install from Git URL** and enter
`https://github.com/deretame/winc-plugin-clice`. Install the **clice** plugin, enable it and
approve running `clice`.

## Use

Generate a compilation database, then open a C or C++ file and enable the language server for
the project when Winc asks:

```shell
cmake -B build -DCMAKE_EXPORT_COMPILE_COMMANDS=ON
```

| Command | What it does |
| ------- | ------------ |
| **clice: Index Project** | Build the project index; other commands read it |
| **clice: Show Index Statistics** | Report what the index covers |
| **clice: Lint Project** | Run `clice lint`, mapping findings to file, line, column and check code |
| **clice: Format Project** | Format every C and C++ file of the build in place |
| **clice: Check Project Formatting** | Report places that differ from the formatted text |
| **clice: Show Compile Command** | Show the compile command clice uses for a file |
| **clice: Show File Dependencies** | Show what a file depends on |
| **clice: Analyze Modules** | Analyze C++ modules |
| **clice: Install with pixi** | Run the pixi install after approval |

The Index, Lint and Format buttons appear on the plugin toolbar. **Parallel jobs** under
**Settings → Plugins → clice** sets the processes used by index, lint and format; `0` uses the
`background` workers from the clice configuration for lint, and one per CPU for index and format.

## Language server selection

Winc uses `clice serve` when the plugin is enabled and no command is configured for the
language in **Settings → Language Servers**. A command configured there takes precedence; set
`lsp.commands` to `clangd` if you want to keep clangd, or disable the plugin. Both servers
running at once duplicate completion and diagnostics.

## Troubleshooting

A disabled language server, a missing definition after an incremental index and an index that
reports zero files are covered in [OVERVIEW.md](OVERVIEW.md#troubleshooting), together with
per-platform setup and configuration.

## Updates

The catalog version is updated when a new clice release passes the repository's daily CLI and
LSP smoke test; [CHANGELOG.md](CHANGELOG.md) records each bump. [OVERVIEW.md](OVERVIEW.md) has
the full command, configuration and troubleshooting reference.

## License

MIT
