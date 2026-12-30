"""Task identity, current evidence and the isolated fictional walkthrough."""

import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest

from src.workbench.intake_service import needs_contrast_check
from tests.unit.test_contrast_question_pool import TWO_QUESTIONS, _round, _store
from tests.unit.test_data_intake_ui import PAGE
from tests.unit.test_home_journey_progress_ui import boot, task
from tests.unit.test_pretraining_decision import _good_score, _keep
from tests.unit.test_pretraining_decision import frozen as frozen_score
from ui.components.task_state import TaskState
from ui.components.task_summary import decision_facts


def _html(page):
    assert not page.exception, [item.message for item in page.exception]
    return "\n".join(item.proto.body for item in page.get("html"))


def test_demo_without_archive_is_read_only_for_all_three_choices(tmp_path, monkeypatch):
    from src.workbench.demo_task import demo_sample
    from ui.components import workspace

    name, raw = demo_sample(workspace.SHOWCASE_ROOT)
    directory = tmp_path / "data/custom/examples"
    directory.mkdir(parents=True)
    (directory / name).write_bytes(raw)
    monkeypatch.setattr(workspace, "SHOWCASE_ROOT", tmp_path)
    page = boot(monkeypatch, tmp_path, display=True)
    before = set(tmp_path.rglob("*"))
    page.button(key="home-demo").click().run()
    assert page.query_params["view"] == ["demo"]
    assert page.radio(key="demo-choice").value == "先改规则"
    assert "延迟送达" in _html(page) and _html(page).count("<tr>") == 9
    assert any(
        "纠正 1 条" in item.value and "仍需转交 2 条" in item.value for item in page.markdown
    )
    # AppTest defaults to the home route on its next run after st.switch_page.
    page.switch_page("views/08_Showcase.py").run()
    for choice, explanation in [
        ("先改规则", "把「送达」加入规则"),
        ("小规模试训", "相同开发题"),
        ("补充样本", "留出未参与调整的测试题"),
    ]:
        page.radio(key="demo-choice").set_value(choice).run()
        assert not page.exception
        assert any(explanation in item.value for item in page.markdown)
        assert any("虚构演示" in item.value for item in page.caption)
        assert any("无法证明业务效果" in item.value for item in page.caption)
        assert set(tmp_path.rglob("*")) == before


def test_task_link_survives_reopen_and_rejects_missing_id(tmp_path, monkeypatch):
    from ui import config, runtime

    service, first = task(tmp_path)
    second = service.create(first.goal, first.source.name, TWO_QUESTIONS)
    monkeypatch.setattr(config, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(runtime, "DISPLAY_ONLY", False)
    for active, anchor in [(first, "ts-pairing"), (second, "ts-analysis"), (first, "ts-pairing")]:
        page = AppTest.from_file(str(PAGE), default_timeout=30)
        page.query_params["task"] = active.session_id
        page.run()
        markup = _html(page)
        assert f'href="#{anchor}"' in markup
        assert markup.count('aria-current="step"') == 1
        assert page.selectbox(key="intake_select").value == active.session_id
        assert service.load(active.session_id).revision == active.revision
    page.query_params["task"] = "not-present"
    page.run()
    assert any(t.value == "找不到指定任务" for t in page.title)
    assert "ts-jump" not in _html(page)


def test_pairing_gate_requires_consecutive_correct_answers_for_this_task(tmp_path):
    service, session = _store(tmp_path, TWO_QUESTIONS)
    sid = session.session_id
    assert needs_contrast_check(session)
    for result in (None, "verified", "mismatch", "verified"):
        if result:
            _round(service, session, result)
        with pytest.raises(ValueError, match="连续两轮正确配对"):
            service.confirm(sid, session.revision)
        assert service.load(sid).confirmed_revision is None
    _round(service, session)
    _, other = _store(tmp_path, TWO_QUESTIONS)
    with pytest.raises(ValueError, match="连续两轮正确配对"):
        service.confirm(other.session_id, other.revision)
    assert service.confirm(sid, session.revision).confirmed_revision == session.revision
    with pytest.raises(ValueError, match="已变化"):
        service.confirm(sid, session.revision)


def test_unpairable_sample_still_requires_explicit_valid_row_review(tmp_path):
    service, session = _store(tmp_path, TWO_QUESTIONS.replace("物流".encode(), "质量".encode()))
    assert not needs_contrast_check(session)
    with pytest.raises(ValueError, match="预览行"):
        service.confirm(session.session_id, session.revision, [])
    saved = service.confirm(session.session_id, session.revision, [session.preview.rows[0].row_id])
    assert len(saved.confirmed_examples) == 1
    assert service.contrast_check_status(session.session_id) is None


def test_decision_summary_excludes_historical_and_foreign_evidence(tmp_path):
    frozen = frozen_score.__wrapped__(tmp_path)
    session = frozen["session"]
    decisions = frozen["decisions"]
    current = decisions.save(
        session, _keep(frozen, _good_score(frozen), cost_assumptions={"candidate_review_rate": 0.0})
    )
    facts = decision_facts(session.session_id, current, 1)
    assert "答对 4 题" in facts["现有流程"]
    assert "保留现有流程" in facts["训练前决定"]
    assert "0.00%" in facts["成本假设"]
    changed = session.model_copy(deep=True)
    changed.analysis.recipe.instruction = "新版输入映射"
    historical = decisions.latest(changed)
    assert historical["state"] == "historical"
    for sid, record in [(session.session_id, historical), ("other", current)]:
        hidden = decision_facts(sid, record, 0)
        assert "历史" in hidden["训练前决定"]
        assert "答对" not in hidden["现有流程"]
        assert hidden["成本假设"] == "未提供"
    assert "不可读" in decision_facts(session.session_id, None, None)["现有流程"]


@pytest.mark.parametrize(
    ("key", "step", "expected"),
    [
        ("preparation", 0, "目标与数据"),
        ("preparation", 3, "数据核验"),
        ("first_decision", 4, "比较现有流程"),
        ("recover_run", 5, "按需训练"),
        ("final_acceptance_review", 5, "验收与交付"),
        ("review_change", 5, "阶段待核对"),
    ],
)
def test_stage_is_derived_from_the_current_action(key, step, expected):
    assert TaskState("", "", step, key=key).stage_name == expected
