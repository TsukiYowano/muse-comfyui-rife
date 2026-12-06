FROM runpod/worker-comfyui:5.10.0-base

# Frame interpolation nodes (RIFE etc.) by Fannovel16, from the Comfy Registry
RUN comfy-node-install comfyui-frame-interpolation

# Face restoration nodes (CodeFormer / GFPGAN) by mav-rik.
# comfy-node-install fails on this pack: its requirements.txt carries an inline
# comment that the uv parser rejects. Clone + pip-install manually instead.
# Also patch out the comfy_extras.chainner_models import: that module was
# removed from current ComfyUI, and the CodeFormer path never uses it
# (only the GFPGAN branch does).
RUN git clone https://github.com/mav-rik/facerestore_cf /comfyui/custom_nodes/facerestore_cf && \
    cd /comfyui/custom_nodes/facerestore_cf && \
    REQ=requirements.txt && [ -f requirements_312.txt ] && REQ=requirements_312.txt || true && \
    sed -i 's/#.*//' $REQ && \
    /comfyui/.venv/bin/python -m pip install -r $REQ && \
    sed -i 's/^from comfy_extras.chainner_models import model_loading/model_loading = None  # patched for current ComfyUI/' __init__.py

COPY diag_import.py /tmp/diag_import.py
RUN /comfyui/.venv/bin/python /tmp/diag_import.py || true
RUN cd /comfyui && timeout 240 .venv/bin/python main.py --cpu --quick-test-for-ci > /tmp/ci_test.log 2>&1; grep -i -B2 -A12 "facerestore" /tmp/ci_test.log || tail -30 /tmp/ci_test.log
