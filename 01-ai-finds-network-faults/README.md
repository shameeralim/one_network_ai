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

## Run it yourself (macOS on Apple silicon)

```bash
brew install colima docker
colima start --cpu 4 --memory 8 --vm-type vz
./clab deploy                         # containerlab runs in its own container, see ./clab
./faults/fault.py check               # client -> server: OK
./faults/fault.py inject 1            # break it
docker exec -it clab-netfaults-r1 vtysh   # look around yourself first
```

The agent needs Python with `mlx-vlm` and the model (about 32 GB on disk, 64 GB of memory recommended):

```bash
python3 -m venv ~/mlx && ~/mlx/bin/pip install mlx-vlm
~/mlx/bin/python agent/netagent.py --model lmstudio-community/Qwen4-35B-A3B-MLX-4bit \
    --problem "client 10.1.1.10 cannot reach server 10.2.2.10"
./faults/fault.py restore 1
./clab destroy --cleanup
```

On Linux, install containerlab directly and replace `./clab` with `containerlab ... -t lab/netfaults.clab.yml`.
To use another model (Ollama, LM Studio, a cloud API), only the generation loop in `netagent.py` changes; the tool and
the prompts stay the same.

## Using this at work

- Start read-only. The tool here cannot change anything, by design, not by asking the model nicely.
- Give the model your source of truth (the `network.md` idea): device names, links, addressing, AS numbers.
- Check the evidence it quotes against the real output. It is printed next to every answer for that reason.
