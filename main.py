"""Entrypoint for the Astral Age Sprint entry (program/v1).

Copies keyframes.jpg (the sheet of 8 stills of video.mp4) to
/output/entry.png and prints that path. Standard library only.
"""

import os
import shutil

out = os.path.join(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"), "entry.png")
shutil.copyfile(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "keyframes.jpg"),
    out,
)
print(out)
