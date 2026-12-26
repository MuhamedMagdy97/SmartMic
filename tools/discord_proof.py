"""Live proof probe for Discord-specific muting.

Run while connected to a Discord voice channel:
    py -3 tools/discord_proof.py

The probe refuses to toggle Discord if its current state cannot be verified.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from smartmic.integrations.discord_controller import DiscordController


def main() -> int:
    controller = DiscordController()
    before = controller.state()
    print(f"Discord state before: {before.value}")
    if before.value != "unmuted":
        print("PROOF BLOCKED: Discord must be visibly unmuted and UI Automation must expose that state.")
        return 2
    result = controller.mute()
    print(result.message)
    print(f"Discord state after:  {result.state.value}")
    print("PROOF PASSED: Discord-specific mute was verified." if result.success else "PROOF FAILED: mute was not verified.")
    return 0 if result.success else 1


if __name__ == "__main__":
    raise SystemExit(main())
