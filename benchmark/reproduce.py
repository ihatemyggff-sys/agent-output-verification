#!/usr/bin/env python3
"""Prepare a pinned public base and apply a recorded candidate patch. Does not run candidate code."""
import argparse, hashlib, json, pathlib, subprocess, tarfile, urllib.request
from pathlib import Path, PurePosixPath
HERE=Path(__file__).resolve().parent
p=argparse.ArgumentParser();p.add_argument('pair',choices='ABC');p.add_argument('arm',choices=('baseline','harness'));p.add_argument('--output',required=True,type=Path);p.add_argument('--archive',type=Path);a=p.parse_args()
m=json.loads((HERE/'RESULTS.json').read_text());r=next(x for x in m['runs'] if x['pair']==a.pair and x['arm']==a.arm);t=next(x for x in m['tasks'] if x['pr']==r['pr']);cal=next(x for x in m['calibration'] if x['task']==r['pr'] and x['role']=='base'); rev=t['base']; out=a.output.resolve();out.mkdir(parents=True,exist_ok=False)
archive=a.archive
if archive is None:
 import tempfile
 fd,name=tempfile.mkstemp(suffix='.tar.gz');import os;os.close(fd);archive=Path(name)
 with urllib.request.urlopen('https://codeload.github.com/pypa/packaging/tar.gz/'+rev,timeout=30) as response, archive.open('wb') as stream:
  import shutil;shutil.copyfileobj(response,stream)
if hashlib.sha256(archive.read_bytes()).hexdigest()!=cal['archive_sha256']:raise SystemExit('Pinned archive hash mismatch; stop.')
with tarfile.open(archive) as tf:
 for member in tf:
  path=PurePosixPath(member.name)
  if path.parts[0]!='packaging-'+rev or '..' in path.parts or not (member.isfile() or member.isdir()):raise SystemExit('Unsafe archive member')
  if not member.isfile():continue
  remaining=path.parts[1:]
  if remaining[0]!='src' and remaining not in {('LICENSE',),('LICENSE.APACHE',),('LICENSE.BSD',),('pyproject.toml',)}:continue
  target=out.joinpath(*remaining);target.parent.mkdir(parents=True,exist_ok=True)
  with target.open('xb') as stream:stream.write(tf.extractfile(member).read())
patch=HERE/'patches'/r['candidate_patch'];assert hashlib.sha256(patch.read_bytes()).hexdigest()==r['patch_sha256']
subprocess.run(['git','apply','--check',str(patch)],cwd=out,check=True)
subprocess.run(['git','apply',str(patch)],cwd=out,check=True)
print('Prepared',a.pair,a.arm,'PR',r['pr'],'at',out,'expected protected evaluator',r['test'])
