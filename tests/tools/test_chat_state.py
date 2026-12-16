"""Chat state is stored in SQLite so it survives restarts."""

from tools.data import get_chat_state, set_chat_state


def test_chat_state_set_and_replace(conn, project_id):
    assert get_chat_state(conn, 5) is None
    set_chat_state(conn, 5, None, "project_name")
    assert get_chat_state(conn, 5).awaiting == "project_name"
    set_chat_state(conn, 5, project_id, None)
    s = get_chat_state(conn, 5)
    assert (s.project_id, s.awaiting) == (project_id, None)
