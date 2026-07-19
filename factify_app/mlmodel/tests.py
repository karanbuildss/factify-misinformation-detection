from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import resolve, reverse

from . import views
from .claim_evidence import detect_claim_evidence
from .domain_classifier import keyword_domain_fallback
from .evidence_retrieval import (
    align_rating_with_input_claim,
    calculate_evidence_score,
    classify_rating,
    retrieve_external_evidence,
)
from .fusion import (
    calculate_graph_score,
    calculate_hybrid_score,
    get_final_label,
    run_hybrid_fusion,
)
from .models import PredictionRecord


class PredictionRecordModelTests(TestCase):
    def test_prediction_record_string_contains_label_confidence_and_text(self):
        record = PredictionRecord.objects.create(
            input_text="COVID vaccines contain microchips.",
            predicted_label="misinformation",
            confidence=0.98765,
            accurate_probability=0.01,
            misinformation_probability=0.99,
        )

        text = str(record)

        self.assertIn("misinformation", text)
        self.assertIn("0.9877", text)
        self.assertIn("COVID vaccines contain microchips", text)


class FusionFunctionTests(TestCase):
    def test_graph_score_increases_for_high_risk_health_claim(self):
        graph_score = calculate_graph_score(
            text="COVID vaccines contain microchips for government tracking.",
            domain="Healthcare",
            entities=[
                {"name": "COVID-19"},
                {"name": "Vaccine"},
                {"name": "Microchip"},
            ],
            lime_explanation=[
                {"word": "microchips", "weight": 0.30, "direction": "supports"},
            ],
        )

        self.assertGreater(graph_score, 0.4)
        self.assertLessEqual(graph_score, 1.0)

    def test_hybrid_score_uses_bert_and_graph_when_no_optional_signals(self):
        score = calculate_hybrid_score(
            bert_misinformation_probability=0.8,
            graph_score=0.5,
        )

        self.assertAlmostEqual(score, 0.71)

    def test_claim_evidence_override_can_force_known_false_claim_above_threshold(self):
        result = run_hybrid_fusion(
            text="The COVID vaccine changes your DNA.",
            bert_misinformation_probability=0.1,
            domain="Healthcare",
            entities=[{"name": "Vaccine"}, {"name": "DNA"}],
            lime_explanation=[],
            claim_evidence={
                "matched": True,
                "label": "misinformation",
                "score": 0.95,
                "theme": "vaccine_dna_alteration",
            },
        )

        self.assertEqual(result["final_label"], "misinformation")
        self.assertGreaterEqual(result["hybrid_score"], 0.72)

    def test_final_label_threshold(self):
        self.assertEqual(get_final_label(0.49), "accurate")
        self.assertEqual(get_final_label(0.50), "misinformation")


