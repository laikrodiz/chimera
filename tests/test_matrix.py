"""Expected controls live outside the installed workflow."""

import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "engine"))
import os

from chimera_engine import contract, install, routes, views, workflow
from chimera_engine.journal import snapshot
from chimera_engine.records import ChimeraError, Project

NON_TASK = ("review", "design", "priorities", "outcomes", "direct")
EXPECTED = {
    "feature": "",
    "product": "",
    "bug": "reproduction cause regression",
    "performance": "baseline comparison",
    "rule": "allowed denied",
    "incident": "containment recovery prevention",
    "migration": "preservation recovery",
    "document": "content",
    "process": "normal exception pilot",
    "research": "sources method findings",
    "release": "readiness authorization",
    "maintenance": "regression control",
    "refactor": "equivalence",
    "auth": "allowed denied",
    "privacy": "exclusion",
    "secrets": "exposure",
    "dependency": "dependency-review",
}
RISK = ("auth", "privacy", "secrets", "dependency", "migration")
RIGOROUS = {"incident", "migration", "release", "auth", "privacy", "secrets"}


class Routing(unittest.TestCase):
    def test_matrix(self):
        os.environ.pop("CHIMERA_REQUEST_FILE", None)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            install.init(root, "general", False)
            project = Project(root)
            tree = snapshot(project)
            j = Mock(job=None, seq=0)
            self.assertEqual(set(routes.ROUTES), set(EXPECTED) | set(NON_TASK))
            self.assertEqual(set(routes.RISKS), set(RISK))
            for route in NON_TASK:
                self.assertEqual(route in contract.READ_ONLY, route != "direct")
            for route, expected in EXPECTED.items():
                for risk in ("", *RISK):
                    with self.subTest(route=route, risk=risk):
                        job = contract.start(
                            project,
                            j,
                            dict(
                                route=route,
                                **(
                                    dict(
                                        tasks=[
                                            dict(
                                                id=k,
                                                feature=k,
                                                quote="Implement",
                                                expect=k,
                                                after=[],
                                                owns=[
                                                    "deliverables/" + k,
                                                    "tests/" + k + ".py",
                                                ]
                                                + (
                                                    ["tests/all.py"] if k == "b" else []
                                                ),
                                                check="tests/" + k + ".py",
                                            )
                                            for k in ("a", "b")
                                        ],
                                        integration=dict(
                                            expect="combined", check="tests/all.py"
                                        ),
                                    )
                                    if route == "product"
                                    else {}
                                ),
                                plan="Deliver the requested change",
                                request="Implement it",
                                owns=["deliverables/**", "tests/**"],
                                risks=[risk] if risk else [],
                            ),
                            tree,
                        )
                        mandatory = set(
                            expected.split()
                            + EXPECTED.get(risk, "").split()
                            + ["R1", "scope"]
                        )
                        self.assertTrue(mandatory <= set(job["required"]))
                        plan = bool(
                            risk
                            or route in RIGOROUS
                            or route in ("dependency", "product")
                        )
                        self.assertEqual(job["status"] == "PLAN", plan)
                        if not plan:
                            job["status"] = "REVIEW"
                            job["proof"] = {
                                "tree": contract.digest(tree),
                                "software": False,
                                "checks": {},
                                "restored": {},
                            }
                        original = workflow.packet(job, tree, True)
                        inspected = views.inspect_review(
                            dict(original), project, tree, j, job
                        )
                        for k in original.keys() - {"playbooks", "next"}:
                            self.assertEqual(inspected[k], original[k])
                        self.assertTrue(inspected["next"].endswith(original["next"]))
                        for skipped in job["required"]:
                            missing = {
                                k: "Observed" for k in job["required"] if k != skipped
                            }
                            with self.assertRaises(ChimeraError):
                                workflow.decide(
                                    j,
                                    job,
                                    tree,
                                    dict(
                                        revision=job["revision"],
                                        by="peer",
                                        verdict="pass",
                                        findings=missing,
                                    ),
                                )

    def test_all_ordered_work_pairs(self):
        from test_product import Product

        fixture = Product()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        policy = fixture.root / "chimera.yml"
        template = policy.read_text()
        for setting in ("auto", "off", "on"):
            policy.write_text(
                template.replace(
                    "independent_review: auto", "independent_review: " + setting
                )
            )
            project = Project(fixture.root.resolve())
            self.check_pairs(project, fixture, setting)

    def check_pairs(self, project, fixture, setting):
        from itertools import product

        tree = snapshot(project)
        j = Mock(job=None, seq=0)
        for primary, additional in product(EXPECTED, repeat=2):
            work = {primary, additional}
            data = dict(fixture.job, route=primary, also=[additional])
            if "product" not in work:
                del data["tasks"], data["integration"]
            with self.subTest(primary=primary, additional=additional, setting=setting):
                job = contract.start(project, j, data, tree)
                self.assertEqual(set(job["work"]), work)
                expected = {"scope", "R1"}
                for kind in work:
                    expected.update(EXPECTED[kind].split())
                if work.intersection({"feature", "product"}):
                    expected.update(["outcomes", "compatibility", "acceptance"])
                if "product" in work:
                    expected.update(["task/a", "task/b", "integration"])
                if work.intersection(RISK):
                    expected.add("risk")
                self.assertTrue(expected <= set(job["required"]))
                plan = setting == "on" or (
                    setting == "auto"
                    and bool(work.intersection(RIGOROUS | {"product", "dependency"}))
                )
                self.assertEqual(job["status"], "PLAN" if plan else "BUILD")
                self.assertEqual(
                    job["verification"]["enforced"], "V3" if plan else "CHECKS"
                )
                self.assertEqual(
                    job["verification"]["candidate"], "V3" if plan else "CHECKS"
                )
                self.assertFalse(job["verification"]["would_skip"])
