"""Thor SM110a capability dispatch; do not equate SM110 with SM120.
Shared CUDA runtime is independently maintained; kernels have separate capability gates.
Only enable capabilities validated in the actual Tela engine.
"""
import os

# One managed Thor device; only an actual native doctor report can enable its specialized kernels.
_native_report = {}

def record_native_report(data):
    global _native_report
    gpu = (data or {}).get("gpu") or {}
    build = (data or {}).get("build") or {}
    if gpu.get("cc") == 110 and build.get("cuda_arch_target") == "sm_110a" and gpu.get("support") == "supported":
        _native_report = {"text_nvfp4": gpu.get("thor_text_nvfp4") is True, "dit_nvfp4": gpu.get("dit_nvfp4") is True, "attention_fp4": gpu.get("attention_fp4") is True}
    else:
        _native_report = {}
    return dict(_native_report)

THOR_VALIDATED_TEXT_MODELS = frozenset({
    "qwen3vl_32b_minimax_h3_nvfp4.safetensors",
    "qwen3vl_32b_heretic_minimax_h3_nvfp4.safetensors",
})

def thor_text_nvfp4(cc: int) -> bool:
    return cc == 110 and _native_report.get("text_nvfp4", False)

def supports_text_quant(cc: int, quant: str) -> bool:
    if quant not in ("nvfp4", "nvfp4a8"):
        return True
    return cc == 0 or cc >= 120 or (quant == "nvfp4" and thor_text_nvfp4(cc))

def supports_text_checkpoint(cc: int, precision: str, filename: str) -> bool:
    if cc == 0 or cc >= 120:
        return True
    return (precision == "nvfp4" and thor_text_nvfp4(cc)
            and filename.lower() in THOR_VALIDATED_TEXT_MODELS)

def capabilities(cc: int) -> dict:
    return {
        "architecture_family": "blackwell-thor" if cc == 110 else ("blackwell" if cc >= 120 else "other"),
        "is_blackwell": cc == 110 or cc >= 120,
        "is_thor_blackwell": cc == 110,
        "recommended_dit_precision": "int8" if cc == 110 else ("nvfp4" if cc >= 120 else "int4"),
        "recommended_text_precision": "nvfp4" if thor_text_nvfp4(cc) or cc >= 120 else "int4",
        "text_nvfp4": supports_text_quant(cc, "nvfp4"),
        "text_nvfp4a8": supports_text_quant(cc, "nvfp4a8"),
        "dit_nvfp4": cc >= 120,
        "attention_fp4": cc >= 120,
        "shared_cuda": os.environ.get("THOR_STUDIO_FOUNDATION") or os.environ.get("THOR_CUDA_ROOT"),
        "thor_arch": "sm_110a" if cc == 110 else None,
        "native_report_verified": bool(_native_report) if cc == 110 else None,
    }
