"""Fictional, read-only walkthrough using exactly the downloadable ticket sample."""

from dataclasses import dataclass
from html import escape
from pathlib import Path

import streamlit as st

from src.workbench.demo_task import demo_sample, is_demo_session, parse_demo_sample
from src.workbench.intake_models import SampleSource
from ui import runtime
from ui.components.local_setup import render_local_setup


@dataclass(frozen=True)
class Ticket:
    message: str
    expected: str

    @property
    def original(self) -> str:
        return "物流" if "快递" in self.message else "质量"

    @property
    def revised(self) -> str:
        return "物流" if "送达" in self.message else self.original

    @property
    def outcome(self) -> str:
        if self.original == self.revised:
            return "一致" if self.expected == self.original else "仍误分"
        return "已纠正" if self.expected == self.revised else "新增误分"


def tickets(root: Path) -> list[Ticket]:
    sample = demo_sample(root)
    if not sample:
        return []
    try:
        rows = parse_demo_sample(sample[1])
    except ValueError:
        return []
    if any(row["类别"] not in {"物流", "质量"} for row in rows):
        return []
    return [Ticket(row["客户描述"], row["类别"]) for row in rows]


def snapshot_note(source: SampleSource, root: Path) -> str:
    sample = demo_sample(root)
    if sample and source.name == sample[0]:
        if is_demo_session(source.digest, root):
            return "此任务使用当前下载样例。演示中的选择不会改变任务。"
        if rows := tickets(root):
            return f"这是独立保存的 {len(source.rows)} 条任务快照，与当前下载的 {len(rows)} 条同名工单样例内容不同。"
    return ""


def walkthrough_link(*, key: str, primary: bool = False) -> None:
    if st.button(
        "体验工单分类演示",
        icon=":material/play_circle:",
        key=key,
        type="primary" if primary else "secondary",
    ):
        st.switch_page("views/08_Showcase.py", query_params={"view": "demo"})


def render_case_summary(root: Path) -> None:
    rows = tickets(root)
    example = next((row for row in rows if row.outcome == "已纠正"), None)
    if not example:
        st.write("从客户的第一条留言判断工单去向。先看规则能解决多少误分，再决定是否训练。")
        return
    before = sum(row.original == row.expected for row in rows)
    after = sum(row.revised == row.expected for row in rows)
    st.html(
        '<div class="ts-case"><div><span>售后分单 · 虚构样例</span>'
        f"<h3>「{escape(example.message)}」为何被分给了{example.original}组？</h3>"
        f"<p>加上「送达」后，这条工单转给{example.revised}组。还需要训练吗？</p></div>"
        f"<div><span>首次分组正确</span><strong>{before}/{len(rows)} → {after}/{len(rows)}</strong></div></div>"
    )


def _comparison(rows: list[Ticket]) -> None:
    changes = ""
    for row in rows:
        result = row.outcome
        style = "fixed" if result == "已纠正" else ("miss" if result != "一致" else "")
        prediction = f"{row.original} → {row.revised}"
        changes += (
            f'<tr><th scope="row">{escape(row.message)}</th><td>{row.expected}</td>'
            f'<td>{prediction}</td><td class="{style}">{result}</td></tr>'
        )
    st.html(
        '<table class="ts-rules" aria-label="逐条核对工单"><thead><tr><th>客户留言</th>'
        f"<th>期望</th><th>原规则 → 新规则</th><th>结果</th></tr></thead><tbody>{changes}</tbody></table>"
    )


def render_walkthrough(root: Path) -> None:
    st.subheader("售后工单该交给谁？")
    st.caption("虚构演示 · 只演示判断过程。选择仅在本页生效，不训练模型，也不保存决定。")
    rows = tickets(root)
    if not rows:
        st.warning("工单样例缺失或格式不匹配，暂时无法计算规则结果。可继续浏览其他示例。")
        return
    wrong = [r for r in rows if r.original != r.expected]
    remaining = [r for r in rows if r.revised != r.expected]
    fixed = sum(r.outcome == "已纠正" for r in rows)
    new = sum(r.outcome == "新增误分" for r in rows)
    st.markdown("**01　先看现有规则**")
    st.write(
        "首次留言提到「快递」就分给物流组，其他交给质量组。处理结果要到事后才知道，不能用来分组。"
        f"用下载样例的全部 {len(rows)} 条工单核对，原规则分错 {len(wrong)} 条。"
    )
    if wrong:
        st.text("误分留言　" + "、".join(r.message for r in wrong))
    choice = st.radio(
        "02　下一步怎么做？",
        ("先改规则", "补充样本", "小规模试训"),
        horizontal=True,
        key="demo-choice",
    )
    if choice == "先改规则":
        st.write("把「送达」加入规则，逐条核对新旧分组。")
        st.markdown(f"**纠正 {fixed} 条　·　新增误分 {new} 条　·　仍需转交 {len(remaining)} 条**")
        _comparison(rows)
        if remaining:
            st.text("待处理　" + "、".join(r.message for r in remaining))
        decision = "先复核新增错误，暂不采用改动。" if new else "保留为候选规则，先不试训。"
        next_step = (
            "用没参与改规则的新工单验证，包括「已送达但有破损」这类反例，再看转交成本能否接受。"
        )
    elif choice == "补充样本":
        st.write("围绕误分找同类表达，再补容易混淆的反例。下面是待收集的方向，不计入现有样本。")
        for row in wrong:
            st.text(f"「{row.message}」 → 收集其他说法，由人工复核是否应归入{row.expected}组。")
        st.write(
            "还要覆盖提到快递的质量投诉。按原工单分组，留出未参与调整的测试题，避免同一问题跨组重复。"
        )
        decision = "先补数据，暂停调整规则。"
        next_step = (
            "分别核对两组的答案和覆盖范围，再用固定开发题比较。尚未收到新样本，分组结果没有更新。"
        )
    else:
        st.write("比较规则、基础模型和试训模型需要相同开发题。现在只有规则结果，不能判断训练收益。")
        st.markdown(
            "- 已有 · 客户留言、期望分组与原规则结果\n"
            "- 待准备 · 按工单独立划分的训练、开发与验收数据\n"
            "- 待约定 · 误分上限、人工复核预算与停止条件\n"
            "- 待验证 · 基础模型对照、设备容量与试训成本"
        )
        decision = "试训条件尚不齐备。"
        next_step = "先完成基础模型对照。若仍有值得解决的差距，再小规模试训，逐项复查新增错误。"
    st.markdown(f"**03　建议交接的决定**　{decision}")
    st.write(next_step)
    st.caption(
        "虚构样例仅用于说明方法，无法证明业务效果。采用模型前还要独立验收并核对实际导出文件。"
    )
    if runtime.DISPLAY_ONLY:
        render_local_setup()
    else:
        st.caption("可在示例数据中选择「用这份数据开始」，从核对字段创建独立任务。")
