"""
test_skills.py — Tests for the /skills endpoints.
"""

from __future__ import annotations

import json


def _seed_skill(repo, skill_id: str, name: str = "my-skill", version: str = "1.0",
                labels=None, description: str = "A skill"):
    labels_json = json.dumps(labels or [])
    repo.upsert(
        skill_id,
        name=name,
        version=version,
        description=description,
        labels=labels_json,
        config_json="{}",
    )
    repo.commit()


class TestListSkills:
    def test_empty(self, client):
        resp = client.get("/skills")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 0
        assert data["items"] == []

    def test_list_returns_items(self, client, skill_repo):
        _seed_skill(skill_repo, "sk1", name="alpha")
        _seed_skill(skill_repo, "sk2", name="beta")
        resp = client.get("/skills")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 2

    def test_labels_parsed_as_list(self, client, skill_repo):
        _seed_skill(skill_repo, "sk1", labels=["nlp", "search"])
        resp = client.get("/skills")
        item = resp.json()["items"][0]
        assert isinstance(item["labels"], list)
        assert "nlp" in item["labels"]

    def test_filter_by_labels(self, client, skill_repo):
        _seed_skill(skill_repo, "sk1", labels=["nlp", "search"])
        _seed_skill(skill_repo, "sk2", labels=["code"])
        resp = client.get("/skills?labels=nlp")
        data = resp.json()
        assert data["total"] == 1
        assert data["items"][0]["skill_id"] == "sk1"

    def test_filter_by_labels_multi(self, client, skill_repo):
        _seed_skill(skill_repo, "sk1", labels=["nlp"])
        _seed_skill(skill_repo, "sk2", labels=["code"])
        _seed_skill(skill_repo, "sk3", labels=["other"])
        resp = client.get("/skills?labels=nlp,code")
        data = resp.json()
        assert data["total"] == 2

    def test_pagination(self, client, skill_repo):
        for i in range(5):
            _seed_skill(skill_repo, f"sk{i}", name=f"skill-{i}")
        resp = client.get("/skills?limit=2&offset=0")
        assert len(resp.json()["items"]) == 2

    def test_config_json_parsed(self, client, skill_repo):
        repo = skill_repo
        repo.upsert("sk1", name="x", version="1", config_json='{"key": "val"}')
        repo.commit()
        resp = client.get("/skills")
        item = resp.json()["items"][0]
        assert isinstance(item["config_json"], dict)
        assert item["config_json"]["key"] == "val"


class TestGetSkill:
    def test_get_existing(self, client, skill_repo):
        _seed_skill(skill_repo, "sk1", name="my-skill")
        resp = client.get("/skills/sk1")
        assert resp.status_code == 200
        data = resp.json()
        assert data["skill_id"] == "sk1"
        assert data["name"] == "my-skill"
        assert isinstance(data["labels"], list)

    def test_get_not_found(self, client):
        resp = client.get("/skills/nonexistent")
        assert resp.status_code == 404

    def test_config_json_parsed_in_detail(self, client, skill_repo):
        # config_json parameter maps to config_schema column in DB;
        # verify the detail endpoint reads and parses it correctly.
        skill_repo.upsert("sk1", name="x", version="1", config_json='{"key": "val"}')
        skill_repo.commit()
        resp = client.get("/skills/sk1")
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data["config_json"], dict)
        assert data["config_json"]["key"] == "val"
