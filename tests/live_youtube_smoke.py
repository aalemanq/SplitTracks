"""Opt-in live smoke test for YouTube, Demucs, analysis, and MP3 export."""

import shutil
import tempfile
import unittest
from pathlib import Path

from analysis import analyze_audio
from engine import STEM_ORDER, SeparationEngine


YOUTUBE_URL = "https://www.youtube.com/watch?v=Mh1hKt5kQ_4"


class LiveYoutubeSmokeTest(unittest.TestCase):
    def test_download_split_analyze_and_export(self) -> None:
        engine = SeparationEngine()
        destination = Path(tempfile.mkdtemp(prefix="split-tracks-live-test-"))
        self.addCleanup(shutil.rmtree, destination, True)
        download = engine.download_youtube(YOUTUBE_URL)
        self.addCleanup(shutil.rmtree, download.temporary_dir, True)

        source_info = engine.probe(download.path)
        self.assertEqual(source_info.channels, 2)
        self.assertGreater(source_info.duration, 20)
        self.assertEqual(download.artist, "The Beatles")
        self.assertIn("Her Majesty", download.title)

        analysis = analyze_audio(download.path)
        self.assertEqual(len(analysis.spectrum), 47)
        self.assertIsNotNone(analysis.peak_dbfs)

        separation = engine.separate(download.path, destination, STEM_ORDER)
        self.assertEqual(len(separation.stems), len(STEM_ORDER))
        self.assertTrue(separation.report_path.is_file())
        for stem in separation.stems:
            self.assertTrue(stem.path.is_file(), stem.name)
            self.assertGreater(stem.path.stat().st_size, 1024, stem.name)
            stem_info = engine.probe(stem.path)
            self.assertEqual(stem_info.channels, 2, stem.name)
            self.assertAlmostEqual(stem_info.duration, source_info.duration, delta=0.2, msg=stem.name)

        stem_data = [
            {"name": stem.name, "path": str(stem.path), "volume": 1.0, "mute": False, "solo": False}
            for stem in separation.stems
        ]
        export_dir = destination / "exports"
        mp3_stems = engine.export_stems_mp3(
            stem_data,
            export_dir,
            source_info.sample_rate,
            source_info.channels,
        )
        self.assertEqual(len(mp3_stems), len(STEM_ORDER))
        self.assertTrue(all(path.is_file() and path.stat().st_size > 1024 for path in mp3_stems))

        mix_path, _warning = engine.mix(
            stem_data,
            export_dir,
            source_info.sample_rate,
            source_info.channels,
        )
        mix_info = engine.probe(mix_path)
        self.assertEqual(mix_info.channels, 2)
        self.assertAlmostEqual(mix_info.duration, source_info.duration, delta=0.2)


if __name__ == "__main__":
    unittest.main()
