FROM runpod/worker-comfyui:5.10.0-base

# SeedVR2 video upscaler nodes by numz (ComfyUI-SeedVR2_VideoUpscaler), pinned commit.
# torch/torchvision lines are stripped from requirements.txt: the base image's
# pinned torch build is kept, only the pack's pure-python deps are added.
# IMPORTANT: deps must be installed into /opt/venv -- start.sh launches ComfyUI
# with /opt/venv's python, NOT /comfyui/.venv (same trap as base image's DR-1170).
# The first seedvr2 build installed only into /comfyui/.venv, so at runtime the
# pack's imports failed and no SeedVR2 nodes were registered.
RUN git clone https://github.com/numz/ComfyUI-SeedVR2_VideoUpscaler /comfyui/custom_nodes/ComfyUI-SeedVR2_VideoUpscaler && \
    cd /comfyui/custom_nodes/ComfyUI-SeedVR2_VideoUpscaler && \
    git checkout f7362118d67db1045f4374428a0f5c814c7d0b7a && \
    grep -v -E '^(torch|torchvision)([<>=!~ ]|$)' requirements.txt > /tmp/seedvr2_req.txt && \
    uv pip install --python /opt/venv/bin/python -r /tmp/seedvr2_req.txt && \
    /comfyui/.venv/bin/python -m pip install -r /tmp/seedvr2_req.txt

# Fail the build loudly if the launch venv (/opt/venv) cannot import the pack's deps.
RUN /opt/venv/bin/python -c "import omegaconf, diffusers, peft, gguf, rotary_embedding_torch, cv2, einops, psutil; print('seedvr2 deps OK in /opt/venv')"

# The pack discovers models only in {ComfyUI models_dir}/SEEDVR2. Point that at
# the network volume, where the DiT/VAE files live (models/SEEDVR2/...).
RUN rm -rf /comfyui/models/SEEDVR2 && ln -s /runpod-volume/models/SEEDVR2 /comfyui/models/SEEDVR2

COPY diag_import.py /tmp/diag_import.py
RUN /comfyui/.venv/bin/python /tmp/diag_import.py || true
RUN cd /comfyui && timeout 240 .venv/bin/python main.py --cpu --quick-test-for-ci > /tmp/ci_test.log 2>&1; grep -i -B2 -A12 "seedvr2" /tmp/ci_test.log || tail -30 /tmp/ci_test.log
