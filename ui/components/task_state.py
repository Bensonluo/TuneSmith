"""Presentation of the existing intake state; no second workflow state machine."""

from __future__ import annotations

import re
from dataclasses import dataclass
from html import escape

import streamlit as st

from src.workbench.intake_models import IntakeSession
from src.workbench.task_next_action import (
    PREPARATION_STEPS,
    TaskRecords,
    load_task_records,
    task_action,
)

WORKFLOW = (
    ("目标与数据", "明确输入、答案与业务要求"),
    ("数据核验", "真实预览、独立分区、预检"),
    ("比较现有流程", "固定开发题，决定是否试训"),
    ("按需训练", "按需微调，审阅退步与纠正"),
    ("验收与交付", "独立验收，交接模型与证据"),
)


def render_workflow(state: TaskState | None = None) -> None:
    from ui import runtime

    items = []
    for index, (title, detail) in enumerate(WORKFLOW):
        active = ' aria-current="step"' if state and state.stage == index else ""
        description = "" if state or runtime.DISPLAY_ONLY else f"<p>{detail}</p>"
        items.append(
            f'<li{active}><span class="ts-step-number">{index + 1:02d}</span>'
            f"<b>{title}</b>{description}</li>"
        )
    variant = " ts-current-flow" if state or runtime.DISPLAY_ONLY else ""
    st.html(f'<ol class="ts-workflow{variant}" aria-label="业务任务完整流程">{"".join(items)}</ol>')


@dataclass(frozen=True)
class TaskState:
    label: str
    hint: str
    step: int | None
    attention: bool = False
    key: str = "preparation"
    anchor: str | None = None
    preparation: str = ""

    @property
    def stage(self) -> int | None:
        if self.key == "review_change":
            return None
        if self.key == "first_decision":
            return 2
        if self.key.startswith("final_acceptance_"):
            return 4
        if self.key == "preparation":
            return {0: 0, 1: 1, 2: 1, 3: 1, 4: 2, 5: 3}.get(self.step)
        if self.key in {
            "compare_dev",
            "record_decision",
            "decided",
            "monitor_run",
            "confirm_run",
            "recover_run",
            "monitor_execution",
            "monitor_iteration",
            "confirm_warning",
            "confirm_iteration",
            "execute_iteration",
            "recover_iteration",
            "recover_execution",
        }:
            return 3
        return None

    @property
    def stage_name(self) -> str:
        return WORKFLOW[self.stage][0] if self.stage is not None else "阶段待核对"


def _records_for(
    session: IntakeSession,
    records: TaskRecords | None,
    project_root: str | None,
) -> TaskRecords:
    if records is not None:
        return records
    from ui import config

    return load_task_records(
        project_root or config.PROJECT_ROOT, sessions=[session], read_only=True
    )


def task_state(
    session: IntakeSession,
    records: TaskRecords | None = None,
    *,
    project_root: str | None = None,
) -> TaskState:
    action = task_action(
        session,
        _records_for(session, records, project_root),
        project_root=project_root,
    )
    label, hint = action.label, action.hint
    if action.key == "preparation" and action.preparation == "review_preview":
        label = "核对模型能看到的信息和期望答案"
        hint = "请检查下面的输入和答案，确认预测时能拿到这些信息。"
    elif action.key == "preparation" and action.preparation == "ready_for_training_preflight":
        label = "先看看现有流程是否够用"
        hint = "独立分区已生成。固定开发题后可直接评估现有流程，决定是否值得试训。"
    return TaskState(
        label=label,
        hint=hint,
        step=action.step,
        attention=action.attention,
        key=action.key,
        anchor=action.anchor,
        preparation=action.preparation,
    )


