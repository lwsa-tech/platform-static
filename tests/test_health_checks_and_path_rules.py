"""Run with: python3 -m unittest discover -s tests (requires jsonschema)."""
import json
from pathlib import Path
import unittest

from jsonschema import Draft7Validator


def service(**extra):
    return {"services": [{"name": "web", "image": "nginx:1.27", "plan": "pico", **extra}]}


class HealthChecksAndPathRulesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        schema = json.loads((Path(__file__).resolve().parents[1] / "schemas/blueprint.json").read_text())
        Draft7Validator.check_schema(schema)
        cls.validator = Draft7Validator(schema)

    def test_blueprints_without_the_new_keys_stay_valid(self):
        self.validator.validate(service())
        self.validator.validate(service(ingress={"enabled": True, "hosts": ["app.example.com"]}))

    def test_health_check_declarations(self):
        for declaration in (
            {},
            {"enabled": False},
            {"path": "/up"},
            {"path": "/up", "restart": True},
            {"path": "/-/readiness", "restart": True, "startupSeconds": 400},
            {"restart": True, "startupSeconds": 10},
        ):
            with self.subTest(declaration=declaration):
                self.validator.validate(service(healthCheck=declaration))

    def test_health_check_rejections(self):
        for declaration in (
            None,
            {"path": "up"},
            {"startupSeconds": 5, "restart": True},
            {"startupSeconds": 7200, "restart": True},
            {"restart": "yes"},
            {"livenessPath": "/live"},
            {"periodSeconds": 5},
        ):
            with self.subTest(declaration=declaration):
                self.assertFalse(self.validator.is_valid(service(healthCheck=declaration)))

    def test_health_check_belongs_to_services_only(self):
        for key in ("cronjobs", "jobs"):
            with self.subTest(key=key):
                blueprint = {key: [{"name": "task", "image": "busybox", "plan": "pico", "healthCheck": {}}]}
                if key == "cronjobs":
                    blueprint[key][0]["schedule"] = "0 3 * * *"
                self.assertFalse(self.validator.is_valid(blueprint))

    def test_path_rules(self):
        self.validator.validate(service(ingress={
            "enabled": True,
            "paths": [{"path": "/api", "service": "bff"}, {"path": "/assets/v2", "service": "static"}],
        }))

    def test_path_rule_with_its_own_source_ranges(self):
        self.validator.validate(service(ingress={
            "enabled": True,
            "paths": [
                {"path": "/api", "service": "bff"},
                {"path": "/sidekiq", "service": "web", "sourceRanges": ["203.0.113.0/24", "10.0.0.0/8"]},
            ],
        }))

    def test_path_rule_rejections(self):
        for paths in (
            [{"path": "/api"}],
            [{"service": "bff"}],
            [{"path": "api", "service": "bff"}],
            [{"path": "/", "service": "bff"}],
            [{"path": "/api?x=1", "service": "bff"}],
            [{"path": "/api", "service": "bff", "rewrite": "/"}],
            [{"path": "/api", "service": "bff", "port": 8080}],
            [{"path": "/api", "service": "bff", "sourceRanges": []}],
            [{"path": "/api", "service": "bff", "sourceRanges": None}],
            [{"path": "/api", "service": "bff", "sourceRanges": "10.0.0.0/8"}],
            [{"path": "/api", "service": "bff", "sourceRanges": ["10.0.0.1"]}],
            [{"path": "/api", "service": "bff", "sourceRanges": ["::1/128"]}],
        ):
            with self.subTest(paths=paths):
                self.assertFalse(self.validator.is_valid(service(ingress={"enabled": True, "paths": paths})))


if __name__ == "__main__":
    unittest.main()
