# StageMix Offline Editor — Windows MVP 0.3.1

A compact, fully offline Windows desktop prototype for opening and inspecting Behringer X32 scene (.scn) files.

## Download the Windows installer

Open the repository's **Actions** tab and select the latest successful **Build StageMix Windows Installer** run. Download the `StageMix-Windows-Setup` artifact from the run summary. The installer file inside is named `StageMix-Setup.exe`.

A push to `main` or a manual workflow dispatch starts a Windows build. The GitHub Actions build runs the unit tests before packaging.

## Current MVP capabilities

- Open an X32 .scn file.
- List up to 32 input channels and display channel names.
- Inspect raw preamp, gate, dynamics, EQ, main-mix, EQ-band and bus-send command lines.
- Rename a channel by replacing only its channel-config name token.
- Save As a new .scn file and read it back to verify byte equality.
- Export a copy to a user-selected USB folder and read it back.
- Preserve unknown command lines when editing a channel name.
- The application itself needs no account, network connection, or mixer connection.

## Important limitations

This is an early file-inspection prototype, **not a full X32/M32 editor**. It does not yet provide validated fader, pan, gain, EQ, dynamics, routing, FX, DCA, mute-group, show/cue or snippet editing. USB export currently writes a verified .scn copy to the selected folder; the exact X32 USB show-folder workflow has not been validated. Byte-level re-read verifies file integrity, not that a console will accept the file. Test on a backup scene and never overwrite a show file you need.

The CI tests use synthetic test data. Privately supplied show files and channel presets are deliberately excluded from this public repository. Before use on real hardware, perform controlled validation on the intended X32 model and firmware.

## Development tests

```powershell
python -m unittest discover -s tests -v
```

## Privacy

Do not commit personal show files, scenes, channel presets, passwords, or console backups to this repository. Keep those files on your own computer or USB drive.
