import sys, types, traceback, asyncio

sys.path.insert(0, "/comfyui")
sys.path.insert(0, "/comfyui/custom_nodes")

# Stub the GPU-touching module so this build-env (no GPU) test can proceed
# past it and exercise the pack's remaining imports.
import torch
stub = types.ModuleType("model_management")
stub.get_torch_device = lambda: torch.device("cpu")
stub.get_total_memory = lambda *a, **k: 0
stub.intermediate_device = lambda: torch.device("cpu")
stub.load_models_gpu = lambda *a, **k: None
stub.throw_exception_if_processing_interrupted = lambda: None
sys.modules["comfy.model_management"] = stub
import comfy  # noqa
comfy.model_management = stub

print("=== diag: load ComfyUI-SeedVR2_VideoUpscaler pack (model_management stubbed)")
try:
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "ComfyUI-SeedVR2_VideoUpscaler", "/comfyui/custom_nodes/ComfyUI-SeedVR2_VideoUpscaler/__init__.py",
        submodule_search_locations=["/comfyui/custom_nodes/ComfyUI-SeedVR2_VideoUpscaler"])
    m = importlib.util.module_from_spec(spec)
    sys.modules["ComfyUI-SeedVR2_VideoUpscaler"] = m
    spec.loader.exec_module(m)
    ext = m.comfy_entrypoint()
    res = ext.get_node_list()
    if asyncio.iscoroutine(res):
        res = asyncio.get_event_loop().run_until_complete(res)
    names = []
    for cls in res:
        try:
            names.append(cls.define_schema().node_id)
        except Exception:
            names.append(getattr(cls, "__name__", repr(cls)))
    print("PACK OK:", names)
except Exception:
    traceback.print_exc()
print("=== diag done")
