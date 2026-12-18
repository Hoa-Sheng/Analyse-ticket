"""Tests du chargeur, sans Neo4j : réglages et schéma. Usage : python -m unittest discover -s graph -v

Le .env lu est un fichier temporaire : celui de la machine n'est jamais ouvert.
"""
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import load_graph


class Reglages(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(mock.patch.object(load_graph, "ROOT", self.root))
        self.enterContext(mock.patch.dict(os.environ))
        for name in [k for k in os.environ if k.startswith("NEO4J_")]:
            del os.environ[name]

    def test_env_file_then_environment(self):
        (self.root / ".env").write_text(
            '# NEO4J_URI=commentaire\nNEO4J_URI="neo4j://127.0.0.1:7687"\nNEO4J_PASSWORD=fichier\n',
            encoding="utf-8",
        )
        os.environ["NEO4J_PASSWORD"] = "environnement"
        values = load_graph.read_env()
        self.assertEqual(values["NEO4J_URI"], "neo4j://127.0.0.1:7687")
        self.assertEqual(values["NEO4J_PASSWORD"], "environnement")

    def test_environment_alone_is_enough(self):
        os.environ |= {"NEO4J_URI": "neo4j+s://x.databases.neo4j.io", "NEO4J_PASSWORD": "p"}
        self.assertEqual(load_graph.read_env()["NEO4J_URI"], "neo4j+s://x.databases.neo4j.io")

    def test_missing_settings_stop_the_script(self):
        os.environ["NEO4J_URI"] = "neo4j://127.0.0.1:7687"
        with self.assertRaises(SystemExit) as stop:
            load_graph.read_env()
        self.assertIn("NEO4J_PASSWORD", str(stop.exception))


class Schema(unittest.TestCase):
    def test_one_statement_per_semicolon_without_comments(self):
        schema = Path(self.enterContext(tempfile.TemporaryDirectory())) / "schema.cypher"
        schema.write_text("// titre\nCREATE A\n  IF NOT EXISTS;\n\n// seul;\nCREATE B;\n", encoding="utf-8")
        session = mock.Mock()
        with mock.patch.object(load_graph, "SCHEMA", schema):
            load_graph.apply_schema(session)
        self.assertEqual([c.args[0] for c in session.run.call_args_list], ["CREATE A\n  IF NOT EXISTS", "CREATE B"])

    def test_real_schema_is_read(self):
        session = mock.Mock()
        load_graph.apply_schema(session)
        self.assertTrue(session.run.call_args_list)
        for call in session.run.call_args_list:
            self.assertTrue(call.args[0].lstrip().upper().startswith("CREATE"), call.args[0])


if __name__ == "__main__":
    unittest.main()