def preparation_progress(
    session: IntakeSession,
    records: TaskRecords | None = None,
    *,
    project_root: str | None = None,
) -> TaskState:
    state = task_state(session, records, project_root=project_root)
    from ui import runtime

    render_workflow(state)
    label, hint = state.label, state.hint
    title = "当前阶段" if runtime.DISPLAY_ONLY else "下一步"
    st.html(
        f'<div class="ts-next"><span class="ts-eyebrow">{escape(state.stage_name)} · {title}</span>'
        f"<h3>{escape(label)}</h3><p>{escape(hint)}</p></div>"
    )
    if runtime.DISPLAY_ONLY:
        st.caption("只读展示 · 可查看当前进度与资料，实际操作需在本地工作台完成。")
    destination = {
        "first_decision": ("ts-first-decision", "查看训练前决定"),
        "compare_dev": ("ts-training-runs", "前往本轮训练与开发集对照"),
        "monitor_run": ("ts-training-runs", "查看运行进度"),
        "confirm_run": ("ts-training-runs", "查看训练准备记录"),
        "recover_run": ("ts-training-runs", "查看运行问题"),
        "monitor_execution": ("ts-iterations", "查看本轮改进进度"),
        "monitor_iteration": ("ts-iterations", "查看本轮改进进度"),
        "confirm_warning": ("ts-iterations", "查看预检提示"),
        "confirm_iteration": ("ts-iterations", "查看待确认的改进提案"),
        "execute_iteration": ("ts-iterations", "查看本轮改进方案"),
        "recover_iteration": ("ts-iterations", "查看改进轮次证据"),
        "recover_execution": ("ts-iterations", "查看改进执行记录"),
        "decided": ("ts-iterations", "查看已记录的改进决定"),
        "record_decision": ("ts-training-runs", "查看开发集对照与改进记录"),
        "final_acceptance_pending": ("ts-training-runs", "查看最终验收"),
        "final_acceptance_review": ("ts-training-runs", "前往最终验收人工复核"),
        "final_acceptance_outcome": ("ts-training-runs", "查看最终验收结论"),
    }.get(state.key)
    if state.key == "decided" and state.anchor and re.fullmatch(r"[0-9a-f]{32}", state.anchor):
        destination = ("ts-training-runs", "查看已记录的开发对照决定")
    if state.key == "preparation":
        destination = {
            "awaiting_analysis": ("ts-analysis", "选择分析方式"),
            "needs_business_answers": ("ts-analysis", "补充业务判断"),
            "needs_capability": ("ts-analysis", "查看资料和能力缺口"),
            "needs_recipe": ("ts-analysis", "完善转换方案"),
            "needs_data_revision": ("ts-preview", "查看异常与冲突"),
            "needs_labels": ("ts-preview", "查看缺少的答案"),
            "review_preview": ("ts-pairing", "查看配对与确认"),
            "awaiting_full_data": ("ts-full", "提供全量数据"),
            "awaiting_full_validation": ("ts-full", "验证全量数据"),
            "review_full_data": ("ts-full-review", "核对全量报告"),
            "needs_full_data_revision": ("ts-full", "修订全量数据"),
            "awaiting_dataset_split": ("ts-blind", "查看盲标核验与分区"),
            "ready_for_training_preflight": ("ts-evidence", "对比现有流程"),
            "preflight_passed": ("ts-training-runs", "查看训练方案"),
        }.get(state.preparation)
        if not session.preview and destination and destination[0] == "ts-preview":
            destination = ("ts-analysis", "查看分析与资料问题")
    if destination:
        anchor, label = destination
        if anchor in {"ts-training-runs", "ts-iterations"} and state.anchor:
            anchor = "ts-current-record"
        if runtime.DISPLAY_ONLY:
            if anchor == "ts-pairing" and session.preview:
                anchor, label = "ts-preview", "查看输入与期望答案"
            else:
                label = "浏览对应内容"
    else:
        anchor, label = "ts-source", "核对数据来源"
    st.html(f'<a class="ts-jump" href="#{anchor}" target="_self">{label} ↓</a>')
    if state.key == "preparation" and state.step == 4:
        st.markdown("[已有试训计划，查看训练前检查 ↓](#ts-preflight)")
    with st.expander(
        "数据准备明细",
        expanded=not runtime.DISPLAY_ONLY
        and state.key == "preparation"
        and state.step in {1, 2, 3},
    ):
        st.html(
            '<ol class="ts-preparation" aria-label="数据准备进度">'
            + "".join(
                f'<li class="{"is-current" if i == state.step else ""}"><span>{i + 1:02d}</span>{escape(step)}</li>'
                for i, step in enumerate(PREPARATION_STEPS)
            )
            + "</ol>"
        )
    if (
        state.key == "record_decision"
        and state.anchor
        and re.fullmatch(r"[0-9a-f]{32}", state.anchor)
    ):
        from ui.components.task_evidence import open_task_report

        if st.button("打开这份开发集模型对照", key=f"next-action-{state.anchor}"):
            open_task_report("views/03_Model_Comparison.py", session.session_id, state.anchor)
    return state


RESUME_LABEL_CHARS = 28


def resume_task(sessions: list) -> IntakeSession | None:
    """The task a returning user continues: the most recently updated readable one.

    Ties keep the stored order (newest creation first), so the choice does not
    depend on how the list was built. A record without an update time is used
    only when no task has one.
    """
    readable = [session for session in sessions if isinstance(session, IntakeSession)]
    dated = [session for session in readable if session.updated_at]
    if not dated:
        return readable[0] if readable else None
    return max(dated, key=lambda session: session.updated_at)


def resume_label(session: IntakeSession) -> str:
    goal = session.goal.strip() or "未命名任务"
    if len(goal) > RESUME_LABEL_CHARS:
        goal = goal[:RESUME_LABEL_CHARS] + "…"
    return f"继续「{goal}」"
