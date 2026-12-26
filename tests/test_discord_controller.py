import unittest
from unittest.mock import patch

from smartmic.integrations.discord_controller import DiscordController, MuteState


class SequenceReader:
    def __init__(self, *states):
        self.states = list(states)

    def read(self):
        return self.states.pop(0) if len(self.states) > 1 else self.states[0]


class DiscordControllerTests(unittest.TestCase):
    def test_refuses_unknown_state(self):
        controller = DiscordController(SequenceReader(MuteState.UNKNOWN))
        result = controller.mute()
        self.assertFalse(result.success)

    def test_does_not_toggle_already_muted(self):
        controller = DiscordController(SequenceReader(MuteState.MUTED))
        with patch("smartmic.integrations.discord_controller._send_discord_mute_hotkey") as send:
            result = controller.mute()
        send.assert_not_called()
        self.assertTrue(result.success)

    def test_requires_verified_transition(self):
        controller = DiscordController(SequenceReader(MuteState.UNMUTED, MuteState.MUTED))
        with patch("smartmic.integrations.discord_controller._send_discord_mute_hotkey", return_value=True):
            result = controller.mute()
        self.assertTrue(result.success)

    def test_does_not_claim_success_when_transition_not_observed(self):
        controller = DiscordController(SequenceReader(MuteState.UNMUTED, MuteState.UNMUTED))
        with patch("smartmic.integrations.discord_controller._send_discord_mute_hotkey", return_value=True):
            result = controller.mute()
        self.assertFalse(result.success)


if __name__ == "__main__":
    unittest.main()
