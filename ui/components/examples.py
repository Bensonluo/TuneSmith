"""Browsable fictional examples, with an explicit hand-off to a new local task."""

from __future__ import annotations

from html import escape
from pathlib import Path

import pandas as pd
import streamlit as st

from ui import config, runtime


def _preview_example(identity: str) -> None:
    st.session_state["showcase-scroll"] = True
    st.session_state["showcase-example"] = identity
    st.session_state["showcase-last-example"] = identity
    st.session_state["showcase-preview-open"] = True


def render_examples(root: Path) -> None:
    from ui.showcase import example_tasks_tolerant

    requested = st.session_state.pop("showcase-requested-example", None)
    scroll = st.session_state.pop("showcase-scroll", False)
    try:
        examples, unavailable = example_tasks_tolerant(root)
    except (OSError, ValueError):
        st.warning("示例数据暂不可读，请检查示例资料。")
        return
    if unavailable:
        names = "、".join(item["title"] for item in unavailable)
        message = f"示例数据暂不可读：{names}。"
        if examples:
            message += "其余示例仍可浏览。"
        st.warning(message)
    if not examples:
        st.caption("当前没有可用的示例资料。可在本地工作台创建自己的业务任务。")
        return

    by_id = {example["id"]: example for example in examples}
    if requested and requested in by_id:
        st.session_state["showcase-example"] = requested
        st.session_state["showcase-last-example"] = requested
    elif requested:
        st.warning("本次演示的样例暂不可读，请在下方选择其他数据。")
        st.session_state["showcase-preview-open"] = False
        scroll = False
    if st.session_state.get("showcase-example") not in by_id:
        last_example = st.session_state.get("showcase-last-example")
        chosen = last_example if last_example in by_id else next(iter(by_id))
        st.session_state["showcase-example"] = chosen
        st.session_state["showcase-last-example"] = chosen

    st.subheader("从一份具体的数据开始")
    st.caption(
        "预览并下载虚构样例。创建任务请使用本地工作台。"
        if runtime.DISPLAY_ONLY
        else "先看不同任务的输入与输出，再带着自己的业务数据开始。"
    )
    for column, example in zip(st.columns(len(examples), gap="medium"), examples, strict=True):
        with column, st.container(border=True, key=f"ts-example-{example['id']}"):
            st.html(
                f'<div class="ts-example-kind {escape(example["id"])}">'
                f'<span class="ts-example-dot"></span>{escape(example["title"])}</div>'
            )
            st.markdown(f"### {example['goal']}")
            selected = (
                st.session_state.get("showcase-preview-open", False)
                and st.session_state["showcase-example"] == example["id"]
            )
            st.button(
                "当前预览" if selected else "预览数据",
                key=f"showcase-preview-{example['id']}",
                type="primary" if selected else "secondary",
                width="stretch",
                icon=":material/table_view:",
                on_click=_preview_example,
                args=(example["id"],),
            )
            if selected:
                st.markdown("[前往已选数据 ↓](#example-data)")
            row = example["rows"][0]
            input_text = " · ".join(str(row.get(name, "")) for name in example["input_columns"])
            answer = str(row.get(example["target_column"], ""))
            st.html(
                '<div class="ts-example-pair"><span>输入示例</span>'
                f'<p>{escape(input_text)}</p><div class="ts-example-arrow">↓</div>'
                f'<span>期望答案</span><p class="ts-example-answer">{escape(answer)}</p></div>'
            )
            st.caption(f"虚构示例 · {example['row_count']} 条样例 · CSV")
            if runtime.DISPLAY_ONLY:
                continue
            if runtime.action_button(
                "用这份数据开始",
                key=f"showcase-create-{example['id']}",
                width="stretch",
                icon=":material/arrow_forward:",
                help="在本地创建新任务，从业务分析与预览核对开始。",
            ):
                from src.workbench.intake_service import IntakeService
                from ui.components.workspace import open_task

                try:
                    service = IntakeService(config.PROJECT_ROOT / "outputs/workbench/intake")
                    session = service.create(
                        example["goal"],
                        example["name"],
                        example["bytes"],
                        data_description=example["description"],
                    )
                except (OSError, ValueError) as exc:
                    st.error(f"创建示例任务失败：{exc}")
                else:
                    open_task(session.session_id)

    st.subheader("示例数据预览", anchor="example-data")
    with st.expander("原始示例数据与下载", key="showcase-preview-open", on_change="rerun"):

        def remember_example() -> None:
            # Widget state is removed when leaving the page; retain the user's
            # selection separately so a navigation back opens the same CSV.
            st.session_state["showcase-last-example"] = st.session_state["showcase-example"]
            st.session_state["showcase-preview-open"] = True

        selected = st.selectbox(
            "示例数据",
            list(by_id),
            format_func=lambda item: by_id[item]["title"],
            key="showcase-example",
            on_change=remember_example,
        )
        example = by_id[selected]
        st.caption(example["description"])
        columns = [*example["input_columns"], example["target_column"]]
        frame = pd.DataFrame(example["rows"])
        frame = frame[columns + [field for field in frame if field not in columns]]
        first = frame.iloc[0]
        st.html(
            '<div class="ts-first-row"><span>首条输入</span><p>'
            + escape(" · ".join(str(first[field]) for field in example["input_columns"]))
            + "</p><span>期望答案</span><p>"
            + escape(str(first[example["target_column"]]))
            + "</p></div>"
        )
        st.dataframe(frame, hide_index=True, width="stretch")
        st.download_button(
            "下载原始 CSV",
            data=example["bytes"],
            file_name=example["name"],
            mime="text/csv",
            key="showcase-example-download",
            icon=":material/download:",
        )
        if runtime.DISPLAY_ONLY:
            st.caption("可在本地工作台使用这份数据开始；此处只读浏览。")
    if scroll:
        # Streamlit reuses identical HTML across reruns. Only a server-side
        # integer changes here, so consecutive preview requests each move focus.
        request = st.session_state.get("preview-scroll-count", 0) + 1
        st.session_state["preview-scroll-count"] = request
        st.html(
            f'<script data-preview="{request:d}">'
            """
            requestAnimationFrame(() => {
              const heading = document.getElementById("example-data");
              if (!heading) return;
              heading.tabIndex = -1;
              heading.focus({preventScroll: true});
              heading.scrollIntoView({block: "start", behavior: "instant"});
            });
            </script>""",
            unsafe_allow_javascript=True,
        )


def render_mapping_example(root: Path) -> None:
    from ui.showcase import example_tasks_tolerant

    examples, _ = example_tasks_tolerant(root)
    if not examples:
        st.warning("示例数据暂不可读。")
        return
    st.subheader("从原始字段到训练样例")
    by_id = {example["id"]: example for example in examples}
    identity = st.selectbox(
        "选择字段映射示例", list(by_id), format_func=lambda item: by_id[item]["title"]
    )
    example = by_id[identity]
    inputs = example["input_columns"]
    target = example["target_column"]
    st.write(example["goal"])
    st.caption(f"模型输入 · {'、'.join(inputs)}　　期望答案 · {target}")
    if identity == "classification":
        st.write(
            "首次咨询时还不知道处理结果。把它放进输入会让模型提前看到事后信息，所以只使用客户描述。"
        )
    st.table([{name: row[name] for name in (*inputs, target)} for row in example["rows"][:3]])
    st.caption(
        f"仅展示同一份虚构 CSV 的前 {min(example['row_count'], 3)} 条，共 {example['row_count']} 条。未执行转换或生成训练集。"
    )
