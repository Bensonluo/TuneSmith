"""Task overview for the real workbench: goals, next actions and recorded evidence."""

from __future__ import annotations

import sqlite3
from datetime import date, datetime
from html import escape
from math import isfinite
from numbers import Real
from pathlib import Path

import pandas as pd
import streamlit as st

from src.workbench.intake_models import IntakeSession
from src.workbench.intake_service import IntakeService
from src.workbench.task_ids import short_task_id
from src.workbench.task_next_action import TaskRecords, load_task_records
from ui import config, runtime
from ui.components.local_setup import render_local_setup
from ui.components.run_ids import RUN_STATUS_ZH, distinct_run_id_prefixes
from ui.components.task_state import render_workflow, resume_label, resume_task, task_state
from ui.components.walkthrough import render_case_summary, snapshot_note, walkthrough_link

SHOWCASE_ROOT = Path(__file__).resolve().parents[2]


def open_task(session_id: str | None = None) -> None:
    st.session_state["agent_remote_consent"] = False
    st.session_state["intake_select"] = session_id or ""
    if session_id:
        st.session_state["intake_id"] = session_id
    else:
        st.session_state.pop("intake_id", None)
    st.switch_page(
        "views/07_Data_Intake.py", query_params={"task": session_id} if session_id else {}
    )


def open_examples(identity: str | None = None) -> None:
    """Return to the workspace with the actual example data visible."""
    if identity:
        st.session_state["showcase-requested-example"] = identity
    st.session_state["showcase-scroll"] = True
    st.session_state["showcase-preview-open"] = True
    st.switch_page(
        st.Page(render_workspace, title="任务总览", icon=":material/workspaces:", default=True)
    )


def load_tasks() -> tuple[list[IntakeSession], int]:
    root = config.PROJECT_ROOT / "outputs/workbench/intake"
    if not (root / "intake.sqlite").exists():
        return [], 0
    options = {"read_only": True} if runtime.DISPLAY_ONLY else {}
    return IntakeService(root, **options).list_sessions_tolerant()


def _short_run_ids(runs: pd.DataFrame) -> dict[str, str]:
    """Keep short prefixes distinct among all known runs, not only the visible three."""
    if "run_id" not in runs:
        return {}
    identities = {
        value.strip() for value in runs["run_id"] if isinstance(value, str) and value.strip()
    }
    prefixes = distinct_run_id_prefixes(identities)
    visible = {
        value.strip()
        for value in runs["run_id"].head(3)
        if isinstance(value, str) and value.strip()
    }
    return {identity: prefixes[identity] for identity in visible}


def _start_time(value: object) -> str:
    if not isinstance(value, (datetime, date)) or pd.isna(value):
        return "未记录"
    timestamp = pd.Timestamp(value)
    zone = timestamp.strftime("%Z") if timestamp.tzinfo else "时区未记录"
    return f"{timestamp:%Y-%m-%d %H:%M:%S}（{zone}）"


def _training_loss(row: pd.Series) -> str:
    for key in ("metrics.train_loss", "metrics.loss"):
        value = row.get(key)
        if isinstance(value, Real) and not isinstance(value, bool) and isfinite(value):
            return f"{value:.4g}"
    return "—"


