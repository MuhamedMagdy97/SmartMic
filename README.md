# SmartMic

SmartMic is being built as a Windows utility that monitors local microphone
silence and mutes Discord only.

## Discord integration proof first

Discord's official desktop shortcut is **Ctrl+Shift+M**. Discord does not
publish a supported API for muting the local user's microphone. SmartMic uses
the documented shortcut, but only after Windows UI Automation exposes Discord's
current mute state. It verifies the state after the key press and never claims
success otherwise. It never changes the Windows microphone or any other app.

With Discord running and connected to a voice channel, install dependencies and
run:

```powershell
py -3 -m pip install -r requirements.txt
py -3 tools/discord_proof.py
```

The probe must print `PROOF PASSED` before the GUI and audio engine are treated
as ready for integration. If it prints `PROOF BLOCKED`, the installed Discord
build is not exposing a verifiable mute state through UI Automation; SmartMic
will not simulate success.

## Current status

The Discord safety boundary and automated tests are implemented first. The
audio engine, timer, settings, tray, GUI, and packaging are intentionally next;
they depend on the live Discord proof rather than assuming it.

## Console MVP

The best-effort end-to-end microphone flow is available while the verified
Discord-state problem is being evaluated:

```powershell
py -3 -m pip install -r requirements.txt
py -3 tools/smartmic_mvp.py --seconds 30 --unmute-hotkey ctrl+alt+m
```

After 30 seconds below the RMS threshold, it sends Discord's mute shortcut.
Press `Ctrl+Alt+M` to send the same Discord toggle shortcut and reset the
timer. The console explicitly labels the Discord result as unverified.

## GUI and executable

The PySide6 interface is in `smartmic/main.py`. It persists the timeout,
threshold, and manual-unmute hotkey, shows the live microphone RMS level, and
starts/stops the same monitoring engine.

Build the standalone Windows executable:

```powershell
py -3 -m pip install -r requirements.txt
py -3 build.py
```

The result is `dist\SmartMic.exe`. The GUI still labels Discord state as
unverified because the desktop client does not expose a supported state API.
