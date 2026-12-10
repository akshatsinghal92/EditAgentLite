# Final-experiment environment (Stage A)

Recorded by Akshat's Stage A on 2026-11-30 (US Central). The midterm VM had been deleted, so this host was rebuilt from scratch with `scripts/setup_vm.sh`.

## Host

| Item | Value |
| --- | --- |
| VM | `editagentlite-final`, GCP project `cs771-513220`, zone `us-east1-c` |
| Machine | `g2-standard-8` Spot (8 vCPU, 32 GB RAM), 1× NVIDIA L4 (23,034 MiB), driver 580.178.04 |
| Image | `common-cu129-ubuntu-2204-nvidia-580` (Deep Learning VM, no system PyTorch), Python 3.10.12 |
| Disk | 200 GB `pd-balanced` boot disk |
| Spot termination | `STOP` (a preempted VM keeps its disk; start it again and resume) |

## Software (identical to the midterm pilot)

| Component | Version |
| --- | --- |
| BAGEL source (`external/Bagel`) | `a2fa77dd8caeefc41e6607ae0ec17408d3f4ee9f` |
| BAGEL-7B-MoT checkpoint | `5019f57d168e5816e8f3f701b17cc816bb7cf24b` (NF4, `app.py --mode 2`) |
| Qwen3-VL-4B-Thinking checkpoint | `1de27d8c51f12e819435303b9e84c4e25ba8401e` (bfloat16) |
| `.venv-bagel` | Torch 2.7.1+cu128, Transformers 4.49.0, FlashAttention 2.8.3 (prebuilt wheel), Pillow 11.3.0 |
| `.venv-qwen` | Torch 2.7.1+cu128, Transformers 5.20.2, Jinja2 3.1.6, Pillow 12.3.0 |

`scripts/setup_vm.sh` installs Torch 2.7.1+cu128 when the image has no CUDA Torch, and uses the matching prebuilt FlashAttention wheel. It compiles FlashAttention only if that wheel is unavailable.

The model revisions are also written into every call log row (`model_revision`). They are read from the `huggingface_hub` download metadata in each `models/` folder.

## Stage A smoke test (2026-12-01 UTC, outside the experiment)

Command: `final_run.py --tasks removal_0808_1,lighting_1126_7 --name final_smoke --stage all` (two development tasks, prompt v1). The outputs are kept separate in `outputs/final_smoke*`, so `outputs/final` is empty for Stage B. The small logs are committed under `outputs/final_smoke_artifacts/`.

| Measure | Result |
| --- | --- |
| BAGEL load (once per stage) | 150.96 s |
| BAGEL edits | 47.99 s and 46.12 s; 512×512 output resized to the 500×500 source; peak 9,638,957,056 bytes allocated |
| Qwen load | 53.75 s cold, 8.29 s warm |
| Qwen calls | check 9.72 s / 43.13 s; compare 12.43–45.85 s; all valid JSON on the first try |
| Decisions | removal check `pass` (stop); lighting check `incomplete_edit`, factor 1.5 accepted, repair run, compare picked the repair |

The smoke images were looked at once, only to confirm the plumbing works. They are development tasks, and no prompt was changed because of them.

## Backup

After the smoke test, the VM was stopped and its disk was snapshotted as `editagentlite-final-stage-a` (us-east1, about 62 GB stored). If the VM is lost, create a new `g2-standard-8` + L4 Spot VM from this snapshot. It already holds both environments, both checkpoints, the code and the 39 source images.

## Stage B runs (2026-12-01 UTC)

The dev runs (prompts v1 and v2) and the test run (v2) were all on this host, from 05:45 to 19:30 UTC, with no Spot preemption. Model loads matched the smoke test: BAGEL about 161 s and Qwen about 56 s cold. Mean call times were about 51 s per BAGEL edit and about 53–60 s per successful Qwen call. A Qwen call that failed to parse took about 234 s. Run details, the output checksums and the deviations from the plan are in `final/stage_b_record.md`. As of the Stage B commit, the VM was still running (not stopped) at Akshat's request. It was later reused for Stage E and stopped when the project's billing was disabled (12-07 to 12-09); see `final/stage_e/STAGE_E_PLAN.md`.
