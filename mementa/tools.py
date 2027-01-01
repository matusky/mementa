"""Bigger tools that a family may add: faces, speech, reading, film, repair, places in a house. None is inside. Each comes with one command, after a person's yes,
straight from its maker's own address, is checked by its checksum, and runs on this computer only.

Everything lands in one folder, "tools" beside mementa.py (or MEMENTA_TOOLS). Throw that folder away and they are gone."""
import hashlib, json, os, platform, shutil, subprocess, sys, time
from .store import Stop

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ZOO = 'https://media.githubusercontent.com/media/opencv/opencv_zoo/48b10fa505aeb51fbd127fc60a5c660040e823b7/models/'
SPEECH = 'https://huggingface.co/Systran/faster-whisper-small/resolve/536b0662742c02347bc0e980a01041f333bce120/'
# The upper ends are on purpose: a new main version of a part can break the others (PyAV 17 and later: see tests).
CV = ['numpy', 'opencv-python-headless>=5,<6']
TORCH = CV + ['torch>=2.4,<3', 'torchvision', 'spandrel>=0.4.1,<0.5']

PLACES = ['numpy', 'pillow', 'torch>=2.4,<3', 'kornia>=0.10,<0.11', 'pycolmap==4.2.1']

# (name of the file, where its maker keeps it, sha256, bytes)
YUNET = ('yunet.onnx', ZOO + 'face_detection_yunet/face_detection_yunet_2026may.onnx', 'ebafce4e3c118d6554634be5c27ab333b4c047a9a8c3faf1d7cf93101c22f0f0', 229738)
CATALOG = {
    'faces': dict(does='finds faces in photos and puts those that look alike together. It gives no names', packages=CV, needs='Python 3.9 or later', mb=155,
                  license='YuNet MIT, SFace Apache 2.0, OpenCV Apache 2.0', page='https://github.com/opencv/opencv_zoo',
                  know='SFace learned from collections of faces that were taken from the internet; one of them was withdrawn. Read docs/FACES.md first.',
                  models=[YUNET, ('sface.onnx', ZOO + 'face_recognition_sface/face_recognition_sface_2021dec.onnx', '0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79', 38696353)]),
    'speech': dict(does='writes down what is said in a recording or film, with the second of each line', packages=['faster-whisper>=1.1,<1.3', 'av>=12,<17'], needs='Python 3.9 or later; about 2 GB of free memory', mb=780,
                   license='faster-whisper MIT, Whisper MIT', page='https://github.com/SYSTRAN/faster-whisper',
                   know='It mishears names above all, and it can invent words in silence. A person has to listen once.',
                   models=[('speech/model.bin', SPEECH + 'model.bin', '3e305921506d8872816023e4c273e75d2419fb89b24da97b4fe7bce14170d671', 483546902),
                           ('speech/config.json', SPEECH + 'config.json', 'b55496ac7940a7ae47d2c01eab40edfd8701feec1229d9cce3b40014383fb828', 2370),
                           ('speech/tokenizer.json', SPEECH + 'tokenizer.json', 'fb7b63191e9bb045082c79fd742a3106a12c99513ab30df4a0d47fa6cb6fd0ab', 2203239),
                           ('speech/vocabulary.txt', SPEECH + 'vocabulary.txt', '34ce3fe1c5041027b3f8d42912270993f986dbc4bb34cf27f951e34a1e453913', 459861)]),
    'papers': dict(does='marks new photos that may be a paper or a card, and on a Mac those of a hospital or a bathroom, so that the person looks at them first', packages=CV, needs='Python 3.9 or later; the hospital and the bathroom: a Mac with swiftc', mb=125,
                   license='PP-OCRv3 Apache 2.0, OpenCV Apache 2.0; Apple Vision is part of macOS', page='https://github.com/opencv/opencv_zoo/tree/main/models/text_detection_ppocr',
                   know='It misses some and marks some for nothing. The person still looks at every new photo. Read docs/NEW.md first.',
                   models=[('text.onnx', ZOO + 'text_detection_ppocr/text_detection_en_ppocrv3_2023may.onnx', '03f550c6b406fda8bf54bd8327815f6c7e2edd98cea02348c93d879254366587', 2423490)]),
    'sexual': dict(does='marks new photos and films that may be sexual, so that the person looks at them first', packages=CV + ['onnxruntime>=1.19,<2'], needs='Python 3.11 or later', mb=230,
                   license='image-safety-classifier-s MIT, its base model SwiftFormer Apache 2.0, ONNX Runtime MIT, OpenCV Apache 2.0', page='https://huggingface.co/OwenElliott/image-safety-classifier-s',
                   know='It was made to find sexual pictures. It is not made to find a child in the bath or at the beach, and it can miss some. We could not test what it finds. Its maker says that it learned from about 320,000 pictures taken from the web. Read docs/NEW.md first.',
                   models=[('sexual.onnx', 'https://huggingface.co/OwenElliott/image-safety-classifier-s/resolve/68667681a0a99593d9d1abcc70d83b6a400e6406/onnx/image-safety-classifier-s.onnx', 'fef443ed68ae25ed693b6fef9e456071692ed3963cff4168acb39c3de6f017e7', 23701765)]),
    'reading': dict(does='reads typed letters, printed captions, and the date in the corner of a film', packages=[], needs='on a Mac Apple\'s own reader (made ready with swiftc); elsewhere Tesseract', mb=1,
                    license='Apple Vision is part of macOS; Tesseract Apache 2.0', page='https://github.com/tesseract-ocr/tesseract',
                    know='It is good with print and typewriters. Old handwriting mostly fails: docs/READING.md.', models=[]),
    'animals': dict(does='finds cats and dogs in photos and films, and notes objects such as a car or a boat. It gives no names', packages=[], needs='a Mac with swiftc, for Apple\'s own Vision. On another system it is left out, and a person marks the pictures', mb=1,
                    license='Apple Vision is part of macOS', page='https://developer.apple.com/documentation/vision', know='It knows only cats and dogs, no horse and no bird, and it takes a toy or a statue for an animal now and then. Nothing is loaded.', models=[]),
    'film': dict(does='splits a film into its scenes with a picture of each, and makes a copy that every browser plays', packages=['imageio-ffmpeg'], needs='nothing when ffmpeg is here already', mb=50,
                 license='ffmpeg LGPL or GPL', page='https://ffmpeg.org', know='The film itself stays as it is.', models=[]),
    'repair': dict(does='makes a repaired copy of a photo: turned, edges cut, faded color, dust and scratches, a little sharper', packages=CV, needs='Python 3.9 or later', mb=120,
                   license='OpenCV Apache 2.0', page='https://github.com/opencv/opencv', know='Plain arithmetic, no model: it adds nothing that was not in the picture, except where it fills a scratch.', models=[]),
    'scratches': dict(does='fills larger scratches, tears and stains from what is around them', packages=CV, needs='Python 3.9 or later; about 2 GB of free memory', mb=215,
                      license='LaMa Apache 2.0', page='https://github.com/advimman/lama', know='What it fills in is invented, also when it looks right.',
                      models=[('lama.onnx', ZOO + 'inpainting_lama/inpainting_lama_2025jan.onnx', '7df918ac3921d3daf0aae1d219776cf0dc4e4935f035af81841b40adcf74fdf2', 92591623)]),
    'portraits': dict(does='makes small or blurred faces clear by drawing them again', packages=TORCH, needs='Python 3.11 or later; about 3 GB of free memory', mb=1200,
                      license='GFPGAN Apache 2.0, with parts for non-commercial use only', page='https://github.com/TencentARC/GFPGAN',
                      know='The program draws a likely face. It may not look like the person, and the copy says so.',
                      models=[YUNET, ('gfpgan.pth', 'https://github.com/TencentARC/GFPGAN/releases/download/v1.3.4/GFPGANv1.4.pth', 'e2cd4703ab14f4d01fd1383a8a8b266f9a5833dacee8e6a79d3bf21a1b6be5ad', 348632874)]),
    'color': dict(does='adds color to a black and white photo', packages=TORCH + ['spandrel_extra_arches>=0.2,<0.3'], needs='Python 3.11 or later; about 3 GB of free memory', mb=1050,
                  license='DDColor Apache 2.0', page='https://github.com/piddnad/DDColor', know='Every color is a guess, and the copy says so.',
                  models=[('ddcolor.pth', 'https://huggingface.co/piddnad/DDColor-models/resolve/e9e7b527709c8aeb2f5e1bf701e72fd468a13baa/ddcolor_paper_tiny.pth', '81dd643904f4664c3718513e3320ae3db0c567f0d3e18398606659adee7bfc17', 220393145)]),
    'where': dict(does='works out where in a house each photo was taken, and draws a plan of the rooms. This extra is early', packages=PLACES, needs='Python 3.11 or later, and a Mac with an Apple chip (macOS 14 or later), or 64-bit Windows or Linux (there it takes several times the disk, for the parts of an NVIDIA card); about 4 GB of free memory', mb=900,
                  license='ALIKED BSD 3, LightGlue and Kornia Apache 2.0, PyTorch BSD 3; COLMAP (pycolmap) BSD 3, with GPL parts', page='https://github.com/colmap/colmap',
                  know='Early: tried only on made-up houses and on a Mac, not on a real house, Windows, or Linux. It needs many wide photos of the same rooms, best from different days. A dot can be wrong. Rooms that look alike get no dots. Read docs/WHERE.md first.',
                  models=[('where/aliked-n16.pth', 'https://github.com/Shiaoming/ALIKED/raw/683d7c65197395c0b3f01ebe76e1084a27e73a65/models/aliked-n16.pth', '5be8704840ed662d9d8c561bf7279c222092674e7eb05fd0feab94899e9d82f2', 2738091),
                          ('where/aliked-lightglue.pth', 'https://github.com/cvg/LightGlue/releases/download/v0.1_arxiv/aliked_lightglue.pth', 'd975e965b105311a6143194852297dff4f02aea5cc2e10cecfed966ca0e22503', 47632827)]),
}

