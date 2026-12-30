"""In-page installation help for the public display."""

import os
import re

import streamlit as st

REPOSITORY = "https://github.com/Bensonluo/TuneSmith"


def public_revision() -> str | None:
    # Never render arbitrary image tags, local Git state or shell fragments.
    match = re.fullmatch(
        r"(?:release-)?([0-9a-f]{7,40})", os.getenv("TUNESMITH_PUBLIC_REVISION", "")
    )
    return match[1] if match else None


def render_local_setup() -> None:
    with st.expander("在本地启动工作台", icon=":material/laptop_mac:"):
        revision = public_revision()
        if revision:
            st.markdown(
                f"使用与展示版相同的公开版本 [`{revision}`]({REPOSITORY}/tree/{revision})。"
                f"也可查看[该版本的中文快速开始]({REPOSITORY}/blob/{revision}/README.md#快速开始)。"
            )
            st.code(
                f"git clone --no-checkout {REPOSITORY}.git\ncd TuneSmith\ngit switch --detach {revision}",
                language="bash",
            )
        else:
            st.write("当前展示未标注公开版本。请向发布者确认版本，取得对应源码后进入项目根目录。")
        st.write("用 Python 3.11 或 3.12 新建虚拟环境。以下命令适用于 macOS 和 Linux。")
        st.code(
            "python3 -m venv .venv\nsource .venv/bin/activate\n"
            'python -m pip install -e ".[ui]"\npython -m streamlit run ui/app.py --server.address 127.0.0.1',
            language="bash",
        )
        st.caption(
            "Windows PowerShell 可用 `py -3.11 -m venv .venv` 创建环境，运行 `.\\.venv\\Scripts\\Activate.ps1` 激活，再执行最后两行。"
        )
        st.write(
            "打开「任务总览」体验工单分类，或在工单样例点「用这份数据开始」，选基础分析查看预览。无需密钥或模型权重。"
        )
