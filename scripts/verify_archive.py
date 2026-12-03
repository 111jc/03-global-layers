"""Verify every file in a downloaded GitHub/Zenodo source ZIP against a reviewed Git commit."""
import argparse
import hashlib
import json
import subprocess
import zipfile
from pathlib import Path, PurePosixPath

ROOT=Path(__file__).resolve().parents[1]
MANIFEST="evidence/SHA256SUMS"


def git(*args):
    return subprocess.check_output(["git","-C",str(ROOT),*args])


def check(archive,commit):
    head=git("rev-parse",commit+"^{commit}").decode().strip()
    paths={s.decode() for s in git("ls-tree","-r","--name-only","-z",head).split(b"\0") if s}
    manifest=git("show",head+":"+MANIFEST)
    expected={}
    for line in manifest.decode().splitlines():
        digest,name=line.split("  ",1)
        if name in expected:
            raise ValueError("Duplicate expected member: "+name)
        expected[name]=digest
    expected[MANIFEST]=hashlib.sha256(manifest).hexdigest()
    if set(expected)!=paths:
        raise ValueError("Manifest coverage differs from reviewed Git tree")
    with zipfile.ZipFile(archive) as z:
        members=[f for f in z.infolist() if not f.is_dir()]
        marker=[f.filename[:-len(MANIFEST)] for f in members if f.filename==MANIFEST or f.filename.endswith("/"+MANIFEST)]
        if len(marker)!=1:
            raise ValueError("Expected one release manifest")
        prefix=marker[0]
        seen={}
        for f in members:
            if not f.filename.startswith(prefix):
                raise ValueError("Unexpected outer archive member: "+f.filename)
            name=f.filename[len(prefix):]
            path=PurePosixPath(name)
            if name in seen or name not in expected or path.is_absolute() or ".." in path.parts or "\\" in name:
                raise ValueError("Unrecognized member: "+name)
            with z.open(f) as stream:
                digest=hashlib.file_digest(stream,"sha256").hexdigest()
            if digest!=expected[name]:
                raise ValueError("SHA-256 mismatch: "+name)
            seen[name]=digest
        if set(seen)!=paths:
            raise ValueError("Missing members: "+str(sorted(paths-set(seen))))
    with archive.open("rb") as stream:
        zipsha=hashlib.file_digest(stream,"sha256").hexdigest()
    return dict(commit=head,archive_sha256=zipsha,files=len(seen),bytes=archive.stat().st_size,
                manifest_sha256=expected[MANIFEST],member_sha256=dict(sorted(seen.items())))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",type=Path)
    p.add_argument("commit")
    p.add_argument("--json",type=Path)
    a=p.parse_args()
    result=check(a.archive,a.commit)
    if a.json:
        a.json.parent.mkdir(parents=True,exist_ok=True)
        a.json.write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8",newline="\n")
    print(f"Verified all {result['files']} files at {result['commit']}; ZIP SHA-256 {result['archive_sha256']}")
