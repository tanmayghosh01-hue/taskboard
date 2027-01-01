import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import create_app


@pytest.fixture
def client(tmp_path):
    return create_app(tmp_path / "test.db").test_client()


def add(client, title, **fields):
    response = client.post("/api/tasks", json={"title": title, **fields})
    assert response.status_code == 201
    return response.get_json()


def titles(client, status):
    return [t["title"] for t in client.get("/api/tasks").get_json() if t["status"] == status]


def test_page_loads(client):
    assert b"Taskboard" in client.get("/").data
    assert client.get("/app.js").status_code == 200


def test_page_is_told_to_use_the_server(client):
    assert client.get("/config.js").data == b"const USE_SERVER = true;"


def test_create_uses_defaults(client):
    task = add(client, "  Write tests  ")
    assert (task["title"], task["status"], task["priority"], task["due"]) == (
        "Write tests", "todo", "medium", None)


@pytest.mark.parametrize("body", [
    {}, [], {"title": "  "}, {"title": "x" * 121}, {"title": "a", "status": "later"},
    {"title": "a", "priority": []}, {"title": "a", "due": "2026-02-30"}, {"title": "a", "due": 5},
    {"title": "a", "position": -1}, {"title": "a", "notes": None},
])
def test_rejects_bad_input(client, body):
    response = client.post("/api/tasks", json=body)
    assert response.status_code == 400
    assert response.get_json()["error"]
    assert client.get("/api/tasks").get_json() == []


def test_edit_keeps_order(client):
    first = add(client, "A")
    add(client, "B")
    client.patch(f"/api/tasks/{first['id']}", json={"title": "A2", "status": "todo"})
    assert titles(client, "todo") == ["A2", "B"]


def test_reorder_and_move(client):
    a, b, c = (add(client, t) for t in "ABC")
    client.patch(f"/api/tasks/{c['id']}", json={"position": 0})
    assert titles(client, "todo") == ["C", "A", "B"]
    client.patch(f"/api/tasks/{a['id']}", json={"status": "done"})
    assert titles(client, "todo") == ["C", "B"]
    assert titles(client, "done") == ["A"]


def test_delete(client):
    task = add(client, "A")
    assert client.delete(f"/api/tasks/{task['id']}").status_code == 204
    assert client.delete(f"/api/tasks/{task['id']}").status_code == 404
    assert client.patch(f"/api/tasks/{task['id']}", json={"title": "x"}).status_code == 404
