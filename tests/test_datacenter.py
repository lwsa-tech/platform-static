"""Run with: python3 -m unittest discover -s tests (requires jsonschema)."""
import json
from pathlib import Path
import unittest

from jsonschema import Draft7Validator


def service(**extra):
    return {"services": [{"name": "web", "image": "nginx:1.27", "plan": "pico", **extra}]}


class DatacenterTest(unittest.TestCase):
    """The keys of the data-centre link: ingress.from, ingress.internalHosts and datacenter.egress."""

    @classmethod
    def setUpClass(cls):
        schema = json.loads((Path(__file__).resolve().parents[1] / "schemas/blueprint.json").read_text())
        Draft7Validator.check_schema(schema)
        cls.validator = Draft7Validator(schema)

    def test_blueprints_without_the_new_keys_stay_valid(self):
        self.validator.validate(service())
        self.validator.validate(service(ingress={"enabled": True, "hosts": ["app.example.com"]}))

    def test_ingress_from(self):
        for entrances in (["internet"], ["datacenter"], ["internet", "datacenter"], ["datacenter", "internet"]):
            with self.subTest(entrances=entrances):
                self.validator.validate(service(ingress={"enabled": True, "from": entrances}))

    def test_ingress_from_rejections(self):
        for entrances in ([], ["vpn"], ["internet", "internet"], "datacenter", [True], None, ["internet", "vpn"]):
            with self.subTest(entrances=entrances):
                self.assertFalse(self.validator.is_valid(service(ingress={"enabled": True, "from": entrances})))

    def test_ingress_from_works_with_the_other_ingress_keys(self):
        self.validator.validate(service(ingress={
            "enabled": True,
            "from": ["internet", "datacenter"],
            "hosts": ["app.example.com"],
            "sourceRanges": ["10.250.0.0/24"],
            "paths": [{"path": "/api", "service": "bff"}],
        }))

    def test_ingress_internal_hosts(self):
        for names in (["app.corp.example.com"], ["app.corp.example.com", "legacy-app.corp.example.com"], ["a.b"], []):
            with self.subTest(names=names):
                self.validator.validate(service(ingress={"enabled": True, "from": ["datacenter"], "internalHosts": names}))
        # Beside the public custom names, each on its own entrance.
        self.validator.validate(service(ingress={
            "enabled": True,
            "from": ["internet", "datacenter"],
            "hosts": ["app.example.com"],
            "internalHosts": ["app.corp.example.com"],
            "sourceRanges": ["10.250.0.0/24"],
        }))

    def test_ingress_internal_hosts_rejections(self):
        # Exact, lower-case DNS names only: no wildcard, no scheme, no path, no single label.
        for names in (["*.corp.example.com"], ["https://app.corp.example.com"], ["app.corp.example.com/api"], ["intranet"],
                      ["App.Corp.Example.com"], ["app.corp.example.com."], ["app.corp.example.com", "app.corp.example.com"],
                      "app.corp.example.com", [True], None):
            with self.subTest(names=names):
                self.assertFalse(self.validator.is_valid(service(ingress={"enabled": True, "from": ["datacenter"], "internalHosts": names})))

    def test_datacenter_egress(self):
        for declaration in ({}, {"egress": True}, {"egress": False}):
            with self.subTest(declaration=declaration):
                self.validator.validate({**service(), "datacenter": declaration})

    def test_datacenter_rejections(self):
        for declaration in (None, True, {"egress": "yes"}, {"ingress": True}, {"egress": True, "cidrs": ["10.0.0.0/8"]}):
            with self.subTest(declaration=declaration):
                self.assertFalse(self.validator.is_valid({**service(), "datacenter": declaration}))

    def test_datacenter_is_a_blueprint_key_not_a_service_key(self):
        self.assertFalse(self.validator.is_valid(service(datacenter={"egress": True})))


if __name__ == "__main__":
    unittest.main()
