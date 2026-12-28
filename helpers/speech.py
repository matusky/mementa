"""What is said in a recording, line by line, with the second of each line."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import job, tell
from faster_whisper import WhisperModel

j = job()
m = WhisperModel(j['models'] + '/speech', device='cpu', compute_type='int8', cpu_threads=4)
for f in j['files']:
    try:
        lines, about = m.transcribe(f['path'], language=j.get('language'), vad_filter=True, condition_on_previous_text=False, beam_size=5)
        words = [[round(l.start, 1), l.text.strip()] for l in lines if l.text.strip()]
    except IndexError:          # a film without sound
        tell(id=f['id'], words=[])
        continue
    except Exception as e:      # one file that cannot be read does not stop the others
        tell(id=f['id'], error=f'{type(e).__name__}: {e}')
        continue
    tell(id=f['id'], words=words, language=about.language, seconds=round(about.duration, 1))
