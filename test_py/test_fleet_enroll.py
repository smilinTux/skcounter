import importlib.util
import json
import shutil
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "fleet-enroll.py"
spec = importlib.util.spec_from_file_location("fleet_enroll", SCRIPT)
fleet_enroll = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fleet_enroll)


class NotYetTrustedTest(unittest.TestCase):
    NODES = [{"node_id": "a"}, {"node_id": "b"}, {"node_id": "c"}]

    def test_returns_only_nodes_without_an_enabled_issuer(self):
        config = {
            "trusted_issuers": {
                "F1": {"enabled": True, "node_id": "a"},
                "F2": {"enabled": False, "node_id": "b"},
            }
        }
        self.assertEqual(
            [node["node_id"] for node in fleet_enroll.not_yet_trusted(self.NODES, config)],
            ["b", "c"],
        )

    def test_no_collector_config_means_every_node_is_missing(self):
        self.assertEqual(fleet_enroll.not_yet_trusted(self.NODES, {}), self.NODES)


class EdgeConfigTest(unittest.TestCase):
    def test_edge_config_declares_its_canonical_fleet_object(self):
        # publish_fleet_status rejects anything but skcounter-edge-<node_id>.
        self.assertIn('"fleet_object": "skcounter-edge-$node_id"', fleet_enroll.EDGE_SCRIPT)


class ResolveRepoTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.calls = []
        self._run = fleet_enroll.run
        fleet_enroll.run = lambda cmd, **kw: self.calls.append(cmd)

    def tearDown(self):
        fleet_enroll.run = self._run
        shutil.rmtree(self.tmp)

    def test_a_git_checkout_is_used_as_is(self):
        (self.tmp / ".git").mkdir()
        self.assertEqual(fleet_enroll.resolve_repo(self.tmp), self.tmp)
        self.assertEqual(self.calls, [])

    def test_a_deploy_export_syncs_the_local_checkout_to_its_pinned_sha(self):
        sha = "4ce34de226d171815f04e60ec9995c4ce469d3be"
        (self.tmp / ".sk-tool.json").write_text(json.dumps({"name": "skcounter", "sha": sha}))
        src = self.tmp / "src"
        self.assertEqual(fleet_enroll.resolve_repo(self.tmp, src), src)
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(self.calls[0][-2:], [fleet_enroll.ORIGIN, sha])

    def test_a_tree_that_is_neither_refuses(self):
        with self.assertRaises(SystemExit):
            fleet_enroll.resolve_repo(self.tmp)

    def test_an_export_without_a_full_sha_refuses(self):
        (self.tmp / ".sk-tool.json").write_text(json.dumps({"sha": "4ce34de"}))
        with self.assertRaises(SystemExit):
            fleet_enroll.resolve_repo(self.tmp)
        self.assertEqual(self.calls, [])


if __name__ == "__main__":
    unittest.main()