class ClaimDomainAndEvidenceUtilityTests(TestCase):
    def test_claim_evidence_detects_vaccine_dna_theme(self):
        evidence = detect_claim_evidence(
            "The COVID vaccine changes your DNA as computer programs it."
        )

        self.assertTrue(evidence["matched"])
        self.assertEqual(evidence["theme"], "vaccine_dna_alteration")
        self.assertEqual(evidence["label"], "misinformation")

    def test_claim_evidence_returns_no_match_for_general_text(self):
        evidence = detect_claim_evidence("Students are preparing for final exams.")

        self.assertFalse(evidence["matched"])
        self.assertEqual(evidence["score"], 0.0)

    def test_keyword_domain_fallback_detects_healthcare(self):
        result = keyword_domain_fallback(
            "People are getting sick during the ongoing pandemic."
        )

        self.assertEqual(result["domain"], "Healthcare")
        self.assertEqual(result["source"], "keyword_fallback")

    def test_rating_classification_and_evidence_score(self):
        self.assertEqual(classify_rating("False"), "contradicts_claim")
        self.assertEqual(classify_rating("True"), "supports_claim")

        score, stance = calculate_evidence_score(
            [
                {
                    "source_type": "Google Fact Check",
                    "stance": "contradicts_claim",
                }
            ]
        )

        self.assertEqual(score, 0.88)
        self.assertEqual(stance, "external_evidence_contradicts_claim")

    def test_loose_fact_check_match_is_not_treated_as_direct_contradiction(self):
        stance, relevance_score = align_rating_with_input_claim(
            rating="False",
            input_claim="Face masks can reduce the spread of respiratory droplets.",
            matched_claim="A politician shared a misleading image about school mask rules.",
            review_title="Fact-checking a viral photo of masks in schools",
        )

        self.assertEqual(stance, "reviewed")
        self.assertLess(relevance_score, 0.45)

    def test_false_rating_on_opposite_claim_supports_user_claim(self):
        stance, relevance_score = align_rating_with_input_claim(
            rating="False",
            input_claim="The moon landing was not fake.",
            matched_claim="The moon landing was fake.",
            review_title="No, the moon landing was not fake",
        )

        self.assertEqual(stance, "supports_claim")
        self.assertGreaterEqual(relevance_score, 0.45)

    def test_retrieve_external_evidence_parses_mocked_google_and_who_results(self):
        google_payload = {
            "claims": [
                {
                    "text": "COVID vaccines contain microchips.",
                    "claimant": "Social media post",
                    "claimReview": [
                        {
                            "publisher": {"name": "FactCheck.org"},
                            "title": "No microchips in COVID vaccines",
                            "textualRating": "False",
                            "url": "https://example.com/fact-check",
                        }
                    ],
                }
            ]
        }
        who_payload = {
            "value": [
                {
                    "Title": "Vaccines and immunization",
                    "UrlName": "vaccines-and-immunization",
                    "Summary": "WHO public health information about vaccines.",
                }
            ]
        }

        def fake_fetch_json(url, timeout=8):
            if "factchecktools.googleapis.com" in url:
                return google_payload, ""
            if "who.int" in url:
                return who_payload, ""
            return {}, "Unexpected URL"

        with patch.dict(
            "os.environ",
            {
                "GOOGLE_FACT_CHECK_API_KEY": "unit-test-key",
                "WHO_FACTSHEETS_URL": "https://www.who.int/api/hubs/factsheets",
            },
        ), patch("mlmodel.evidence_retrieval.fetch_json", side_effect=fake_fetch_json):
            evidence = retrieve_external_evidence(
                "COVID vaccines contain microchips.",
                domain="Healthcare",
            )

        self.assertTrue(evidence["available"])
        self.assertEqual(evidence["stance"], "external_evidence_contradicts_claim")
        self.assertEqual(evidence["score"], 0.88)
        self.assertEqual(len(evidence["sources"]), 2)
        self.assertIn("contradicts", evidence["summary"])

    def test_retrieve_external_evidence_handles_missing_google_api_key(self):
        with patch.dict("os.environ", {"GOOGLE_FACT_CHECK_API_KEY": ""}, clear=False):
            evidence = retrieve_external_evidence(
                "General non-health claim.",
                domain="General",
            )

        self.assertFalse(evidence["available"])
        self.assertEqual(evidence["stance"], "unverified")
        self.assertIn("Google Fact Check API key is not configured.", evidence["errors"])


