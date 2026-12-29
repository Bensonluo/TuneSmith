"""Fictional, browser-only walkthrough. Never opens a workbench store."""

import streamlit as st

from ui import runtime

SETUP = "https://github.com/Bensonluo/TuneSmith#-quick-start"


def walkthrough_link(*, key: str, primary: bool = False) -> None:
    if st.button(
        "体验工单分类演示",
        icon=":material/play_circle:",
        key=key,
        type="primary" if primary else "secondary",
    ):
        st.switch_page("views/08_Showcase.py", query_params={"view": "demo"})


def render_walkthrough() -> None:
    st.subheader("售后工单该交给谁？")
    st.caption("虚构演示 · 只演示判断过程。选择仅在本页生效，不训练模型，也不保存决定。")
    st.html(
        '<nav class="ts-evidence-links" aria-label="虚构演示步骤">'
        '<a href="#ts-demo-problem" target="_self">问题与样本</a>'
        '<a href="#ts-demo-rule" target="_self">规则表现</a>'
        '<a href="#ts-demo-decision" target="_self">选择与交付</a></nav>'
    )
    with st.container(border=True, key="ts-walkthrough"):
        st.html('<div id="ts-demo-problem"></div>')
        st.markdown("**01　明确问题**")
        st.write("客户第一次留言时，把工单分给质量组或物流组。分错组会多一次转交。")
        st.markdown("**02　核对输入与答案**")
        st.write(
            "客户说「杯子破损」，期望分给质量组。接单时还不知道处理结果，不能把「补发」作为输入。"
        )
        st.html('<div id="ts-demo-rule"></div>')
        st.markdown("**03　试一条现有规则**")
        st.write("假设提到「快递」就分给物流组，其他留言都交给质量组。")
        rows = []
        for message, expected in (("杯子破损", "质量"), ("快递丢失", "物流"), ("延迟送达", "物流")):
            actual = "物流" if "快递" in message else "质量"
            rows.append(
                {
                    "客户留言": message,
                    "规则分组": actual,
                    "期望分组": expected,
                    "结果": "一致" if expected == actual else "需转交",
                }
            )
        st.table(rows)
        st.html('<div id="ts-demo-decision"></div>')
        st.markdown("**04　怎样处理「延迟送达」这次误分？**")
        choice = st.radio(
            "选择一种处理方式，看看接下来需要哪些证据",
            ("先改规则", "补充样本", "小规模试训"),
            key="demo-choice",
        )
        if choice == "先改规则":
            st.write(
                "把「送达」加入规则，再用相同的开发题检查误分和新增错误。如果已满足转交成本要求，就保留规则。"
            )
        elif choice == "补充样本":
            st.write(
                "收集更多延迟和破损的独立工单。核对标签，按工单分组，留出未参与调整的测试题，再决定是否试训。"
            )
        else:
            st.write(
                "先定下可接受的误分和复核成本，再在相同开发题上比较规则、基础模型与试训模型。重点检查哪些原本正确的工单分错了。"
            )
        st.markdown("**05　验收与交付**")
        st.write(
            "交接时写清选了什么、依据和风险。若采用模型，还要独立验收，并单独核对实际导出文件。"
        )
        st.caption("以上三条例子只说明方法，无法证明业务效果。演示没有生成实验或验收记录。")
        st.html('<a href="#ts-demo-problem" target="_self">返回业务问题 ↑</a>')
    if runtime.DISPLAY_ONLY:
        st.markdown(f"想用自己的数据验证？[在本地启动 TuneSmith]({SETUP})")
    else:
        st.caption("可在示例数据中选择「用这份数据开始」，从核对字段创建独立任务。")
