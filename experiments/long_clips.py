"""Render continuous 30 Hz synthetic motion for long-duration load and timing checks."""
from pathlib import Path
import subprocess

import cv2
import numpy as np

from physiq.synthetic import reference

FOLDER = Path('artifacts/engine-v3/clips')


def generate(durations=(20, 30), folder=FOLDER):
    encoder = next(Path('frontend/test-results/codecs/tools').rglob('ffmpeg*.exe'), 'ffmpeg')
    angles = reference('ideal', np.arange(900)/30, 10., 0., .85)
    for seconds in durations:
        args = [encoder, '-nostdin', '-loglevel', 'error', '-n', '-f', 'rawvideo', '-pix_fmt', 'bgr24',
                '-s', '720x1280', '-r', '30', '-i', '-', '-an', '-c:v', 'libx264', '-preset', 'veryfast',
                '-threads', '2', '-pix_fmt', 'yuv420p', '-crf', '19', folder / f'p{seconds}.mp4']
        with subprocess.Popen(args, stdin=subprocess.PIPE) as proc:
            for angle in angles[:seconds*30]:
                image = np.full((1280, 720, 3), 208, np.uint8)
                for y in range(100, 1280, 260):
                    for x in (50, 668):
                        cv2.rectangle(image, (x,y), (x+14,y+14), (158,)*3, -1)
                center = (round(361+364*np.sin(angle)), round(449+364*np.cos(angle)))
                cv2.line(image, (361,449), center, (135,)*3, 2, cv2.LINE_AA)
                cv2.circle(image, center, 23, (46, 53, 107), -1, cv2.LINE_AA)
                proc.stdin.write(image.tobytes())
        if proc.returncode:
            raise RuntimeError("Use a fresh directory for synthetic fixtures")


if __name__ == '__main__':
    generate()
