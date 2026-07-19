from django.apps import apps
from django.test import SimpleTestCase

from .apps import OntologyConfig
from .services import (
    FACTIFY_REQUIRED_CLASSES,
    FACTIFY_REQUIRED_DATATYPE_PROPERTIES,
    FACTIFY_REQUIRED_OBJECT_PROPERTIES,
    build_ontology_quality_report,
    get_default_ontology_path,
    get_term_table,
    load_ontology_schema,
    validate_factify_runtime_mapping,
)


class OntologyAppConfigTests(SimpleTestCase):
    def test_ontology_app_config_name(self):
        self.assertEqual(OntologyConfig.name, "ontology")

    def test_ontology_app_is_registered(self):
        config = apps.get_app_config("ontology")

        self.assertEqual(config.name, "ontology")


class OntologyServiceTests(SimpleTestCase):
    def test_default_ontology_path_exists(self):
        self.assertTrue(get_default_ontology_path().exists())

    def test_load_ontology_schema_extracts_factify_runtime_terms(self):
        schema = load_ontology_schema()

        for class_name in FACTIFY_REQUIRED_CLASSES:
            self.assertIn(class_name, schema.classes)

        for property_name in FACTIFY_REQUIRED_OBJECT_PROPERTIES:
            self.assertIn(property_name, schema.object_properties)

        for property_name in FACTIFY_REQUIRED_DATATYPE_PROPERTIES:
            self.assertIn(property_name, schema.datatype_properties)

    def test_runtime_mapping_validation_has_no_missing_terms(self):
        validation = validate_factify_runtime_mapping(load_ontology_schema())

        self.assertEqual(validation["missing_classes"], [])
        self.assertEqual(validation["missing_object_properties"], [])
        self.assertEqual(validation["missing_datatype_properties"], [])

    def test_quality_report_marks_ontology_as_factify_ready(self):
        report = build_ontology_quality_report(load_ontology_schema())

        self.assertTrue(report["is_factify_ready"])
        self.assertGreater(report["classes"], 0)
        self.assertGreater(report["object_properties"], 0)
        self.assertGreater(report["datatype_properties"], 0)

    def test_term_table_can_return_selected_terms_for_reports(self):
        table = get_term_table(
            load_ontology_schema(),
            term_names=["SocialMediaPost", "HybridFusion", "hasFusionDecision"],
        )
        names = {row["name"] for row in table}

        self.assertEqual(
            names,
            {"SocialMediaPost", "HybridFusion", "hasFusionDecision"},
        )
