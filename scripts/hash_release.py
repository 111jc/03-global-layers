"""Write checksums for the staged/tracked release, excluding the checksum file itself."""
import hashlib
import subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
target=ROOT/"evidence/SHA256SUMS"
files=subprocess.check_output(["git","ls-files","-z"],cwd=ROOT).decode().split("\0")
lines=[]
for name in sorted(f for f in files if f):
    path=ROOT/name
    if path==target:
        continue
    with path.open("rb") as stream:
        digest=hashlib.file_digest(stream,"sha256").hexdigest()
    lines.append(digest+"  "+name)
target.write_text("\n".join(lines)+"\n",encoding="utf-8",newline="\n")
print(f"Hashed {len(lines)} released files.")
