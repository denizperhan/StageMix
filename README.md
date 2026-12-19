# StageMix Offline Editor

Windows-first offline editor for Behringer X32 and Midas M32 scene preparation.

## Current status

This repository is the packaging/bootstrap stage. The previously shared ZIP prototypes are not yet a verified, complete Windows desktop application. Do not use generated files on a live console until format and hardware validation is complete.

## Build

The Windows installer is produced by GitHub Actions. Pushes to `main` and manual workflow dispatch build the Windows package and publish it as a workflow artifact.

See `.github/workflows/windows-build.yml`.
