"""Conservative Discord desktop integration.

Discord documents Ctrl+Shift+M as its mute/unmute shortcut, but does not expose
a supported API for muting the local user's microphone.  This module therefore
never reports success unless it can first observe Discord's mute control through
Windows UI Automation.
"""

from __future__ import annotations

import ctypes
import time
from dataclasses import dataclass
from enum import Enum
from typing import Protocol


class MuteState(str, Enum):
    MUTED = "muted"
    UNMUTED = "unmuted"
    DISCONNECTED = "disconnected"
    UNKNOWN = "unknown"


class StateReader(Protocol):
    def read(self) -> MuteState: ...


@dataclass(frozen=True)
class MuteResult:
    success: bool
    state: MuteState
    message: str


class DiscordController:
    """Control Discord without touching the global Windows microphone."""

    def __init__(self, reader: StateReader | None = None) -> None:
        self.reader = reader or WindowsDiscordStateReader()

    def state(self) -> MuteState:
        return self.reader.read()

    def mute(self) -> MuteResult:
        before = self.state()
        if before is MuteState.MUTED:
            return MuteResult(True, before, "Discord was already muted")
        if before is not MuteState.UNMUTED:
            return MuteResult(False, before, "Discord mute state is not verifiable")

        if not _send_discord_mute_hotkey():
            return MuteResult(False, MuteState.UNKNOWN, "Could not send Discord hotkey")
        time.sleep(0.35)
        after = self.state()
        if after is MuteState.MUTED:
            return MuteResult(True, after, "Discord mute verified")
        return MuteResult(False, after, "Discord did not expose a verified muted state")

    def send_mute_hotkey(self) -> bool:
        """Best-effort documented Discord mute toggle for the MVP.

        This deliberately does not claim that Discord changed state. The caller
        must present the result as unverified unless it can observe Discord.
        """
        return _send_discord_mute_hotkey()


def _send_discord_mute_hotkey() -> bool:
    """Send Ctrl+Shift+M through SendInput (Windows only)."""
    if not hasattr(ctypes, "windll"):
        return False
    user32 = ctypes.windll.user32
    KEYEVENTF_KEYUP = 0x0002
    VK_CONTROL, VK_SHIFT, VK_M = 0x11, 0x10, 0x4D

    class KEYBDINPUT(ctypes.Structure):
        _fields_ = [("wVk", ctypes.c_ushort), ("wScan", ctypes.c_ushort),
                    ("dwFlags", ctypes.c_ulong), ("time", ctypes.c_ulong),
                    ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong))]

    class INPUT(ctypes.Structure):
        _fields_ = [("type", ctypes.c_ulong), ("ki", KEYBDINPUT)]

    extra = ctypes.c_ulong(0)
    events = [
        INPUT(1, KEYBDINPUT(VK_CONTROL, 0, 0, 0, ctypes.pointer(extra))),
        INPUT(1, KEYBDINPUT(VK_SHIFT, 0, 0, 0, ctypes.pointer(extra))),
        INPUT(1, KEYBDINPUT(VK_M, 0, 0, 0, ctypes.pointer(extra))),
        INPUT(1, KEYBDINPUT(VK_M, 0, KEYEVENTF_KEYUP, 0, ctypes.pointer(extra))),
        INPUT(1, KEYBDINPUT(VK_SHIFT, 0, KEYEVENTF_KEYUP, 0, ctypes.pointer(extra))),
        INPUT(1, KEYBDINPUT(VK_CONTROL, 0, KEYEVENTF_KEYUP, 0, ctypes.pointer(extra))),
    ]
    sent = user32.SendInput(len(events), (INPUT * len(events))(*events), ctypes.sizeof(INPUT))
    return sent == len(events)


class WindowsDiscordStateReader:
    """Read the Discord mute button when pywinauto/UIA exposes it.

    Electron accessibility exposure varies by Discord build.  Unknown is an
    intentional result; callers must not infer a state from a key press.
    """

    def read(self) -> MuteState:
        try:
            from pywinauto import Desktop
        except ImportError:
            return MuteState.UNKNOWN
        try:
            windows = Desktop(backend="uia").windows(title_re=".*Discord.*")
            if not windows:
                return MuteState.DISCONNECTED
            for window in windows:
                for control in window.descendants(control_type="Button"):
                    name = (control.window_text() or "").lower()
                    if "mute" not in name or "deafen" in name:
                        continue
                    # Discord may expose either a toggle state or an accessible name.
                    try:
                        toggle = control.get_toggle_state()
                        return MuteState.MUTED if toggle else MuteState.UNMUTED
                    except Exception:
                        if "unmute" in name:
                            return MuteState.MUTED
                        if "mute" in name:
                            return MuteState.UNMUTED
            return MuteState.UNKNOWN
        except Exception:
            return MuteState.UNKNOWN
