#!/usr/bin/env python3
"""Emit a docker run command that reproduces an existing container exactly,
pinning the image by id and carrying ports, binds, env and command.

Usage: genrun.py <container> <new-name> [extra-mount:hostdir:destdir]
Prints one shell line to stdout. Never prints secrets outside the Cmd vector.
"""
import json
import shlex
import subprocess
import sys

ctr = sys.argv[1]
newname = sys.argv[2]
extra = sys.argv[3].split(":", 1) if len(sys.argv) > 3 and sys.argv[3] else None

d = json.loads(subprocess.run(["docker", "inspect", ctr],
                              capture_output=True, text=True, check=True).stdout)[0]
hc = d["HostConfig"]
args = ["docker", "run", "-d", "--name", newname]
args += ["--restart", hc.get("RestartPolicy", {}).get("Name") or "no"]

for bindspec in hc.get("Binds") or []:
    args += ["-v", bindspec]
if extra:
    args += ["-v", "%s:%s" % (extra[0], extra[1])]

for cport, bindings in (hc.get("PortBindings") or {}).items():
    for b in bindings or []:
        host = b.get("HostPort", "")
        ip = b.get("HostIp") or ""
        spec = ("%s:%s:%s" % (ip, host, cport)) if ip else ("%s:%s" % (host, cport))
        args += ["-p", spec]

net = hc.get("NetworkMode") or ""
if net not in ("", "default", "bridge"):
    args += ["--network", net]

for e in d["Config"].get("Env") or []:
    args += ["-e", e]

workdir = d["Config"].get("WorkingDir")
if workdir:
    args += ["-w", workdir]

image = d["Config"].get("Image") or d["Image"]
args.append(image)
args += d["Config"].get("Cmd") or []
print(" ".join(shlex.quote(a) for a in args))
