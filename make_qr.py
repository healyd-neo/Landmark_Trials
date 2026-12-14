#!/usr/bin/env python3
"""Regenerate the QR code in qr/ from the site address in data/trials.json.

Needs the segno package once:  python3 -m pip install segno
Then:                         python3 tools/make_qr.py
"""
import json
import os

import segno

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
url = json.load(open(os.path.join(ROOT, "data", "trials.json"), encoding="utf-8"))["site"]["baseUrl"]
qr = segno.make(url, error="m")
os.makedirs(os.path.join(ROOT, "qr"), exist_ok=True)
qr.save(os.path.join(ROOT, "qr", "qr-code.svg"), scale=10, border=2, dark="#0f1117", light="#ffffff")
qr.save(os.path.join(ROOT, "qr", "qr-code.png"), scale=24, border=2, dark="#0f1117", light="#ffffff")
print("QR code written for", url)
