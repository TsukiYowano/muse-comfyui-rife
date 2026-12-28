FROM runpod/worker-comfyui:5.10.0-base

# SeedVR2 video upscaler nodes by numz (ComfyUI-SeedVR2_VideoUpscaler), pinned commit.
# torch/torchvision lines are stripped from requirements.txt: the base image's
# pinned torch build is kept, only the pack's pure-python deps are added.
RUN git clone https://github.com/numz/ComfyUI-SeedVR2_VideoUpscaler /comfyui/custom_nodes/ComfyUI-SeedVR2_VideoUpscaler && \
    cd /comfyui/custom_nodes/ComfyUI-SeedVR2_VideoUpscaler && \
    git checkout f7362118d67db1045f4374428a0f5c814c7d0b7a && \
    grep -v -E '^(torch|torchvision)([<>=!~ ]|$)' requirements.txt > /tmp/seedvr2_req.txt && \
    /comfyui/.venv/bin/python -m pip install -r /tmp/seedvr2_req.txt

COPY diag_import.py /tmp/diag_import.py
RUN /comfyui/.venv/bin/python /tmp/diag_import.py || true
RUN cd /comfyui && timeout 240 .venv/bin/python main.py --cpu --quick-test-for-ci > /tmp/ci_test.log 2>&1; grep -i -B2 -A12 "seedvr2" /tmp/ci_test.log || tail -30 /tmp/ci_test.log
