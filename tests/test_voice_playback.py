"""Audio cancellation tests without touching any audio devices or desktop."""
import unittest
from unittest.mock import MagicMock, patch

from core.wechat_sender.virtual_mic import VirtualMicInjector


class VoicePlaybackTests(unittest.TestCase):
    @patch('core.wechat_sender.virtual_mic.sd')
    def test_focus_loss_stops_audio_instead_of_waiting_to_end(self, sd):
        injector = object.__new__(VirtualMicInjector)
        injector._playback_index = 4
        injector.playback_keyword = 'test device'
        event = MagicMock()
        event.is_set.return_value = False
        event.wait.return_value = True
        sd.get_stream.return_value.active = True
        with self.assertRaisesRegex(RuntimeError, 'foreground change'):
            injector.play_prepared(([0.0], 44100, 3), event)
        sd.play.assert_called_once()
        sd.stop.assert_called_once()
        sd.wait.assert_not_called()

    @patch('core.wechat_sender.virtual_mic.sd')
    def test_already_cancelled_does_not_play(self, sd):
        injector = object.__new__(VirtualMicInjector)
        event = MagicMock()
        event.is_set.return_value = True
        with self.assertRaisesRegex(RuntimeError, 'before playback'):
            injector.play_prepared(([0.0], 44100, 3), event)
        sd.play.assert_not_called()


if __name__ == '__main__':
    unittest.main()
