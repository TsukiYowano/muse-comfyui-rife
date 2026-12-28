FROM runpod/worker-comfyui:5.10.0-base

# Muse Finish Mux node: ffmpeg-based voice + SE muxing inside ComfyUI.
# Pure-python node (subprocess ffmpeg, which the base image already ships);
# no extra pip dependencies.
COPY custom_nodes/muse_finish_mux /comfyui/custom_nodes/muse_finish_mux
