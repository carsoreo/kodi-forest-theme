"""Writes made_for.json: which files of Fen Light this was made for, each as a checksum of what it says. Needs an untouched copy of the add-on:
    python known.py <folder of plugin.video.fenlight>"""
import json, pathlib, re, sys

import look

root = pathlib.Path(sys.argv[1]); version = re.search(r'<addon\b[^>]*?\sversion="([^"]+)"', (root / "addon.xml").read_text("utf-8"))[1]
files = {rel: look.digest((root / rel).read_bytes()) for rel in sorted({rel for edits in look.PARTS.values() for rel in edits})}
pathlib.Path(__file__).with_name("made_for.json").write_bytes((json.dumps({"version": version, "files": files}, indent=1) + "\n").encode())
