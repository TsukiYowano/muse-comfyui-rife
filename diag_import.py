import sys, traceback

sys.path.insert(0, "/comfyui")
sys.path.insert(0, "/comfyui/custom_nodes")

print("=== diag: core imports")
for name in ["folder_paths", "comfy.utils", "comfy.model_management", "cv2"]:
    try:
        __import__(name)
        print("OK", name)
    except Exception as e:
        print("FAIL", name, type(e).__name__, e)

print("=== diag: load facerestore_cf pack")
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
        net = ARCH_REGISTRY.get("CodeFormer")
        print("ARCH CodeFormer:", net)
    except Exception as e:
        print("ARCH FAIL", type(e).__name__, e)
except Exception:
    traceback.print_exc()
print("=== diag done")
