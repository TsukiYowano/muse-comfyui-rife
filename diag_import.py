import sys, types, traceback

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

print("=== diag: load facerestore_cf pack (model_management stubbed)")
try:
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "facerestore_cf", "/comfyui/custom_nodes/facerestore_cf/__init__.py",
        submodule_search_locations=["/comfyui/custom_nodes/facerestore_cf"])
    m = importlib.util.module_from_spec(spec)
    sys.modules["facerestore_cf"] = m
    spec.loader.exec_module(m)
    print("PACK OK:", list(m.NODE_CLASS_MAPPINGS.keys()))
    try:
        from basicsr.utils.registry import ARCH_REGISTRY
        print("ARCH CodeFormer:", ARCH_REGISTRY.get("CodeFormer"))
    except Exception as e:
        print("ARCH FAIL", type(e).__name__, e)
    try:
        import cv2
        print("cv2 version:", cv2.__version__)
    except Exception as e:
        print("cv2 FAIL", type(e).__name__, e)
except Exception:
    traceback.print_exc()
print("=== diag done")