class MLModelHelperFunctionTests(TestCase):
    def test_extract_claim_text_normalizes_extra_whitespace(self):
        claim = views.extract_claim_text("  COVID   vaccines   contain microchips.  ")

        self.assertEqual(claim, "COVID vaccines contain microchips.")

    def test_extract_entities_detects_known_health_entities(self):
        entities = views.extract_entities(
            "WHO says COVID vaccines do not alter DNA or contain microchips."
        )
        entity_names = {entity["name"] for entity in entities}

        self.assertIn("World Health Organization", entity_names)
        self.assertIn("COVID-19", entity_names)
        self.assertIn("Vaccine", entity_names)
        self.assertIn("DNA", entity_names)
        self.assertIn("Microchip", entity_names)

    def test_build_kg_preview_contains_core_nodes_and_relationships(self):
        result = {
            "label": "accurate",
            "confidence": 0.91,
            "claim_evidence": {
                "matched": True,
                "theme": "trusted_vaccine_safety_statement",
                "label": "accurate",
                "score": 0.10,
                "explanation": "Trusted health statement.",
            },
            "external_evidence": {
                "available": True,
                "summary": "WHO related public-health evidence found.",
            },
            "explanation": {
                "domain": "Healthcare",
            },
            "fusion": {
                "final_label": "accurate",
            },
        }

        preview = views.build_kg_preview(
            "WHO recommends vaccination to reduce severe disease.",
            result,
        )

        node_names = {node["name"] for node in preview["nodes"]}
        relationship_names = {
            relationship["relation"]
            for relationship in preview["relationships"]
        }

        self.assertIn("UserInputPost", node_names)
        self.assertIn("ExtractedClaim", node_names)
        self.assertIn("HealthcareDomain", node_names)
        self.assertIn("HybridFusionDecision", node_names)
        self.assertIn("RealtimeExternalEvidence", node_names)
        self.assertIn("HAS_CLAIM", relationship_names)
        self.assertIn("HAS_FUSION_DECISION", relationship_names)
        self.assertIn("USES_EXTERNAL_EVIDENCE", relationship_names)

    def test_build_ontology_mapping_includes_fusion_and_evidence_mapping(self):
        result = {
            "label": "misinformation",
            "confidence": 0.96,
            "misinformation_probability": 0.96,
            "claim_evidence": {
                "matched": True,
                "theme": "vaccine_microchip_tracking",
                "label": "misinformation",
                "score": 0.97,
            },
            "external_evidence": {
                "available": True,
                "stance": "external_evidence_contradicts_claim",
                "score": 0.88,
            },
            "explanation": {
                "domain": "Healthcare",
            },
            "fusion": {
                "graph_score": 0.70,
                "hybrid_score": 0.91,
                "final_label": "misinformation",
            },
        }

        mapping = views.build_ontology_mapping(result)

        self.assertIn("SocialMediaPost -> hasClaim -> ExtractedClaim", mapping)
        self.assertIn("InformationLabel -> hasFusionDecision -> HybridFusion", mapping)
        self.assertIn(
            "ExtractedClaim -> hasClaimEvidence -> vaccine_microchip_tracking",
            mapping,
        )
        self.assertIn(
            "ExtractedClaim -> checkedAgainst -> RealtimeExternalEvidence",
            mapping,
        )


class MLModelViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="prediction-user",
            password="test-password",
        )
        self.record = PredictionRecord.objects.create(
            input_text="COVID vaccines contain microchips.",
            predicted_label="misinformation",
            confidence=0.99,
            accurate_probability=0.01,
            misinformation_probability=0.99,
            detected_domain="Healthcare",
            kg_nodes=[
                {
                    "name": "UserInputPost",
                    "type": "SocialMediaPost",
                    "description": "COVID vaccines contain microchips.",
                }
            ],
            kg_relationships=[],
            graph_score=0.7,
            hybrid_score=0.9,
            final_label="misinformation",
        )

    def test_predict_url_resolves_to_predict_view(self):
        resolver = resolve(reverse("bert_predict"))

        self.assertEqual(resolver.func, views.predict_view)

    def test_predict_view_requires_login(self):
        response = self.client.get(reverse("bert_predict"))

        self.assertEqual(response.status_code, 302)
        self.assertIn("/admin/login/", response["Location"])

    def test_logged_in_user_can_open_prediction_page(self):
        self.client.login(username="prediction-user", password="test-password")

        response = self.client.get(reverse("bert_predict"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "mlmodel/predict.html")
        self.assertContains(response, "BERT Misinformation Prediction")

    def test_prediction_graph_api_returns_404_for_missing_record(self):
        self.client.login(username="prediction-user", password="test-password")

        response = self.client.get(
            reverse("prediction_graph_api", kwargs={"record_id": 999999})
        )

        self.assertEqual(response.status_code, 404)
        self.assertFalse(response.json()["ok"])

    def test_prediction_graph_api_returns_preview_fallback_when_neo4j_is_unavailable(self):
        self.client.login(username="prediction-user", password="test-password")

        with patch(
            "mlmodel.views.get_neo4j_driver",
            side_effect=RuntimeError("Neo4j unavailable during unit test."),
        ):
            response = self.client.get(
                reverse(
                    "prediction_graph_api",
                    kwargs={"record_id": self.record.id},
                )
            )

        payload = response.json()
        self.assertEqual(response.status_code, 200)
        self.assertFalse(payload["ok"])
        self.assertEqual(payload["source"], "preview_fallback")
        self.assertEqual(payload["nodes"], self.record.kg_nodes)
