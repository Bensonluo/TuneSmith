"""Condense verified task records without reading stores or interpreting model metrics."""

from html import escape

import streamlit as st

from src.workbench.intake_models import IntakeSession
from src.workbench.pretraining_decision import OUTCOME_NAMES
from src.workbench.workload_cost import cost_lines
from ui.components.task_state import TaskState


def _cost_text(cost: dict) -> str:
    assumptions = cost.get("assumptions") or {}
    parts = []
    if "candidate_minutes_per_item" in assumptions:
        parts.append(f"候选每条 {assumptions['candidate_minutes_per_item']} 分钟")
    if "candidate_review_rate" in assumptions:
        parts.append(f"人工复核占比 {assumptions['candidate_review_rate']:.2%}")
    if "workload" in assumptions:
        parts.extend(cost_lines(assumptions["workload"]))
    return " · ".join(parts) or "未提供"


def decision_facts(
    session_id: str, decision: dict | None, score_count: int | None
) -> dict[str, str]:
    facts = {
        "现有流程": f"可核验评分 {score_count} 份" if score_count else "暂无可核验的评分",
        "训练前决定": "尚未记录",
        "成本假设": "未提供",
    }
    if score_count is None:
        return dict.fromkeys(facts, "记录暂不可读，待核对")
    if decision is None:
        return facts
    if decision.get("session_id") != session_id or decision.get("state") != "current":
        facts["训练前决定"] = "仅有历史记录，需重新核对依据"
        return facts
    content = decision["content"]
    evidence = content["evidence"]
    if evidence["kind"] == "baseline_score":
        score = evidence["current_process"]
        result = f"答对 {score['correct']} 题" if score["correct"] is not None else "待人工核对"
        facts["现有流程"] = (
            f"决定引用 {evidence['score_id'][:12]} · 共 {score['expected']} 题，"
            f"返回 {score['returned']} 题，{result}"
        )
    else:
        facts["现有流程"] += " · 决定未引用评分"
    facts["训练前决定"] = " · ".join(
        part
        for part in (
            OUTCOME_NAMES[content["outcome"]],
            content["reason"],
            content["missing_item"],
            content["next_check"],
            content["intended_improvement"],
        )
        if part
    )
    facts["成本假设"] = _cost_text(content["cost_assumptions"])
    return facts


def _delivery_facts(handoff: dict) -> dict[str, str]:
    development = handoff["development_decision"]
    dev = development["label"]
    if development.get("status") in {"adopted", "decided"} and development.get("reason"):
        dev += " · " + development["reason"]
    artifact = handoff["artifact"]
    if artifact.get("status") == "not_exported":
        validation = "当前目录无可核验的导出文件"
    elif not artifact.get("export_verified"):
        validation = "导出来源或文件未通过核验"
    else:
        validation = artifact["validation"]["label"]
        if artifact.get("trial_export"):
            validation = "试用导出 · " + validation
    return {
        "开发集对照": dev,
        "独立验收": handoff["acceptance"]["label"],
        "导出文件核验": validation,
    }


def render_task_summary(
    session: IntakeSession,
    state: TaskState,
    decision: dict | None,
    score_count: int | None,
    handoffs: list[dict],
) -> None:
    if session.dataset is None:
        return
    sid, version = session.session_id, session.dataset.version
    with st.container(border=True, key="ts-summary"):
        st.markdown("**本任务的证据与决定**")
        if state.key == "review_change":
            st.warning("资料或依据需要核对。已隐藏旧结论，请先检查来源和原始记录。")
            return
        facts = decision_facts(sid, decision, score_count)
        matches = {
            item["run_id"]: item
            for item in handoffs
            if item.get("session_id") == sid and item.get("dataset_version") == version
        }
        chosen = None
        if len(matches) > 1:
            chosen = st.selectbox(
                "选择要核对的本版本训练记录",
                list(matches),
                index=None,
                placeholder="按训练编号选择",
                key=f"summary-{sid}-{version}",
            )
        elif matches:
            chosen = next(iter(matches))
            st.caption(f"当前数据版本 · 训练 {chosen}")
        if chosen:
            facts.update(_delivery_facts(matches[chosen]))
            if state.key == "record_decision" and len(matches) == 1:
                facts["开发集对照"] = state.hint
        else:
            facts.update(
                dict.fromkeys(
                    ("开发集对照", "独立验收", "导出文件核验"),
                    "待选择训练记录" if matches else "暂无可核验的本版本记录",
                )
            )
        st.html(
            '<dl class="ts-summary">'
            + "".join(f"<dt>{key}</dt><dd>{escape(value)}</dd>" for key, value in facts.items())
            + "</dl>"
        )
        links = [("ts-evidence", "查看现有流程"), ("ts-first-decision", "查看决定依据")]
        if matches:
            links.append(("ts-training-runs", "查看训练和交接记录"))
        st.html(
            '<nav class="ts-evidence-links" aria-label="任务依据">'
            + "".join(f'<a href="#{target}" target="_self">{label}</a>' for target, label in links)
            + "</nav>"
        )
