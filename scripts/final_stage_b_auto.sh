#!/usr/bin/env bash
# Unattended remainder of Stage B, run on the VM (no laptop needed).
#
#   1. finish the dev run for the active prompt version (v2) and freeze it
#   2. pick the prompt version by the rule fixed before v2 results were seen:
#        v2 if its dev agreement >= v1's, otherwise v1  (v3 is not tried unattended)
#   3. run the test split with that version, then freeze it
#   4. tar + sha256 the outputs and mark done (the VM is left running)
#
# Idempotent: final_run.py skips finished outputs, so a restart after a Spot
# preemption resumes where it stopped. Installed as a systemd unit by
# --install so it also restarts when the VM boots. Progress: ~/stage_b_auto.log
set -uo pipefail
cd "$HOME/EditAgentLite"
PY=.venv-qwen/bin/python
DONE="$HOME/STAGE_B_DONE"
log() { echo "[$(date -u +%FT%TZ)] $*" | tee -a "$HOME/stage_b_auto.log"; }

if [[ "${1:-}" == "--install" ]]; then
  sudo tee /etc/systemd/system/editagentlite-stageb.service >/dev/null <<EOF
[Unit]
Description=EditAgentLite Stage B unattended run
After=network-online.target
[Service]
Type=simple
User=$USER
ExecStart=$HOME/EditAgentLite/scripts/final_stage_b_auto.sh
[Install]
WantedBy=multi-user.target
EOF
  sudo systemctl daemon-reload
  sudo systemctl enable --now editagentlite-stageb.service
  exit 0
fi

[[ -e "$DONE" ]] && { log "already done; exiting"; exit 0; }
while pgrep -f "python scripts/final_run.py" >/dev/null; do sleep 30; done  # a manual run in progress

agreement() { $PY scripts/final_dev_agreement.py | sed -n "s/^### Prompt $1: .* on \([0-9]*\)\/.*/\1/p"; }

if [[ ! -e outputs/final_artifacts/conditions_test_v1.csv && ! -e outputs/final_artifacts/conditions_test_v2.csv ]]; then
  echo v2 > final/prompts/ACTIVE
  log "dev v2: run (resumes if partly done)"
  $PY scripts/final_run.py --split dev --stage all >> "$HOME/dev_v2.log" 2>&1
  $PY scripts/final_run.py --split dev --stage freeze >> "$HOME/dev_v2.log" 2>&1
  $PY scripts/final_dev_agreement.py > final/dev_agreement.md
  a1=$(agreement v1); a2=$(agreement v2)
  if [[ -n "$a2" && "${a2:-0}" -ge "${a1:-0}" ]]; then chosen=v2; else chosen=v1; fi
  echo "$chosen" > final/prompts/ACTIVE
  log "dev agreement v1=$a1/10 v2=$a2/10 -> frozen prompt $chosen"
fi

chosen=$(cat final/prompts/ACTIVE)
log "test $chosen: run (resumes if partly done)"
$PY scripts/final_run.py --split test --stage all >> "$HOME/test_$chosen.log" 2>&1
$PY scripts/final_run.py --split test --stage freeze >> "$HOME/test_$chosen.log" 2>&1
[[ -e "outputs/final_artifacts/conditions_test_$chosen.csv" ]] || { log "test assemble missing; stopping for a human"; exit 1; }

tar czf "$HOME/final_outputs.tgz" outputs/final outputs/final_artifacts final/prompts final/dev_agreement.md
sha256sum "$HOME/final_outputs.tgz" > "$HOME/final_outputs.tgz.sha256"
touch "$DONE"
log "Stage B complete: $(cat "$HOME/final_outputs.tgz.sha256"); VM left running"
sudo systemctl disable editagentlite-stageb.service
