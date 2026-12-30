"""End-to-end display navigation, source boundaries, and hardware explanations."""

from pathlib import Path

import pytest

pytest.importorskip("streamlit")

from src.workbench.demo_task import DEMO_SAMPLE_NAME, demo_sample
from src.workbench.intake_service import IntakeService
from tests.unit.test_showcase_workspace_ui import boot, tree_snapshot
from ui.components.local_setup import public_revision
from ui.components.resource_hint import resource_hint
from ui.components.walkthrough import snapshot_note, tickets

ROOT = Path(__file__).resolve().parents[2]


def test_demo_reads_actual_csv_and_separates_snapshot_versions(tmp_path):
    service = IntakeService(tmp_path / "intake")
    name, data = demo_sample(ROOT)
    old = service.create("旧样例", name, b"\n".join(data.splitlines()[:3]))
    current = service.create("当前样例", name, data)
    note = snapshot_note(old.source, ROOT)
    assert "2 条任务快照" in note and "8 条" in note
    assert "使用当前下载样例" in snapshot_note(current.source, ROOT)
    assert not tickets(tmp_path)
    source = tmp_path / "data/custom/examples" / DEMO_SAMPLE_NAME
    source.parent.mkdir(parents=True)
    source.write_text("客户描述,类别\n送达破损,质量\n何时送达,物流\n快递丢失,物流\n")
    assert [t.outcome for t in tickets(tmp_path)] == ["新增误分", "已纠正", "一致"]
    source.write_text("客户描述,类别\n字段缺失\n")
    assert not tickets(tmp_path)


def test_demo_returns_to_its_own_sample_without_overwriting_stores(tmp_path, monkeypatch):
    page = boot(monkeypatch, tmp_path, display=True)
    before = tree_snapshot(tmp_path)
    page.button(key="showcase-preview-generation").click().run()
    page.switch_page("views/08_Showcase.py")
    page.query_params["view"] = "demo"
    page.run()
    assert "工单数据" in page.button(key="archive-open-examples").label
    page.button(key="archive-open-examples").click().run()
    assert not page.exception
    assert page.selectbox(key="showcase-example").value == "classification"
    table = next(item.value for item in page.dataframe if "客户描述" in item.value.columns)
    assert list(table.columns[:2]) == ["客户描述", "类别"]
    assert "延迟送达" in table["客户描述"].values
    assert tree_snapshot(tmp_path) == before


def test_setup_uses_the_public_version_or_explains_it_is_unknown(monkeypatch, tmp_path):
    monkeypatch.setenv("TUNESMITH_PUBLIC_REVISION", "release-abcdef1")
    page = boot(monkeypatch, tmp_path, display=True)
    assert not page.exception
    steps = "\n".join(item.value for item in page.code)
    assert "git clone --no-checkout" in steps and "git switch --detach abcdef1" in steps
    assert "streamlit run ui/app.py --server.address 127.0.0.1" in steps
    assert any("/blob/abcdef1/README.md#快速开始" in item.value for item in page.markdown)
    for bad in ("latest", "release-abcdef1; echo bad", "unknown/private", "0123"):
        monkeypatch.setenv("TUNESMITH_PUBLIC_REVISION", bad)
        assert public_revision() is None
    page.run()
    assert all("git clone" not in item.value for item in page.code)
    assert any("未标注公开版本" in item.value for item in page.markdown)


@pytest.mark.parametrize(
    "platform,bits,technique,reference,extra",
    [
        ("CPU", None, "sft", "内存参考", "3–6 GB"),
        ("Apple Silicon (MPS)", None, "dpo", "统一内存参考", "参考模型"),
        ("NVIDIA (CUDA)", 4, "grpo", "显存参考", "多路生成"),
        ("NVIDIA (CUDA)", None, "sft", "显存参考", "3–6 GB"),
    ],
)
def test_weights_are_not_training_peak(platform, bits, technique, reference, extra):
    note = resource_hint("Qwen/Qwen2.5-1.5B-Instruct", platform, bits, technique)
    assert reference in note and extra in note and "峰值未知" in note
    assert ("4-bit" in note) == (bits == 4)
    assert "无法估算" in resource_hint("custom", platform, bits, technique)
