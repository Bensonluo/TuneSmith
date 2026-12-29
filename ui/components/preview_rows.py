"""A readable preview of the same rows the user will explicitly confirm."""

from collections.abc import Callable
from html import escape

import streamlit as st

from src.workbench.intake_models import PreviewRow


def _snippet(value: str) -> str:
    return escape(value if len(value) <= 96 else value[:60] + "…" + value[-28:])


def render_preview_rows(
    rows: list[PreviewRow], statuses: dict[str, str], answer: Callable[[PreviewRow], str]
) -> None:
    summaries = []
    for row in rows:
        issue = row.issues[0] if row.issues else ""
        summaries.append(
            '<div class="ts-preview-row" role="row">'
            f'<span role="cell">{_snippet(row.input)}</span>'
            f'<span role="cell">{_snippet(answer(row))}</span>'
            f'<span role="cell">{escape(statuses[row.status])}'
            f"{' · ' + _snippet(issue) if issue else ''}</span></div>"
        )
    st.html(
        '<div class="ts-preview-grid" role="table" aria-label="当前页输入与期望答案">'
        '<div class="ts-preview-row" role="row"><b role="columnheader">模型实际输入</b>'
        '<b role="columnheader">期望答案</b><b role="columnheader">状态</b></div>'
        + "".join(summaries)
        + "</div>"
    )
    with st.expander("查看完整输入、答案与原始记录"):
        for row in rows:
            with st.expander(f"{row.row_id} · {statuses[row.status]}", expanded=len(rows) <= 3):
                st.caption("模型实际输入")
                st.code(row.input, language=None)
                st.caption("监督答案")
                st.code(answer(row), language=None)
                for issue in row.issues:
                    st.warning(issue)
                st.json(row.original)
