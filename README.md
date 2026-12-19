# StageMix Offline Editor — Development 0.5.0

StageMix is an offline Windows desktop prototype. The current development branch adds a neutral workspace inventory for X32 inputs, buses, matrices and Main L/R.

## Download

Open the repository's **Actions** tab, choose the latest successful **Build StageMix Windows Installer** run and download the `StageMix-Windows-Setup` artifact. Extract the ZIP and run `StageMix-Setup.exe`.

## 0.5.0 development features

- Starts in a blank workspace without requiring an existing `.scn` file.
- Shows 32 input channels, 16 mix buses, 6 matrices and Main L/R in separate sections.
- Displays neutral EQ gain starting values; Main L/R has a 31-band stereo GEQ insert, with all 31 bands and master at 0 dB.
- Save As and USB export create a partial neutral SCN for the requested channel strips.
- Input-channel EQ, low-cut and dynamics controls are available immediately in the blank session; opening an existing `.scn` remains optional.

**Blank scene export:** Save As and USB export now generate a partial X32 `.scn` file containing explicit neutral strip blocks for all 32 inputs, 16 mix buses, 6 matrices and Main L/R. The Main L/R strip is assigned a stereo 31-band GEQ insert in FX5; its 31 bands and master gain start at 0 dB. Matrix insert sections remain OFF and do not receive a GEQ.

**Scope limitation:** This file does not reset console-wide routing, output patching, headamps, DCAs, mute groups, FX send/return setup, or other show/global settings. It is not a whole-console factory reset or a complete show template. The generated format has been checked structurally and against the published X32 scene address/parameter syntax, but it has not yet been loaded on a physical X32 and cannot be described as hardware-verified. Use a duplicate console scene, not during a live event.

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

X32 input channels have a four-band parametric EQ. Mix buses, matrices and main outputs use a six-band EQ. This release's parameter editor covers the **four-band input-channel EQ** only; bus/matrix/main controls are neutral start-state views, not full parametric EQ editors. The six-band `.chn` file supplied separately is not interpreted by this build.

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
