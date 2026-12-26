import unittest

from smartmic.core.silence_detector import SilenceDetector


class SilenceDetectorTests(unittest.TestCase):
    def test_voice_resets_timer(self):
        detector = SilenceDetector(5, 0.1)
        detector.reset(10)
        self.assertFalse(detector.process_rms(0.2, 14))
        self.assertFalse(detector.process_rms(0.0, 18))

    def test_silence_expires(self):
        detector = SilenceDetector(5, 0.1)
        detector.reset(10)
        self.assertTrue(detector.process_rms(0.0, 15))

    def test_reset_after_manual_unmute(self):
        detector = SilenceDetector(5, 0.1)
        detector.reset(20)
        self.assertFalse(detector.process_rms(0.0, 24))
