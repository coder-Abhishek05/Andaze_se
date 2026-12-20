"""Unit tests verifying core pipeline logic, media tools, and live bug fixes."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import config, cues, frames, local_asr, pipeline, store  # noqa: E402
from app.agent import fallback_recipe, lookup_measure_hints  # noqa: E402
from app.models import Job, JobStatus, Step  # noqa: E402


class TestCueEngine(unittest.TestCase):
    def test_roman_and_devanagari_detection(self):
        res = cues.analyze_transcript_text(
            "[00:10] Ab thoda sa desi ghee daalo aur halka bhoono.\n"
            "[00:45] इसमें चुटकी भर हल्दी और स्वाद अनुसार नमक डालें।\n"
            "[01:20] Jab tak rang badal jaaye aur khushboo aaye, pakne do.\n",
            duration_sec=120,
            max_cues=6,
            hint_fn=lookup_measure_hints,
        )
        self.assertEqual(res["cues_detected"], 3)
        self.assertEqual(res["cues"][0]["script"], "Roman / Hinglish")
        self.assertEqual(res["cues"][1]["script"], "Devanagari")
        self.assertGreater(len(res["cues"][1]["hints"]), 0)
        self.assertEqual(res["cues"][0]["ingredient_bonus"], 2)

    def test_bucket_spreading_beats_naive_frontloaded(self):
        transcript = "\n".join(
            [
                "[00:10] Thoda sa ghee daalo.",
                "[00:20] Thoda aur ghee daal do.",
                "[00:30] Halka garam karo.",
                "[00:40] Zara sa jeera nahi, gajar daalo.",
                "[00:50] Thoda bhoono gajar ko.",
                "[01:00] Dheemi aanch par chalate rehna.",
                "[04:00] Itna doodh daalna ki gaajar doob jaaye.",
                "[07:30] Jab tak doodh sookh na jaaye pakne do.",
                "[10:15] Ab swaad anusaar chini aur thoda sa mawa mila do.",
            ]
        )
        res = cues.analyze_transcript_text(transcript, duration_sec=720, max_cues=5, hint_fn=lookup_measure_hints)
        self.assertGreater(res["coverage_spread_pct"], res["coverage_naive_pct"])
        selected_ts = [c["timestamp_sec"] for c in res["cues"] if c["selected"]]
        self.assertGreater(max(selected_ts), 500)

    def test_multilingual_general_cooking_parser_and_ingredients(self):
        words = [
            {"word": "First", "start": 1.0, "end": 1.3},
            {"word": "boil", "start": 1.4, "end": 1.7},
            {"word": "2", "start": 1.8, "end": 2.0},
            {"word": "cups", "start": 2.1, "end": 2.4},
            {"word": "water", "start": 2.5, "end": 2.8},
            {"word": "for", "start": 2.9, "end": 3.1},
            {"word": "chai.", "start": 3.2, "end": 3.6},
            {"word": "Then", "start": 8.0, "end": 8.3},
            {"word": "add", "start": 8.4, "end": 8.7},
            {"word": "1", "start": 8.8, "end": 9.0},
            {"word": "cup", "start": 9.1, "end": 9.4},
            {"word": "milk", "start": 9.5, "end": 9.8},
            {"word": "and", "start": 9.9, "end": 10.1},
            {"word": "sugar.", "start": 10.2, "end": 10.6},
        ]
        selected, _ = cues.extract_instruction_cues(words, duration=15.0, max_cues=6)
        self.assertEqual(len(selected), 2)
        sents = cues.split_sentences(words)
        title = cues.infer_recipe_title(sents, filename="morning.mp4")
        self.assertIn("Chai", title)
        ings = cues.extract_ingredients_from_sentences(sents)
        names = {g["item"].lower(): g["quantity"] for g in ings}
        self.assertIn("water", names)
        self.assertEqual(names["water"], "2 cups")
        self.assertEqual(names["milk"], "1 cup")


    def test_butter_chicken_outranks_incidental_paneer_and_splits_long_speech(self):
        # Reproduce the exact intro + incidental mid-video paneer mention
        sents = [
            {"text": "Today we are making delicious butter chicken recipe, take 1 kilo chicken.", "start": 0.0, "end": 5.0},
            {"text": "Marinate with ginger garlic paste and curd.", "start": 6.0, "end": 10.0},
            {"text": "Some people serve paneer on the side.", "start": 170.0, "end": 173.0},
        ]
        self.assertEqual(cues.infer_recipe_title(sents, filename="Screen Recording 2026.mp4"), "Butter Chicken")

        # Continuous 60-word speech without periods should split into <= 26-word segments
        words = [{"word": f"word{i}", "start": i * 0.3, "end": i * 0.3 + 0.2} for i in range(60)]
        split = cues.split_sentences(words)
        self.assertGreaterEqual(len(split), 3)
        self.assertTrue(all(len(s["text"].split()) <= 26 for s in split))


class TestCueIndexMerge(unittest.TestCase):
    def test_dropped_middle_cue_does_not_shift_frames(self):
        detected = [
            cues.Cue(phrase="thoda ghee", start=10.0, end=12.0, sentence="s0", score=5),
            cues.Cue(phrase="bhoono", start=40.0, end=42.0, sentence="s1", score=4),
            cues.Cue(phrase="doob jaaye", start=90.0, end=93.0, sentence="s2", score=6),
        ]
        urls = {
            0: ["f0a", "f0b", "f0c"],
            1: ["f1a", "f1b", "f1c"],
            2: ["f2a", "f2b", "f2c"],
        }
        llm_steps = [
            Step(
                step_number=1,
                cue_index=2,
                title="Milk",
                timestamp_sec=999.0,
                timestamp_label="99:99",
                original_quote="s2",
                vague_cue_detected="doob jaaye",
                interpreted_quantity="750 ml",
                visual_checkpoint="just covered",
            ),
            Step(
                step_number=2,
                cue_index=0,
                title="Ghee",
                timestamp_sec=1.0,
                timestamp_label="00:01",
                original_quote="s0",
                vague_cue_detected="thoda ghee",
                interpreted_quantity="2 tbsp",
                visual_checkpoint="glistening",
            ),
        ]
        notes: list[str] = []
        merged = pipeline.merge_steps_with_cues(llm_steps, detected, urls, notes)
        self.assertEqual(len(merged), 2)
        self.assertEqual(merged[0].timestamp_sec, 10.0)
        self.assertEqual(merged[0].frame_url, "f0b")
        self.assertEqual(merged[1].timestamp_sec, 90.0)
        self.assertEqual(merged[1].frame_url, "f2b")
        self.assertTrue(any("omitted 1 cue" in n for n in notes))

    def test_fallback_recipe_populates_cue_index_and_devanagari_hint(self):
        detected = [
            cues.Cue(phrase="थोड़ा सा", start=15.0, end=17.0, sentence="थोड़ा सा घी डालें", score=5),
        ]
        rec = fallback_recipe(detected, title="Test")
        self.assertEqual(rec.steps[0].cue_index, 0)
        self.assertIn("tbsp", rec.steps[0].interpreted_quantity)


class TestUtf8StoreAndMediaTools(unittest.TestCase):
    def test_devanagari_and_curly_quotes_round_trip(self):
        with tempfile.TemporaryDirectory() as td:
            with patch.object(config, "DATA_DIR", Path(td)), patch.object(config, "MOCK_MODE", True):
                job = Job(
                    job_id="utf8-test-job",
                    status=JobStatus.COMPLETED,
                    message="“थोड़ा सा घी” — ready!",
                )
                store.save_job(job)
                loaded = store.get_job("utf8-test-job")
                self.assertIsNotNone(loaded)
                self.assertEqual(loaded.message, "“थोड़ा सा घी” — ready!")
                listed = store.list_jobs(limit=5)
                self.assertEqual(len(listed), 1)

    def test_ffmpeg_and_whisper_ready_and_real_frame_extraction(self):
        self.assertTrue(frames.ffmpeg_available(), "Bundled imageio-ffmpeg must be available")
        self.assertTrue(local_asr.whisper_available(), "faster-whisper must be installed")
        exe = frames.get_ffmpeg_exe()
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            vid = tmp / "clip.mp4"
            subprocess.run(
                [
                    exe,
                    "-y",
                    "-loglevel",
                    "error",
                    "-f",
                    "lavfi",
                    "-i",
                    "color=c=orange:s=320x240:d=4",
                    "-f",
                    "lavfi",
                    "-i",
                    "anullsrc=r=16000:cl=mono",
                    "-t",
                    "4",
                    "-c:v",
                    "libx264",
                    "-pix_fmt",
                    "yuv420p",
                    str(vid),
                ],
                check=True,
            )
            self.assertTrue(frames.has_video_stream(vid))
            self.assertGreater(frames.probe_duration(vid), 3.0)
            extracted = frames.extract_frames(vid, 2.0, tmp / "frames", "cue0", 4.0)
            self.assertEqual(len(extracted), 3)
            wav = frames.extract_audio_wav(vid, tmp / "out.wav")
            self.assertTrue(wav.exists() and wav.stat().st_size > 1000)


if __name__ == "__main__":
    unittest.main()
