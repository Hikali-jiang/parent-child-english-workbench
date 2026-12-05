"""Decode every referenced MP3 with soundfile and check signal, duration and format."""
import numpy as np
import soundfile as sf
import build_page as b
import us_voice as voice

lines = {r[4] for r in b.load_corpus()[2]} | {r[2] for r in b.load_fallback()[1]}
files = {voice.AUDIO / voice.filename(line) for line in lines}
seconds = 0
for path in files:
    samples, rate = sf.read(path)
    duration = len(samples) / rate
    assert rate == 24000 and samples.ndim == 1, path
    assert .2 < duration < 20 and np.isfinite(samples).all(), path
    assert np.max(np.abs(samples)) > .05 and np.mean(samples**2) > .00001, path
    seconds += duration
print(f"{len(lines)} texts, {len(files)} recordings, {seconds:.1f} seconds")
