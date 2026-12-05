import sqlite3
import unittest
from datetime import date
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.db.database import SCHEMA_PATH, get_db
from app.main import app
from app.services.discovery import date_bounds
from app.services.ai_service import Comparison, Insights


class DiscoveryTest(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
        self.db.execute("INSERT INTO users (id, username) VALUES (1, 'test')")
        self.db.commit()
        app.dependency_overrides[get_db] = lambda: self.db
        self.addCleanup(app.dependency_overrides.pop, get_db)
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        self.addCleanup(self.db.close)
        today = date(2026, 12, 5)
        clock = patch("app.api.routes.papers.date_bounds", side_effect=lambda key: date_bounds(key, today))
        clock.start()
        self.addCleanup(clock.stop)

    @staticmethod
    def paper(source, external_id, title, published, *, abstract="", doi=None, url=None):
        if url is None:
            url = f"https://arxiv.org/abs/{external_id}" if source == "arxiv" else f"https://openalex.org/{external_id}"
        return dict(source=source, external_id=external_id, title=title, abstract=abstract,
                    published_at=published, doi=doi, url=url)

    def test_search_filters_ranks_deduplicates_then_paginates(self):
        paper = self.paper
        arxiv = [
            paper("arxiv", "2612.12345v1", "Large Language Model Safety", "2026-12-01", doi="10.1234/shared"),
            paper("arxiv", "2612.12345v2", "Large Language Model Safety", "2026-12-01"),
            paper("arxiv", "2612.54321v1", "Large Language Model Methods", "2026-12-05", url="https://example.com/wrong"),
        ]
        openalex = [
            paper("openalex", "W1", "Large Language Model Safety", "2026-12-01", doi="https://doi.org/10.1234/SHARED"),
            paper("openalex", "W2", "A benchmark", "2026-12-05", abstract="A benchmark for large language models."),
            paper("openalex", "W3", "Leadership study", "2026-12-05"),
            paper("openalex", "W4", "Large Language Model Survey", "2026-12-06"),
            paper("openalex", "W5", "Large Language Model Survey", "2026-11-28"),
            paper("openalex", "W6", "Large Language Model Survey", "2026-02-30"),
        ]
        body = dict(query="large language model", date_range="7d", page_size=1)
        with patch("app.api.routes.papers.search_arxiv", return_value=arxiv) as arxiv_mock:
            with patch("app.api.routes.papers.search_openalex", return_value=openalex):
                first = self.client.post("/api/v1/papers/search", json=body)
                second = self.client.post("/api/v1/papers/search", json={**body, "page": 2})
        self.assertEqual(first.status_code, 200)
        self.assertEqual(first.json()["total"], 2)
        best, = first.json()["items"]
        self.assertEqual(best["title"], "Large Language Model Safety")
        self.assertEqual(best["sources"], ["arxiv", "openalex"])
        self.assertIn({"term": "large language model", "field": "title"}, best["matches"])
        self.assertEqual(second.json()["items"][0]["title"], "A benchmark")
        self.assertIn({"term": "large language model", "field": "abstract"}, second.json()["items"][0]["matches"])
        self.assertEqual(arxiv_mock.call_args.args[2][0], date(2026, 11, 29))
        detail = self.client.get(f"/api/v1/papers/{best['id']}").json()
        self.assertEqual(detail["title"], best["title"])

    def test_uses_saved_interests_and_preserves_other_provider_on_failure(self):
        profile = {"fields": ["检索增强生成 RAG"], "keywords": [], "date_range": "90d"}
        self.assertEqual(self.client.put("/api/v1/profile", json=profile).status_code, 200)
        records = [self.paper("openalex", "W1", "Retrieval-augmented generation", "2026-10-01")]
        with patch("app.api.routes.papers.search_arxiv", side_effect=TimeoutError):
            with patch("app.api.routes.papers.search_openalex", return_value=records) as openalex_mock:
                result = self.client.post("/api/v1/papers/search", json={}).json()
        self.assertEqual(result["date_range"], "90d")
        self.assertIn("retrieval augmented generation", openalex_mock.call_args.args[0])
        self.assertEqual(result["count"], 1)
        self.assertEqual([error["source"] for error in result["errors"]], ["arxiv"])
        self.assertIn({"term": "retrieval augmented generation", "field": "title"}, result["items"][0]["matches"])

    def test_cnki_import_validates_and_reuses_doi(self):
        endpoint = "/api/v1/papers/import/cnki"
        record = {"title": "大语言模型调研", "doi": "10.1234/example", "published_at": "2026-12-05"}
        first = self.client.post(endpoint, json=record).json()["paper_id"]
        repeated = self.client.post(endpoint, json={**record, "doi": "https://doi.org/10.1234/EXAMPLE"})
        self.assertEqual(repeated.json()["paper_id"], first)
        self.assertEqual(self.client.post(endpoint, json={**record, "url": "javascript:void(0)"}).status_code, 422)
        self.assertEqual(self.client.post(endpoint, json={**record, "published_at": "2026-12-06"}).status_code, 422)
        result = self.client.post("/api/v1/papers/search", json={"query": record["title"], "source": "cnki"}).json()
        self.assertEqual([item["id"] for item in result["items"]], [first])
        self.assertEqual(result["items"][0]["url"], "https://doi.org/10.1234/example")

    def import_paper(self, title, abstract="Research abstract for AI Agent."):
        response = self.client.post("/api/v1/papers/import/cnki", json={
            "title": title, "abstract": abstract, "published_at": "2026-12-04"
        })
        return response.json()["paper_id"]

    def test_favorites_persist_status_and_note_on_repeated_add(self):
        paper_id = self.import_paper("Collection test")
        path = f"/api/v1/favorites/{paper_id}"
        self.assertEqual(self.client.put(path, json={}).status_code, 404)
        self.assertEqual(self.client.post(path).status_code, 200)
        self.assertEqual(self.client.put(path, json={"status": "reading", "note": "check evaluation"}).status_code, 200)
        self.client.post(path)
        favorite, = self.client.get("/api/v1/favorites").json()["items"]
        self.assertEqual((favorite["reading_status"], favorite["favorite_note"]), ("reading", "check evaluation"))
        self.assertEqual(self.client.put(path, json={"status": "unknown"}).status_code, 422)

    def test_analysis_is_validated_and_persisted(self):
        paper_id = self.import_paper("Analysis test")
        path = f"/api/v1/ai/papers/{paper_id}"
        self.assertIsNone(self.client.get(path).json()["analysis"])
        output = Insights(**dict.fromkeys(Insights.model_fields, "基于摘要的测试文本"))
        with patch("app.api.routes.ai.llm_is_configured", return_value=True):
            with patch("app.api.routes.ai.analyze_metadata", return_value=output):
                self.assertEqual(self.client.post(path).status_code, 200)
        self.assertEqual(self.client.get(path).json()["analysis"]["summary"], output.summary)
        empty_id = self.import_paper("Empty abstract", "")
        self.assertEqual(self.client.post(f"/api/v1/ai/papers/{empty_id}").status_code, 422)

    def test_comparison_validates_ids_and_preserves_requested_order(self):
        first, second = self.import_paper("First sample"), self.import_paper("Second sample")
        request = "/api/v1/ai/compare"
        self.assertEqual(self.client.post(request, json={"paper_ids": [first, first]}).status_code, 422)
        cells = dict.fromkeys(("question", "method", "innovation", "datasets", "limitations"), "摘要未说明")
        output = Comparison.model_validate({"synthesis": "结果", "papers": [
            {"id": second, **cells}, {"id": first, **cells}
        ]})
        with patch("app.api.routes.ai.llm_is_configured", return_value=True):
            with patch("app.api.routes.ai.analyze_metadata", return_value=output):
                response = self.client.post(request, json={"paper_ids": [first, second]})
                self.assertEqual([paper["id"] for paper in response.json()["papers"]], [first, second])
                self.assertEqual(self.client.post(request, json={"paper_ids": [first, 999]}).status_code, 404)

    def test_recommendation_falls_back_and_identifies_semantic_mode(self):
        paper_id = self.import_paper("AI Agent recommendations")
        self.client.put("/api/v1/profile", json={"fields": ["AI Agent"]})
        path = "/api/v1/papers/recommendations"
        with patch("app.api.routes.papers.PAPERRADAR_SEMANTIC", True):
            with patch("app.api.routes.papers.semantic_rank", side_effect=RuntimeError):
                result = self.client.get(path).json()
                self.assertEqual(result["mode"], "keywords")
                self.assertEqual(result["items"][0]["id"], paper_id)
            with patch("app.api.routes.papers.semantic_rank", return_value=[{"id": paper_id, "similarity": 0.8}]):
                self.assertEqual(self.client.get(path).json()["mode"], "semantic")
