#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$repo_root"

sudo apt-get update
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y python3.10-venv git git-lfs
git lfs install --skip-repo

mkdir -p external models data outputs
if [[ ! -d external/Bagel/.git ]]; then
  git clone --depth 1 https://github.com/ByteDance-Seed/Bagel.git external/Bagel
fi
git -C external/Bagel rev-parse HEAD | tee external/bagel_commit.txt

if [[ -d .venv-bagel ]] && ! .venv-bagel/bin/python -c 'import torch; assert torch.cuda.is_available()' >/dev/null 2>&1; then
  rm -rf .venv-bagel
fi
if [[ ! -d .venv-bagel ]]; then
  # The Deep Learning VM image already includes CUDA-enabled PyTorch. Reuse it
  # instead of downloading a second, potentially mismatched 900 MB Torch build.
  python3 -m venv --system-site-packages .venv-bagel
fi
.venv-bagel/bin/python -m pip install --upgrade pip setuptools wheel ninja packaging
# Newer Deep Learning VM images ship no system Torch. Install the exact midterm
# build (Torch 2.7.1 + CUDA 12.8) so BAGEL runs on the same stack as the pilot.
install_torch() {
  if ! "$1" -c 'import torch; assert torch.__version__.startswith("2.7.1") and torch.cuda.is_available()' >/dev/null 2>&1; then
    "$1" -m pip install torch==2.7.1 torchvision==0.22.1 --index-url https://download.pytorch.org/whl/cu128
  fi
}
install_torch .venv-bagel/bin/python
sed -E '/^(torch|torchvision|transformers)==/d; /^#flash_attn/d; /^opencv_python==/d; /^wandb$/d' \
  external/Bagel/requirements.txt > /tmp/editagentlite-bagel-requirements.txt
.venv-bagel/bin/python -m pip install -r /tmp/editagentlite-bagel-requirements.txt \
  transformers==4.49.0 opencv-python-headless==4.7.0.72
# Prefer the prebuilt FlashAttention wheel for this Torch/ABI; compile only as a fallback.
abi="$(.venv-bagel/bin/python -c 'import torch; print(str(torch._C._GLIBCXX_USE_CXX11_ABI).upper())')"
fa_wheel="https://github.com/Dao-AILab/flash-attention/releases/download/v2.8.3/flash_attn-2.8.3+cu12torch2.7cxx11abi${abi}-cp310-cp310-linux_x86_64.whl"
.venv-bagel/bin/python -m pip install "$fa_wheel" \
  || MAX_JOBS=4 .venv-bagel/bin/python -m pip install flash-attn==2.8.3 --no-build-isolation

if [[ ! -d .venv-qwen ]]; then
  python3 -m venv --system-site-packages .venv-qwen
fi
.venv-qwen/bin/python -m pip install --upgrade pip
install_torch .venv-qwen/bin/python
.venv-qwen/bin/python -m pip install --upgrade 'transformers>=4.57.0' accelerate huggingface_hub pillow opencv-python-headless qwen-vl-utils 'jinja2>=3.1.0'

echo "Environment setup complete. Run scripts/download_models.py next."