def render_workspace() -> None:
    failed = False
    try:
        sessions, corrupt = load_tasks()
    except (OSError, ValueError, sqlite3.Error):
        sessions, corrupt, failed = [], 0, True
    # One read-only pass over the workbench stores for every visible task card.
    task_records = TaskRecords()
    if sessions:
        try:
            task_records = load_task_records(config.PROJECT_ROOT, sessions=sessions, read_only=True)
        except (OSError, ValueError, sqlite3.Error, TypeError):
            task_records = TaskRecords(store_errors=("training", "evaluation", "iterations"))

    with st.container(key="ts-home"):
        st.caption("业务模型后训练 · 只读展示" if runtime.DISPLAY_ONLY else "业务模型后训练")
        st.title("业务模型工作台")
        if runtime.DISPLAY_ONLY:
            render_case_summary(SHOWCASE_ROOT)
        else:
            st.write("围绕业务目标，比较现有流程，按需微调，并交付模型与证据。")
        with st.container(horizontal=True, vertical_alignment="center", gap="medium"):
            if runtime.DISPLAY_ONLY:
                walkthrough_link(key="home-demo", primary=True)
                if st.button(
                    "浏览最近创建的任务" if sessions else "查看目标与数据",
                    icon=":material/arrow_forward:",
                ):
                    open_task(sessions[0].session_id if sessions else None)
            elif not sessions:
                if st.button("创建业务任务", type="primary", icon=":material/add:"):
                    open_task()
            else:
                # A returning user continues the task they touched last; creating
                # a new one stays one click away on the same row.
                resume = resume_task(sessions)
                if resume is not None and st.button(
                    resume_label(resume),
                    type="primary",
                    icon=":material/arrow_forward:",
                    key="ts-resume-task",
                    width="stretch",
                ):
                    open_task(resume.session_id)
                if st.button(
                    "创建业务任务", icon=":material/add:", key="ts-create-task", width="stretch"
                ):
                    open_task()
            if not runtime.DISPLAY_ONLY:
                walkthrough_link(key="home-demo")
        if not runtime.DISPLAY_ONLY and sessions and (resume := resume_task(sessions)) is not None:
            state = task_state(resume, task_records, project_root=str(config.PROJECT_ROOT))
            st.caption(
                f"上次处理：{state.stage_name} · {state.label} · {resume.source.name} · {short_task_id(resume.session_id)}"
                f"（{resume.goal}）"
            )
        if runtime.DISPLAY_ONLY:
            render_local_setup()

        from ui.components.examples import render_examples
        from ui.components.showcase import render_history_summary

        render_workflow()
        render_examples(SHOWCASE_ROOT)

        from ui.showcase import R148_SOURCE, R149_SOURCE
        from ui.study_archive import ARCHIVE

        validation = SHOWCASE_ROOT / "docs/validation"
        if any((validation / name).is_file() for name in (R149_SOURCE, R148_SOURCE, ARCHIVE)):
            st.subheader("历史验证记录")
            render_history_summary(SHOWCASE_ROOT, key_prefix="home-history")
            if st.button(
                "打开历史档案",
                key="showcase-history",
                icon=":material/arrow_forward:",
            ):
                st.switch_page("views/08_Showcase.py")
        else:
            st.caption("当前没有可展示的历史记录档案。下方实验列表仅列运行信息。")

        st.subheader("已有业务任务" if runtime.DISPLAY_ONLY else "继续业务任务")
        if runtime.DISPLAY_ONLY:
            if sessions:
                recent = sessions[0]
                with st.expander("最近任务详情"):
                    st.text(f"最近创建：{recent.goal} · {short_task_id(recent.session_id)}")
        else:
            st.caption("从已有目标与数据接着做，方案、训练与后续判断都保留在任务里。")
        if failed:
            st.error("任务列表暂不可读，请检查本地任务存储；当前无法判断有哪些任务。")
        else:
            if corrupt:
                st.warning(f"有 {corrupt} 个任务快照暂不可读，其余任务仍可继续。")
            if not sessions:
                with st.container(border=True, key="ts-empty-tasks"):
                    st.markdown("**先说业务目标，再看数据**")
                    if runtime.DISPLAY_ONLY:
                        st.write("暂无可浏览的任务。可在上方体验虚构演示，或下载示例在本地开始。")
                    else:
                        st.write(
                            "提供一个业务目标和 CSV、Excel 或 JSONL 原始资料，从真实样例预览开始。"
                        )
            else:
                query = (
                    st.text_input(
                        "筛选业务任务",
                        placeholder="按业务目标或文件名查找",
                        label_visibility="collapsed",
                    )
                    if len(sessions) > 4
                    else ""
                )
                filtered = [
                    s
                    for s in sessions
                    if query.casefold() in f"{s.goal} {s.source.name}".casefold()
                ]
                if not filtered:
                    st.info("没有匹配的任务，试试其他业务目标或文件名。")
                else:
                    number = (
                        st.selectbox("任务页码", range(1, (len(filtered) + 3) // 4 + 1))
                        if len(filtered) > 4
                        else 1
                    )
                    for session in filtered[(number - 1) * 4 : number * 4]:
                        state = task_state(
                            session, task_records, project_root=str(config.PROJECT_ROOT)
                        )
                        with st.container(border=True, key=f"ts-task-{session.session_id}"):
                            content, action = st.columns([5, 1.25], vertical_alignment="center")
                            with content:
                                st.html(
                                    f'<div class="ts-task-heading"><h3>{escape(session.goal)}</h3>'
                                    f'<span class="ts-badge {"attention" if state.attention else ""}">{escape(state.label)}</span></div>'
                                )
                                scope = "样例" if session.source.scope == "sample" else "全量资料"
                                st.caption(
                                    f"{session.source.name} · {len(session.source.rows)} 条{scope} · {short_task_id(session.session_id)}"
                                )
                                if runtime.DISPLAY_ONLY and (
                                    note := snapshot_note(session.source, SHOWCASE_ROOT)
                                ):
                                    st.caption(note)
                                st.caption(state.stage_name)
                                st.write(state.hint)
                            with action:
                                if st.button(
                                    "浏览任务" if runtime.DISPLAY_ONLY else "继续任务",
                                    key=f"open-{session.session_id}",
                                    width="stretch",
                                ):
                                    open_task(session.session_id)

        st.subheader("最近实验与验证记录")
        st.caption("运行结果与业务达标分别判断；完整参数、曲线和证据在实验记录中查看。")
        try:
            from ui.queries import fetch_runs

            if runtime.DISPLAY_ONLY:
                from ui.public_display_tracking import (
                    fetch_runs as fetch_public_runs,
                )
                from ui.public_display_tracking import public_display_database
                from ui.tracking_readonly import inspect_tracking_uri

                display_database = public_display_database(
                    config.MLFLOW_TRACKING_URI, config.PROJECT_ROOT
                )
                tracking_state = (
                    "public_sqlite"
                    if display_database is not None
                    else inspect_tracking_uri(config.MLFLOW_TRACKING_URI)
                )
            else:
                tracking_state = "ready"
                display_database = None
            if tracking_state == "public_sqlite" and display_database is not None:
                all_runs = fetch_public_runs(display_database)
            elif tracking_state == "ready":
                all_runs = fetch_runs(config.MLFLOW_TRACKING_URI)
            else:
                all_runs = pd.DataFrame()
            runs = all_runs.head(3)
        except Exception:
            st.warning("实验记录暂不可读，请到实验记录页检查数据连接。")
        else:
            if runs.empty:
                st.caption("暂无实验记录。完成数据核验并启动训练后，运行记录会出现在这里。")
            else:
                rows = []
                short_ids = _short_run_ids(all_runs)
                for _, row in runs.iterrows():
                    run_id = row.get("run_id")
                    name = row.get("tags.mlflow.runName")
                    source = row.get("tags.evidence.source")
                    rows.append(
                        {
                            "记录": name.strip()
                            if isinstance(name, str) and name.strip()
                            else "未命名运行",
                            "运行 ID": short_ids.get(run_id.strip(), "未记录")
                            if isinstance(run_id, str) and run_id.strip()
                            else "未记录",
                            "开始时间": _start_time(row.get("start_time")),
                            "状态": RUN_STATUS_ZH.get(row.get("status"), row.get("status", "未知")),
                            "来源": "公开历史验证"
                            if isinstance(source, str) and source.strip()
                            else "本地实验",
                            "训练损失": _training_loss(row),
                        }
                    )
                st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
                st.page_link(
                    "views/01_Experiments.py",
                    label="查看全部实验记录",
                    query_params={"source": "runs"},
                )
