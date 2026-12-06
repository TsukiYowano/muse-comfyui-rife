FROM runpod/worker-comfyui:5.10.0-base

# Frame interpolation nodes (RIFE etc.) by Fannovel16, from the Comfy Registry
RUN comfy-node-install comfyui-frame-interpolation

# Face restoration nodes (CodeFormer / GFPGAN) by mav-rik.
# comfy-node-install fails on this pack: its requirements.txt carries an inline
# comment that the uv parser rejects. Clone + pip-install manually instead.
RUN git clone https://github.com/mav-rik/facerestore_cf /comfyui/custom_nodes/facerestore_cf && \
    cd /comfyui/custom_nodes/facerestore_cf && \
    REQ=requirements.txt && [ -f requirements_312.txt ] && REQ=requirements_312.txt || true && \
    sed -i 's/#.*//' $REQ && \
    /comfyui/.venv/bin/python -m pip install -r $REQ
