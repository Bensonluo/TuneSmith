"""Explain weight storage separately from the unknown training peak."""

import re


def resource_hint(model: str, platform: str, bits: int | None, technique: str) -> str:
    memory = "显存" if "CUDA" in platform else ("统一内存" if "MPS" in platform else "内存")
    size = re.search(r"-(\d+(?:\.\d+)?)B(?:-|$)", model)
    if size:
        billions = float(size[1])
        # Decimal GB from the nominal parameter count, before runtime overhead.
        estimate = (
            f"4-bit 理论下限约 {billions / 2:g} GB，另需量化元数据"
            if bits == 4
            else f"按 16–32 位存储约 {billions * 2:g}–{billions * 4:g} GB，取决于实际精度"
        )
    else:
        estimate = "参数规模未知，无法估算"
    extra = {"dpo": "、参考模型", "grpo": "、多路生成和可选评判模型"}.get(technique, "")
    return (
        f"底座权重 · {memory}参考　{estimate}。"
        f"训练峰值未知，还受序列长度、批大小、激活值、优化器{extra}影响。请在目标设备上实测峰值。"
    )
