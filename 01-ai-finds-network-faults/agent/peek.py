#!/usr/bin/env python3
"""Shows what the model really sees and writes on the first step of a run, without touching the lab.

  python agent/peek.py prompt      # the full text the model receives: prompts, tool description, problem
  python agent/peek.py reply       # loads the model and prints its raw first reply, tool call and all

The agent (netagent.py) does exactly this, then runs the tool call and goes round again."""
import os, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from netagent import HERE, TOOLS, parse_calls

MODEL = os.environ.get("NETAGENT_MODEL", "lmstudio-community/Qwen4-35B-A3B-MLX-4bit")
PROBLEM = "client 10.1.1.10 cannot reach server 10.2.2.10"

def first_messages():
    system = (HERE.parent / "prompts/system.md").read_text() + "\n" + (HERE.parent / "prompts/network.md").read_text()
    return [{"role": "system", "content": system}, {"role": "user", "content": f"Problem reported: {PROBLEM}. Find the root cause."}]

def main():
    what = sys.argv[1] if len(sys.argv) > 1 else "prompt"
    import mlx.core as mx
    from mlx_vlm import load
    from mlx_vlm.generate import stream_generate
    if what == "prompt":
        from transformers import AutoTokenizer
        tok = AutoTokenizer.from_pretrained(MODEL)            # only the tokenizer and its chat template, not the weights
        print(tok.apply_chat_template(first_messages(), tools=TOOLS, add_generation_prompt=True, tokenize=False, enable_thinking=False))
        return
    mx.random.seed(1)
    model, processor = load(MODEL)
    tok = getattr(processor, "tokenizer", processor)
    prompt = tok.apply_chat_template(first_messages(), tools=TOOLS, add_generation_prompt=True, tokenize=False, enable_thinking=False)
    text = "".join(r.text for r in stream_generate(model, processor, prompt, max_tokens=800, temperature=0.3, top_p=0.95, top_k=20, enable_thinking=False))
    print("----- raw reply -----")
    print(text)
    print("----- what parse_calls() pulls out of it -----")
    print(parse_calls(text))

if __name__ == "__main__": main()
