FROM runpod/worker-comfyui:5.10.0-base

# Frame interpolation nodes (RIFE etc.) by Fannovel16, from the Comfy Registry
RUN comfy-node-install comfyui-frame-interpolation
