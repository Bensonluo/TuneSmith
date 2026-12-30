"""Public, read-only experiment archive available without local models or MLflow."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import streamlit as st

from ui.components.archive_cards import render_archive_cards
from ui.components.showcase import render_history
from ui.components.walkthrough import render_walkthrough
from ui.components.workspace import SHOWCASE_ROOT, open_examples
from ui.showcase import available_history_catalog
from ui.study_archive import ARCHIVE

st.set_page_config(page_title="示例与历史 — TuneSmith", layout="wide")
st.title("示例与历史")
catalog, unavailable = available_history_catalog(SHOWCASE_ROOT)
demo_view = st.query_params.get("view") == "demo"
with st.container() if not catalog or demo_view else st.expander("体验工单分类演示 · 虚构示例"):
    render_walkthrough(SHOWCASE_ROOT)
    if st.button(
        "查看本演示的工单数据",
        key="archive-open-examples" if demo_view else "demo-open-tickets",
        icon=":material/table_view:",
    ):
        open_examples("classification")
if not demo_view and st.button(
    "返回上次浏览的样例" if st.session_state.get("showcase-last-example") else "浏览示例数据",
    key="archive-open-examples",
    icon=":material/table_view:",
):
    open_examples()

has_sources = (
    catalog
    or (SHOWCASE_ROOT / "docs/validation" / ARCHIVE).is_file()
    or any(
        (SHOWCASE_ROOT / "docs/validation" / item["sourcefile"]).is_file() for item in unavailable
    )
)
if has_sources:
    for item in unavailable:
        st.warning(f"{item['title']}：{item['message']}（{item['sourcefile']}）")

if not catalog:
    if not has_sources:
        st.caption("当前没有可读取的历史档案。上方虚构演示不计入历史记录。")
    st.caption("「目标与数据」展示独立保存的任务，数据范围可能与演示不同。")
    if st.button("打开目标与数据", key="archive-open-tasks", type="primary"):
        st.switch_page("views/07_Data_Intake.py")
    st.stop()

by_id = {item["id"]: item for item in catalog}
if st.session_state.get("archive-selection") not in by_id:
    st.session_state["archive-selection"] = next(iter(by_id))
render_archive_cards(catalog)
st.subheader("已选记录", anchor="archive-details")
selection = st.selectbox(
    "历史记录",
    list(by_id),
    format_func=lambda key: by_id[key]["title"],
    key="archive-selection",
)
selected = by_id[selection]
if selected["kind"] == "workbench_handoff":
    render_history(SHOWCASE_ROOT, key_prefix="archive")
else:
    from ui.components.study_archive import render_study

    render_study(SHOWCASE_ROOT, selection, key_prefix="archive-study")
