import tempfile
import unittest
from pathlib import Path

from lyxel_editor import _score_window, _write_srt


class EditorTests(unittest.TestCase):
    def test_exciting_transcript_scores_higher(self):
        calm = [{"start": 1.0, "end": 4.0, "text": "Estamos caminando por el mapa."}]
        hype = [{"start": 1.0, "end": 4.0, "text": "¡No puede ser! Increíble, clutch, vamos!"}]
        calm_score, _ = _score_window(calm, 0, 10)
        hype_score, _ = _score_window(hype, 0, 10)
        self.assertGreater(hype_score, calm_score)

    def test_srt_is_written_with_clip_relative_timestamps(self):
        segments = [{"start": 12.0, "end": 14.0, "text": "¡Qué buena jugada!"}]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "clip.srt"
            self.assertTrue(_write_srt(segments, 10.0, 20.0, path))
            text = path.read_text(encoding="utf-8")
            self.assertIn("00:00:02,000 --> 00:00:04,000", text)
            self.assertIn("¡Qué buena jugada!", text)


if __name__ == "__main__":
    unittest.main()
