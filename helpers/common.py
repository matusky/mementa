"""For the helpers: they get a job as JSON and work without the internet. They run with the Python in the folder tools, not with yours."""
import json, os, socket, sys


def no_internet(*a, **k):
    raise OSError('Mementa keeps its tools off the internet')


socket.socket.connect = socket.socket.connect_ex = socket.create_connection = socket.getaddrinfo = no_internet


def job():
    return json.loads(sys.stdin.buffer.read().decode('utf-8'))


def tell(**k):
    print(json.dumps(k, ensure_ascii=False), flush=True)


def picture(path):
    """a picture the way up a person sees it. Also from a path that is not plain English, on Windows too."""
    import cv2, numpy as np
    try:
        return cv2.imdecode(np.fromfile(path, np.uint8), cv2.IMREAD_COLOR)
    except (OSError, cv2.error):
        return None
