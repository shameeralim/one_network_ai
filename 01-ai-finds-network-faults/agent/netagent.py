#!/usr/bin/env python3
"""A read-only troubleshooting agent: a local model (Qwen 4 on MLX) that can only run 'show' commands.

  python netagent.py [--model <path or HF repo>] --problem "client 10.1.1.10 cannot reach server 10.2.2.10"
                     [--max-steps 25] [--log results/run.json] [--think]

Every command the model asks for is printed with its output, exactly as the router returned it."""
import argparse, json, os, re, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEVICES = ["r1", "r2", "c1", "c2", "r3", "r4"]
TOOLS = [{"type": "function", "function": {
    "name": "run_show_command",
    "description": "Run one read-only show command on one router and return the output. Only commands that start with 'show' are allowed.",
    "parameters": {"type": "object", "properties": {
        "device": {"type": "string", "enum": DEVICES, "description": "router name"},
        "command": {"type": "string", "description": "a show command, for example 'show ip ospf neighbor'"}},
        "required": ["device", "command"]}}}]

def run_show(device, command):
    """The only door into the network. Read-only by construction: 'show' commands only, no shell."""
    command = " ".join(command.split())
    if device not in DEVICES: return f"% Unknown device '{device}'. Devices: {', '.join(DEVICES)}"
    if not re.fullmatch(r"show [\w .:/|\-]+", command): return "% Refused: only single 'show' commands are allowed."
    try:
        r = subprocess.run(["docker", "exec", f"clab-netfaults-{device}", "vtysh", "-c", command], capture_output=True, text=True, timeout=30)
    except subprocess.TimeoutExpired:
        return "% Timed out after 30 seconds."
    out = (r.stdout + r.stderr).strip() or "(no output)"
    return out if len(out) < 6000 else out[:6000] + "\n... (output truncated)"

def parse_calls(text):
    calls = []
    for name, body in re.findall(r"<function=(\w+)>(.*?)</function>", text, re.S):
        calls.append({"name": name, "arguments": {k: v.strip() for k, v in re.findall(r"<parameter=(\w+)>\s*(.*?)\s*</parameter>", body, re.S)}})
    return calls

C = {"dim": "\033[2m", "cyan": "\033[36m", "green": "\033[32m", "yellow": "\033[33m", "bold": "\033[1m", "off": "\033[0m"}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default=os.environ.get("NETAGENT_MODEL", "lmstudio-community/Qwen4-35B-A3B-MLX-4bit")); ap.add_argument("--problem", required=True)
    ap.add_argument("--max-steps", type=int, default=25); ap.add_argument("--log"); ap.add_argument("--think", action="store_true")
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    import mlx.core as mx
    from mlx_vlm import load
    from mlx_vlm.generate import stream_generate
    mx.random.seed(a.seed)
    model, processor = load(a.model)
    tok = getattr(processor, "tokenizer", processor)
    system = (HERE.parent / "prompts/system.md").read_text() + "\n" + (HERE.parent / "prompts/network.md").read_text()
    msgs = [{"role": "system", "content": system}, {"role": "user", "content": f"Problem reported: {a.problem}. Find the root cause."}]
    log = {"problem": a.problem, "model": a.model, "think": a.think, "seed": a.seed, "steps": [], "commands": 0}
    t0 = time.time()
    print(f"{C['bold']}Problem:{C['off']} {a.problem}\n")
    for step in range(a.max_steps):
        prompt = tok.apply_chat_template(msgs, tools=TOOLS, add_generation_prompt=True, tokenize=False, enable_thinking=a.think)
        text = ""
        for r in stream_generate(model, processor, prompt, max_tokens=3000 if a.think else 800, temperature=0.6 if a.think else 0.3,
                                 top_p=0.95, top_k=20, enable_thinking=a.think):
            text += r.text
        thought = ""
        if "</think>" in text: thought, text = text.split("</think>", 1)
        calls = parse_calls(text)
        said = re.sub(r"<tool_call>.*?</tool_call>", "", text, flags=re.S).strip()
        if said and calls: print(f"{C['dim']}{said}{C['off']}")
        entry = {"t": round(time.time() - t0, 1), "said": said, "thought": thought.replace("<think>", "").strip(), "calls": []}
        if not calls:
            print(f"\n{C['green']}{said}{C['off']}")
            log["answer"] = said; log["steps"].append(entry); break
        msgs.append({"role": "assistant", "content": said, "tool_calls": [{"type": "function", "function": c} for c in calls]})
        for c in calls:
            d, cmd = c["arguments"].get("device", "?"), c["arguments"].get("command", "")
            out = run_show(d, cmd); log["commands"] += 1
            print(f"{C['cyan']}{d}# {cmd}{C['off']}\n{out}\n")
            entry["calls"].append({"device": d, "command": cmd, "output": out})
            msgs.append({"role": "tool", "content": out})
        log["steps"].append(entry)
    else:
        print(f"{C['yellow']}Stopped after {a.max_steps} steps without an answer.{C['off']}")
    log["seconds"] = round(time.time() - t0, 1)
    print(f"{C['dim']}{log['commands']} commands, {log['seconds']} s{C['off']}")
    if a.log: Path(a.log).write_text(json.dumps(log, indent=1))

if __name__ == "__main__": main()
