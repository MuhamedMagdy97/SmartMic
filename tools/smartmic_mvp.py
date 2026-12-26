"""SmartMic console MVP: microphone silence -> Discord mute hotkey.

Example:
    py -3 tools/smartmic_mvp.py --seconds 30 --unmute-hotkey ctrl+alt+m

The MVP uses Discord's documented Ctrl+Shift+M shortcut. It does not claim
Discord state verification because Discord does not expose a supported API.
"""

from __future__ import annotations

import argparse
import sys
import threading
import time

import numpy as np
import sounddevice as sd

sys.path.insert(0, __import__('pathlib').Path(__file__).resolve().parents[1].as_posix())

from smartmic.core.silence_detector import SilenceDetector
from smartmic.integrations.discord_controller import DiscordController


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('--seconds', type=float, default=300, help='silence duration before muting')
    parser.add_argument('--threshold', type=float, default=0.02, help='RMS voice threshold (0..1)')
    parser.add_argument('--unmute-hotkey', default='ctrl+alt+m', help='global hotkey to manually unmute/reset')
    parser.add_argument('--device', type=int, default=None, help='sounddevice input device index')
    args = parser.parse_args()
    if args.seconds <= 0 or not 0 < args.threshold < 1:
        parser.error('--seconds must be positive and --threshold must be between 0 and 1')

    try:
        import keyboard
    except ImportError:
        print('Missing dependency: keyboard. Install requirements.txt first.', file=sys.stderr)
        return 2

    controller = DiscordController()
    detector = SilenceDetector(args.seconds, args.threshold)
    muted_by_smartmic = False
    lock = threading.Lock()

    def manual_unmute() -> None:
        nonlocal muted_by_smartmic
        with lock:
            if muted_by_smartmic:
                sent = controller.send_mute_hotkey()
                print(f'\nManual Discord unmute hotkey sent: {sent}')
                muted_by_smartmic = False
            detector.reset()
            print('Silence timer reset.')

    keyboard.add_hotkey(args.unmute_hotkey, manual_unmute)

    def callback(indata, frames, callback_time, status) -> None:
        nonlocal muted_by_smartmic
        if status:
            print(f'\nAudio: {status}', file=sys.stderr)
        rms = float(np.sqrt(np.mean(np.square(indata[:, 0], dtype=np.float64))))
        expired = detector.process_rms(rms)
        if expired and not muted_by_smartmic:
            with lock:
                if not muted_by_smartmic:
                    sent = controller.send_mute_hotkey()
                    muted_by_smartmic = True
                    print(f'\nSilence timeout reached. Discord mute hotkey sent: {sent} (state unverified)')
                    detector.reset()

    print(f'Monitoring microphone. Timeout={args.seconds:g}s, threshold={args.threshold:g}')
    print(f'Press {args.unmute_hotkey} to send Discord unmute and reset the timer; Ctrl+C exits.')
    try:
        with sd.InputStream(device=args.device, channels=1, callback=callback, blocksize=1024):
            while True:
                time.sleep(0.25)
    except KeyboardInterrupt:
        print('\nStopped.')
    except Exception as exc:
        print(f'Could not open microphone: {exc}', file=sys.stderr)
        return 1
    finally:
        keyboard.remove_hotkey(args.unmute_hotkey)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
