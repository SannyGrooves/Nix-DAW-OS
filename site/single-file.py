#!/usr/bin/env python3
"""Put index.html, its pictures and its font into one file: daw-os-marketing.html."""
import base64
import mimetypes
import re
from pathlib import Path

here = Path(__file__).parent
mimetypes.add_type("font/woff2", ".woff2")
mimetypes.add_type("image/webp", ".webp")


def inline(match):
    data = (here / match[0]).read_bytes()
    return f"data:{mimetypes.guess_type(match[0])[0]};base64,{base64.b64encode(data).decode()}"


page = (here / "index.html").read_text()
(here / "daw-os-marketing.html").write_text(re.sub(r"(?:img|fonts)/[\w.-]+(?=\")", inline, page))
