"""上传控件自带的英文按钮文字换成中文（R302）。

Streamlit 1.57 的 `st.file_uploader` 没有改按钮文字的参数，只能在共享样式里替换。
"""

from pathlib import Path

STYLES = (Path(__file__).resolve().parents[2] / "ui" / "styles.css").read_text()


def _rule_body(selector_head: str) -> str:
    start = STYLES.index(selector_head)
    return STYLES[start : STYLES.index("}", start)]


def test_upload_button_says_choose_file_in_chinese():
    plain = _rule_body('[data-testid="stFileUploaderDropzone"] button p {')
    after = _rule_body('[data-testid="stFileUploaderDropzone"] button p::after')
    assert "font-size:0" in plain
    assert 'content:"选择文件"' in after and "font-size" in after


def test_upload_size_limit_line_is_in_chinese():
    head = '[data-testid="stFileUploaderDropzoneInstructions"] span'
    assert "font-size:0" in _rule_body(head + " {")
    assert "content:var(--ts-upload-limit)" in _rule_body(head + "::after")


def test_upload_limit_follows_the_active_server(monkeypatch):
    from ui.components import shell

    html = []
    monkeypatch.setattr(shell.st, "html", lambda body, **kwargs: html.append(body))
    monkeypatch.setattr(shell.st, "logo", lambda *args, **kwargs: None)
    for size in (5, 500):
        monkeypatch.setattr(shell.st, "get_option", lambda name, size=size: size)
        shell.apply_shell()
        assert any(f'--ts-upload-limit:"单个文件不超过 {size}MB"' in body for body in html)
        html.clear()


def test_code_blocks_wrap_lines_on_phones():
    """R309：390px 下评测证据页的评测命令是一长行，在代码块里要横向滚动才能看全。
    窄屏时代码块改为自动换行；桌面宽度不变（命令、YAML 保持原来的对齐）。"""
    narrow = STYLES[STYLES.index("@media(max-width:640px)") :]
    body = narrow[: narrow.index("}", narrow.index("stCode"))]
    assert "pre-wrap" in body and "overflow-wrap:anywhere" in body
