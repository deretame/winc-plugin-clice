# Changelog

## 1.2.2

- Point the eight `requires` links at `plugins/clice/OVERVIEW.md`; the old `clice/` path returned
  404 after the plugin moved.
- Declare `clice` in the top-level `requires`, so opening a C or C++ file without clice offers
  **Install** instead of a plain language-server warning.
- Run **Show Compile Command** and **Show File Dependencies** from `${project:root}`, so clice
  finds a database in a configuration folder such as `cmake-build-debug/`.
- Correct the Parallel jobs text: `0` uses `[workers] background` from the clice configuration
  for lint, and one worker per CPU for index and format.

## 1.2.1

- Move the plugin to `plugins/clice` and add the `manifestVersion`, `type` and `license` fields
  that Winc Registry requires. Installations created from a Git URL before this release must be
  installed again, because the plugin directory moved.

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
