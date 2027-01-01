"""The voice-over of the demonstration: timing of the sentences (no speech synthesis needed)."""

import importlib.util
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location("voiceover", os.path.join(ROOT, "scripts", "voiceover.py"))
voiceover = importlib.util.module_from_spec(spec)
spec.loader.exec_module(voiceover)

SUBTITLES = "1\n00:00:00,000 --> 00:00:02,000\nUn\n\n2\n00:00:02,000 --> 00:01:05,500\nDeux\n"


def speaker(duration, asked):
    """A voice saying every sentence in ``duration`` seconds at the rate 100."""
    def speak(sentence, rate):
        asked.append((sentence, rate))
        return b"\x01\x00" * int(duration * 100 / rate * voiceover.FRAMES)
    return speak


def test_subtitles_are_read():
    assert voiceover.readSubtitles(SUBTITLES) == [(0.0, 2.0, "Un"), (2.0, 65.5, "Deux")]


def test_a_sentence_too_long_is_said_faster_then_pushes_the_next():
    asked = []
    placed = voiceover.schedule(voiceover.readSubtitles(SUBTITLES), speaker(4.0, asked), 100, 150)
    assert asked[:2] == [("Un", 100), ("Un", 150)]
    end = placed[0][0] + len(placed[0][2]) / (2.0 * voiceover.FRAMES)
    assert placed[1][0] >= end
    assert placed[1][3] > 0


def test_the_track_places_each_sentence_at_its_time():
    placed = voiceover.schedule(voiceover.readSubtitles(SUBTITLES), speaker(0.5, []), 100, 150, offset=3.0)
    data = voiceover.track(placed)
    first = 2 * int((3.0 + voiceover.LEAD) * voiceover.FRAMES)
    assert data[:first] == bytes(first) and data[first:first + 2] == b"\x01\x00"


def test_every_sentence_belongs_to_a_caption_of_the_demonstration():
    with open(os.path.join(ROOT, "scripts", "aircraft_video_demo.py"), encoding="utf-8") as stream:
        source = stream.read()
    assert not [caption for caption in voiceover.NARRATION if '"%s"' % caption not in source]
