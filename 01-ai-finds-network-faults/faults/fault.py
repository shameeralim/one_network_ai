#!/usr/bin/env python3
"""Inject or restore one fault in the netfaults lab, or check the client-to-server path.
   ./faults/fault.py inject 3 | restore 3 | check"""
import json, subprocess, sys, time
from pathlib import Path
F = {f["id"]: f for f in json.load(open(Path(__file__).with_name("faults.json")))["faults"]}
def node(n): return f"clab-netfaults-{n}"
def do(step):
    dev, how, *cmds = step
    if how == "sh": args = ["sh", "-c", cmds[0]]
    elif how == "vtysh": args = ["vtysh", "-c", cmds[0]]
    else: args = ["vtysh", "-c", "configure terminal"] + sum([["-c", c] for c in cmds], [])
    subprocess.run(["docker", "exec", node(dev)] + args, check=True, capture_output=True)
def ping():
    return subprocess.run(["docker", "exec", node("client"), "ping", "-c", "2", "-W", "1", "10.2.2.10"], capture_output=True).returncode == 0
cmd = sys.argv[1]
if cmd == "check":
    print("client -> server:", "OK" if ping() else "FAIL"); sys.exit()
f = F[int(sys.argv[2])]
for s in f[cmd]: do(s)
want = cmd == "restore"
t = time.time()
while ping() != want and time.time() - t < 90: time.sleep(2)
print(f"{cmd} fault {f['id']} ({f['name']}): client -> server {'OK' if ping() else 'FAIL'} after {time.time() - t:.0f}s")
