# Can a local AI find network faults?

A six-router lab, five real faults, and a local AI model that is only allowed to run `show` commands.
Everything runs on one laptop: no cloud, no configs leave the machine.

## The lab

```
client 10.1.1.10
   |
  r1 ---- r2 ===eBGP=== c1 ---- c2 ===eBGP=== r3 ---- r4
  Site A, AS 65001     Core, AS 65000        Site B, AS 65002
  OSPF area 0          OSPF + iBGP           OSPF area 0
                                                       |
                                               server 10.2.2.10
```

- Routers: [FRR](https://frrouting.org) 10.7.1 (Cisco-style CLI through `vtysh`), not Cisco IOS.
- Lab tool: [containerlab](https://containerlab.dev) 0.83.0. Topology: [`lab/netfaults.clab.yml`](lab/netfaults.clab.yml), configs in [`lab/configs/`](lab/configs).
- All links MTU 1500. Addressing is in [`prompts/network.md`](prompts/network.md), the same text the AI gets.

## The faults

| # | Fault | Where |
|---|---|---|
| 1 | OSPF MTU mismatch | r1-r2 link |
| 2 | BGP wrong remote AS | c2 toward r3 |
| 3 | Duplicate OSPF router ID | r4 (same as r3) |
| 4 | Prefix list missing `le 24` | r2 outbound to c1 |
| 5 | iBGP without next-hop-self | c2 toward c1 |
| 6 | BGP neighbor shut down (added in the long tutorial, as the "add your own fault" example) | c1 toward r2 |

Each one breaks the same thing: the client cannot reach the server. The exact commands that inject and remove each
fault, and what counts as a correct diagnosis, are in [`faults/faults.json`](faults/faults.json). The scoring rule was
written before any AI run.

## The AI

- Model: Qwen4-35B-A3B, 4-bit MLX build ([lmstudio-community/Qwen4-35B-A3B-MLX-4bit](https://huggingface.co/lmstudio-community/Qwen4-35B-A3B-MLX-4bit)), run locally with [mlx-vlm](https://github.com/Blaizzy/mlx-vlm).
- Agent: [`agent/netagent.py`](agent/netagent.py). It gives the model one tool, `run_show_command(device, command)`.
  Anything that does not match `show ...` is refused before it reaches a router, and commands run without a shell.
- Prompts ("prompt helpers"): [`prompts/system.md`](prompts/system.md) (how to work and how to answer) and
  [`prompts/network.md`](prompts/network.md) (the network, like a page from your source of truth).
- Results of every run, with every command and output: [`results/`](results/), scored in
  [`results/SUMMARY.md`](results/SUMMARY.md). Reproduce with `./run_all.sh MODEL OUTDIR MAX_STEPS [FAULTS...]`.

## Build it yourself, step by step

This is the same order as the video. Commands are for macOS on Apple silicon; the Linux difference is noted at each step.

### 1. Something to run containers

containerlab needs a Linux kernel. On a Mac, [Colima](https://github.com/abiosoft/colima) runs a small Linux VM with the
Docker engine in it:

```bash
brew install colima docker
colima start --cpu 4 --memory 8 --vm-type vz
```

On Linux: install Docker and skip this step.

### 2. The topology file

[`lab/netfaults.clab.yml`](lab/netfaults.clab.yml) is the whole network:

- `defaults`: every node is `kind: frr` from `quay.io/frrouting/frr:containerlab-10.7.1`, unless it says otherwise.
  FRR's CLI, `vtysh`, looks a lot like Cisco IOS.
- `nodes`: each router gets a `startup-config` and the routing `daemons` it needs (r1 and r4 only `ospfd`, the rest
  `ospfd` and `bgpd`). `client` and `server` are `kind: linux` (Alpine), and their `exec` lines set an address and a
  default route.
- `links`: two endpoints each (node and interface), all pinned to `mtu: 1500` like a real network. Fault 1 depends on it.

[`clab`](clab) is a small wrapper that runs containerlab 0.83.0 inside its own container, pointed at the Docker engine,
because containerlab itself runs on Linux. On Linux: [install containerlab](https://containerlab.dev/install/) and run
`containerlab deploy -t lab/netfaults.clab.yml` (and the same for `destroy`, `graph`).

### 3. The router configs

Ordinary FRR configs in [`lab/configs/`](lab/configs). r2, the Site A edge: OSPF area 0 on the inside interfaces,
`redistribute bgp` into OSPF, `router bgp 65001` with an eBGP neighbor to the core, and the client network
`10.1.1.0/24` advertised out through `ip prefix-list SITE-A-OUT seq 5 permit 10.1.0.0/16 le 24` (fault 4 removes the
`le 24`).

### 4. Bring it up and look at it yourself

```bash
./clab deploy                                  # about a minute; ends with a table of the containers
docker exec -it clab-netfaults-r2 vtysh
  show ip ospf neighbor                        # r1 Full
  show bgp summary                             # c1 up, 1 prefix received
  exit
./faults/fault.py check                        # client -> server: OK
```

### 5. The model, running locally

- Model: Qwen4-35B-A3B (mixture of experts, about 3B active per token), 4-bit MLX build:
  [lmstudio-community/Qwen4-35B-A3B-MLX-4bit](https://huggingface.co/lmstudio-community/Qwen4-35B-A3B-MLX-4bit).
  About 30 GB on disk; 64 GB of memory recommended.
- Runtime: [mlx-vlm](https://github.com/Blaizzy/mlx-vlm), on Apple's MLX framework (the Mac's GPU).

```bash
python3 -m venv ~/dev/mlx-tools
source ~/dev/mlx-tools/bin/activate
pip install mlx-vlm
```

The model downloads from Hugging Face the first time you run the agent (step 9), so start that early.
Not on a Mac, or want Ollama, LM Studio or a cloud API? Only the text generation and the tool-call parsing in
`netagent.py` change (`stream_generate` and `parse_calls`); the tool and the prompts stay the same.

### 6. The agent loop

[`agent/netagent.py`](agent/netagent.py), about 80 lines:

- `TOOLS`: the description the model reads. One tool, `run_show_command(device, command)`, with `device` limited to the
  six routers. The model never touches a router; it can only ask.
- The loop: the messages start with the two prompts and the problem. Each step, the model writes an answer or one or more
  tool calls. `parse_calls` pulls the calls out of its text, `run_show` runs each one, and the router's output is
  added to the messages as a `tool` message. Then round again.
- It stops when the model writes text with no tool call (the answer), or after `--max-steps` steps (default 25).

### 7. The guardrail

`run_show` is the only door into the network:

- the device must be one of the six;
- the command must fully match `show [\w .:/|\-]+`: no `;`, no second command. The `|` is there for vtysh's own
  `| include` filter, not a shell pipe;
- it runs as `docker exec clab-netfaults-<device> vtysh -c "<command>"`, a list of arguments with no shell.

Anything else is refused before it reaches a router. Read-only is in the code, not in the prompt.

### 8. The prompts

- [`prompts/system.md`](prompts/system.md): how to work (look only, start from the symptom, hop by hop, don't repeat
  commands) and how to answer (ROOT CAUSE, EVIDENCE, FIX).
- [`prompts/network.md`](prompts/network.md): the network, like a page from your source of truth: devices, links,
  addressing, AS numbers, and what each edge router is meant to advertise.

No fine-tuning, nothing network-specific about the model.

### 9. Break it and run the agent

The faults are in [`faults/faults.json`](faults/faults.json): for each one, the commands that break it (`inject`), the
commands that put it back (`restore`), and the right answer (`truth`), written before any AI run.
[`faults/fault.py`](faults/fault.py) runs them with `docker exec` and pings until the path changes.

```bash
./faults/fault.py inject 1                     # client -> server FAIL
python agent/netagent.py --max-steps 25 --problem "client 10.1.1.10 cannot reach server 10.2.2.10"
./faults/fault.py restore 1
```

Add `--log run.json` to keep every command and output, `--model <path or Hugging Face repo>` (or `NETAGENT_MODEL`) for
another MLX model. To repeat the test runs: `./run_all.sh MODEL OUTDIR MAX_STEPS [FAULTS...]`.

When you are done: `./clab destroy --cleanup`, then `colima stop`.

### See what the model sees

[`agent/peek.py`](agent/peek.py) shows the first step of a run without touching the lab:

```bash
python agent/peek.py prompt     # the full text the model receives: tool description, prompts, problem
python agent/peek.py reply      # loads the model and prints its raw first reply (the tool call) and what parse_calls() makes of it
```

### Make it yours

- **Add a fault:** copy an entry in `faults/faults.json` (fault 6 is the simplest example): the commands that break it
  (`inject`), the commands that put it back (`restore`) and what counts as a correct answer (`truth`). Each step is
  `[device, "sh" | "vtysh" | "conf", command...]`. Then `./faults/fault.py inject 6` and run the agent.
- **Point it at real routers:** change only `run_show()`. Swap `docker exec` for an SSH library, keep the show-only
  check, and use an account that can only read.
- **Give it a new ability:** add a second entry to `TOOLS` and a function that runs it, with its own checks.
- **Use another model or runtime:** change the `load` and `stream_generate` lines, and `parse_calls()` if the model
  writes tool calls in a different format.
- **Write down intent:** the cheapest improvement. Say in `prompts/network.md` what each policy is meant to do.

## Using this at work

- Start read-only. The tool here cannot change anything, by design, not by asking the model nicely.
- Give the model your source of truth (the `network.md` idea): device names, links, addressing, AS numbers.
- Check the evidence it quotes against the real output. It is printed next to every answer for that reason.
