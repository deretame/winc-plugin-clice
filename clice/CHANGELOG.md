# Changelog

## 1.2.0

- When clice is missing, the notice now offers **Install** (the pixi command) next to **How to
  Install** (the per-platform `PATH` steps). Requires Winc 0.3.798; Winc re-checks clice when
  the install finishes, so no restart is needed.
- Refresh the vendored plugin schema to the 0.3.798 copy, which adds `requires[].install`.

## 1.1.0

- Add **clice: Install with pixi**, a one-click command that installs clice from the official
  Conda channel. It requires pixi; the declarative plugin still downloads nothing itself.

## 1.0.0

- Initial release: `clice serve` as the C, C++, Objective-C and Objective-C++ language server;
  project index, index statistics, lint, format and format-check commands; compile command,
  file dependency and module analysis commands; one problem pattern for lint and formatting
  diagnostics.