NO_ANIMALS = 'Looking for cats and dogs works only on a Mac with Apple\'s command line tools; here a person marks the pictures on the page "Which pet is this?".'


def folder():
    return os.path.abspath(os.environ.get('MEMENTA_TOOLS') or ROOT + '/tools')


def note(name):
    """what is written down about a tool that is here, or None"""
    try:
        with open(f'{folder()}/{name}.json', encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def ready(name):
    if name == 'film' and shutil.which('ffmpeg'):
        return True
    if name == 'reading' and not note(name):
        return bool(shutil.which('tesseract'))
    return bool(note(name))


def program(name):
    """the path of ffmpeg, from this computer or from the tools folder"""
    return shutil.which(name) or (note('film') or {}).get(name)


def show():
    w = lambda n: f'{n} MB' if n < 1000 else f'{n / 1000:.1f} GB'
    out = []
    for n, t in CATALOG.items():
        out.append(f'{n:10} {"HERE" if ready(n) else "not here"}. It {t["does"]}.\n           About {w(t["mb"])}. License: {t["license"]}. Needs: {t["needs"]}.\n           {t["know"]}  {t["page"]}')
    return '\n'.join(out) + '\n\nThey run on this computer and send nothing. Add one after a person said yes:  mementa.py tools get faces --by "Rosa"\nSizes are for one tool alone; some share their parts. All of it goes into ' + folder()


def fetch(url, to, sha, size):
    """a file from its maker, kept only when it is exactly the one we know"""
    if os.path.exists(to) and digest(to) == sha:
        return
    os.makedirs(os.path.dirname(to), exist_ok=True)
    new = to + '.part'
    if shutil.which('curl'):
        r = subprocess.run(['curl', '-fL', '--retry', '2', '-sS', '-o', new, url], stdin=subprocess.DEVNULL)
        ok = r.returncode == 0
    else:
        import urllib.request
        try:
            with urllib.request.urlopen(url, timeout=60) as r, open(new, 'wb') as f:
                shutil.copyfileobj(r, f)
            ok = True
        except OSError:
            ok = False
    if not ok:
        raise Stop(f'This could not be loaded: {url}')
    if digest(new) != sha:
        os.remove(new)
        raise Stop(f'{url} is not the file that Mementa knows. It was thrown away and nothing was started.')
    os.replace(new, to)


def digest(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        while b := f.read(1 << 20):
            h.update(b)
    return h.hexdigest()


def pythons(least):
    """a Python for the tools: the makers of the packages are often a year behind the newest one"""
    for n in ('python3.13', 'python3.12', 'python3.14', 'python3.11', 'python3.10'):
        if int(n.split('.')[1]) >= least and shutil.which(n):
            return shutil.which(n)
    if sys.version_info >= (3, least):
        return sys.executable
    raise Stop(f'This tool needs Python 3.{least} or later. This computer has {platform.python_version()}. Get one at https://www.python.org/downloads/ and try again.')


def python():
    return folder() + ('/python/Scripts/python.exe' if os.name == 'nt' else '/python/bin/python')


def get(name, by, say=print):
    t = CATALOG[name]
    if not by:
        say(f'{name}: {t["does"]}.\nAbout {t["mb"]} MB, license: {t["license"]}, needs {t["needs"]}.\n{t["know"]}\nFrom: ' + ', '.join([m[1] for m in t['models']] + ['pypi.org: ' + ' '.join(t['packages'])] * bool(t['packages'])) + f'\nNothing was loaded. When the person says yes: mementa.py tools get {name} --by "Name"')
        return
    d = folder()
    os.makedirs(d, exist_ok=True)
    free = shutil.disk_usage(d).free / 1e6
    if free < t['mb'] * 2 + 1000:
        raise Stop(f'There are only {free / 1000:.1f} GB free on this disk.')
    more = {}
    if name == 'reading':
        more = reader(d, say)
    if name == 'animals':
        more = animals(d, say)
    if name == 'papers' and sys.platform == 'darwin' and shutil.which('swiftc'):
        more = animals(d, say)      # the same small program: it also says "hospital"
    packages = [] if name == 'film' and shutil.which('ffmpeg') else t['packages']
    if packages:
        torch = any(p.startswith(('torch', 'onnxruntime')) for p in packages)      # these need Python 3.11
        if not os.path.exists(python()) or torch and subprocess.run([python(), '-c', 'import sys; sys.exit(sys.version_info < (3, 11))']).returncode:
            subprocess.run([pythons(11 if torch else 9), '-m', 'venv', '--clear', d + '/python'], check=True, stdin=subprocess.DEVNULL)
            for n in CATALOG:      # the packages of the tools that were here have to come again
                if os.path.exists(f'{d}/{n}.json') and CATALOG[n]['packages']:
                    packages = packages + [p for p in CATALOG[n]['packages'] if p not in packages]
        say('Loading the parts from pypi.org ...')
        pip = [python(), '-m', 'pip', '--disable-pip-version-check', 'install', '-q', '--no-cache-dir']
        cpu = ['--extra-index-url', 'https://download.pytorch.org/whl/cpu'] if any(p.startswith('torch') for p in packages) and sys.platform == 'linux' else []      # without the big parts for graphics cards
        if subprocess.run(pip + ['--upgrade', 'pip'], stdin=subprocess.DEVNULL).returncode or subprocess.run(pip + ['--only-binary', ':all:', *cpu, *packages], stdin=subprocess.DEVNULL).returncode:
            raise Stop('The parts could not be loaded. The lines above say why. Often a Python 3.12 or 3.13 beside this one helps: https://www.python.org/downloads/')
    if name == 'film' and packages:
        more = dict(ffmpeg=subprocess.run([python(), '-c', 'import imageio_ffmpeg as f; print(f.get_ffmpeg_exe())'], capture_output=True, text=True, check=True).stdout.strip())
    for file, url, sha, size in t['models']:
        say(f'Loading {url.rsplit("/", 1)[1]} ({max(1, size // 1000000)} MB) ...')
        fetch(url, f'{d}/models/{file}', sha, size)
    with open(f'{d}/{name}.json', 'w', encoding='utf-8') as f:
        json.dump(dict(by=by, at=time.strftime('%Y-%m-%d'), license=t['license'], **more), f)
    say(f'{name} is here. {by} said yes.')


def animals(d, say):
    if sys.platform != 'darwin' or not shutil.which('swiftc'):
        raise Stop(NO_ANIMALS)
    say("Making Apple's Vision ready ...")
    if subprocess.run(['swiftc', '-O', ROOT + '/helpers/animals.swift', '-o', d + '/find-animals'], stdin=subprocess.DEVNULL).returncode:
        raise Stop("Apple's Vision could not be made ready. The lines above say why.")
    return dict(vision=d + '/find-animals')


def reader(d, say):
    if sys.platform == 'darwin' and shutil.which('swiftc'):
        say("Making Apple's reader ready ...")
        if subprocess.run(['swiftc', '-O', ROOT + '/helpers/read.swift', '-o', d + '/read-text'], stdin=subprocess.DEVNULL).returncode == 0:
            return dict(vision=d + '/read-text')
    if shutil.which('tesseract'):
        return {}
    for c in (['brew', 'install', 'tesseract'], ['winget', 'install', '-e', '--id', 'UB-Mannheim.TesseractOCR']):
        if shutil.which(c[0]):
            subprocess.run(c, stdin=subprocess.DEVNULL)
            if shutil.which('tesseract'):
                return {}
    raise Stop('Tesseract is not here. On Ubuntu or Debian: sudo apt install tesseract-ocr. Elsewhere: https://tesseract-ocr.github.io/tessdoc/Installation.html')


def need(name):
    if not ready(name):
        raise Stop(f'The tool "{name}" is not here yet. Ask the person, then: mementa.py tools get {name} --by "Name"')


def helper(name, script, job, line=None):
    """one of helpers/ with the Python of the tools: a job as JSON in, lines of JSON out. It runs without the internet."""
    need(name)
    job = dict(job, models=folder() + '/models')
    env = {**os.environ, 'OMP_NUM_THREADS': '4', 'HF_HUB_OFFLINE': '1', 'OPENCV_LOG_LEVEL': 'ERROR', 'CT2_VERBOSE': '-1', 'PYTHONDONTWRITEBYTECODE': '1'}
    p = subprocess.Popen([python(), '-I', f'{ROOT}/helpers/{script}'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding='utf-8', env=env)
    p.stdin.write(json.dumps(job))
    p.stdin.close()
    out = []
    for l in p.stdout:
        if l.startswith('{'):
            out.append(json.loads(l))
            if line:
                line(out[-1])
    if p.wait():
        raise Stop(f'The tool "{name}" stopped with an error. The lines above say why. Nothing was written.')
    return out
