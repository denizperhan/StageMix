# StageMix Offline Editor — Windows MVP 0.4.0

StageMix is an offline Windows desktop prototype for preparing Behringer X32 input-channel scenes without a connected console.

## Download

Open the repository's **Actions** tab, choose the latest successful **Build StageMix Windows Installer** run and download the `StageMix-Windows-Setup` artifact. Extract the ZIP and run `StageMix-Setup.exe`.

## 0.4.0 features

- Open Behringer X32 `.scn` files.
- Show the 32 input channels in a compact channel list.
- Rename input channels.
- Edit the four input-channel EQ bands using filter type, frequency, gain and Q/width controls.
- Display a frequency-response preview calculated from the saved EQ values. The VEQ curve is an approximation in this visualizer.
- Toggle channel EQ in/out.
- Edit input preamp low-cut enable and frequency.
- Edit channel dynamics enable, compressor/expander mode, Peak/RMS detector, Log/Linear envelope, threshold, ratio, knee, makeup gain, attack, hold and release.
- Display a static compressor input/output transfer curve based on threshold, ratio and knee.
- Preserve untouched SCN lines, including unknown command addresses.
- Save As and read the saved file back to check byte equality.
- Export a copy to a selected USB folder and read it back.
- Operate locally without mixer connection, account, or internet after installation.

## X32 EQ layout

X32 input channels have a four-band parametric EQ. Mix buses, matrices and main outputs use a six-band EQ. This release's visual editor covers the **four-band input-channel EQ** only; bus/matrix/main EQ pages are not yet implemented. The six-band `.chn` file supplied separately is not interpreted by this build.

## Important limitations and safety

This is an early offline editor, not a complete X32/M32 replacement for the manufacturer's editor. The current release supports X32 input-channel EQ, preamp low cut and channel dynamics editing. Fader, pan, routing, FX, DCA, mute groups, show/cue management, snippets, M32 model differences and firmware-specific validation are not yet implemented.

The EQ graph is a parameter-derived visual preview, not a real-time audio analyzer. The compressor graph is a static transfer curve, not a live gain-reduction meter or audio processor. The console performs the actual audio processing when the saved scene is loaded.

USB export currently writes a verified `.scn` file into the selected folder. The full X32 USB show-folder workflow has not yet been verified on hardware. Byte-level read-back verifies file integrity, not console acceptance or firmware compatibility. Test with a duplicate scene and never overwrite your only show backup. Do not load an unverified scene during a live event.

The automated tests use synthetic scene data. No customer show files or channel presets are included in this repository. Real-console testing on the exact mixer model and firmware remains necessary.

## Development tests

```powershell
python -m unittest discover -s tests -v
```

## Privacy

Keep personal shows, scene files, channel presets and console backups off public repositories. Make this repository private in GitHub before adding any non-public project data.
