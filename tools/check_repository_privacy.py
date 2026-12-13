"""Scan reachable Git blobs, project fixtures and local project logs. Never print matched values."""
from collections import Counter
from pathlib import Path
import os
import re
import subprocess
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]
MARKERS = {
    "private-key": re.compile(rb"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----"),
    "provider-key": re.compile(rb"(?:gh[pousr]_[A-Za-z0-9]{36,}|AKIA[A-Z0-9]{16}|sk-live-[A-Za-z0-9]{20,})"),
    "credential-url": re.compile(rb"postgres(?:ql)?://[^\s:/@]+:[^\s/@]{6,}@"),
}


def main():
    secrets = set()
    for file in ROOT.glob(".env*"):
        if file.name != ".env.example":
            for key, value in dotenv_values(file, interpolate=False).items():
                if value and len(value)>=8 and any(word in key.upper() for word in ("PASSWORD","SECRET","TOKEN","PRIVATE_KEY")):
                    secrets.add(value.encode())
    hits = Counter()
    def check(data):
        for name, pattern in MARKERS.items():
            if pattern.search(data): hits[name]+=1
        if any(secret in data for secret in secrets):
            hits["local-secret"]+=1
    entries=subprocess.check_output(["git","rev-list","--objects","--all"],cwd=ROOT).splitlines()
    objects={line.partition(b" ")[0] for line in entries}
    index=subprocess.check_output(["git","ls-files","--stage","-z"],cwd=ROOT)
    objects.update(record.split(b" ",2)[1] for record in index.split(b"\0") if record)
    count=0
    with subprocess.Popen(["git","cat-file","--batch"],cwd=ROOT,stdin=subprocess.PIPE,stdout=subprocess.PIPE) as git:
        for oid in objects:
            git.stdin.write(oid+b"\n");git.stdin.flush()
            _,kind,size=git.stdout.readline().split()
            data=git.stdout.read(int(size))
            assert git.stdout.read(1)==b"\n"
            if kind==b"blob":
                count+=1
                check(data)
        git.stdin.close()
    application=Path(os.environ["LOCALAPPDATA"])/"StudioManagementPlatform"
    logs = set(application.glob("**/*.log")) | set(ROOT.glob("*.log"))
    for log in logs:
        with log.open("rb") as f:
            for line in f: check(line)
    print("history/index blobs",count,"project logs",len(logs),"candidate counts",dict(hits))
    if hits: raise SystemExit(1)


if __name__=="__main__":
    main()
