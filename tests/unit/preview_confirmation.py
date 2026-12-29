"""Drive the real pairing API for synthetic fixtures that need a confirmed preview."""


def pair_preview(service, session):
    answers = {row.row_id: row.target for row in session.preview.rows if row.target is not None}
    if len(set(answers.values())) < 2:
        return
    status = service.contrast_check_status(session.session_id)
    for _ in range(2 - (status or {}).get("streak", 0)):
        question = service.start_contrast_check(session.session_id, session.revision)
        choices = {item["row_id"]: answers[item["row_id"]] for item in question["items"]}
        result = service.submit_contrast_check(session.session_id, question["check_id"], choices)
        assert result["verdict"] == "verified"


def confirm_preview(service, session, row_ids=None):
    pair_preview(service, session)
    return service.confirm(session.session_id, session.revision, row_ids)
