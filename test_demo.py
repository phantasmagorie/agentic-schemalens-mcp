import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from engine import FIXTURE, analyze
from local_model import ask_local_model


ROOT = Path(__file__).resolve().parent


class EvidenceTests(unittest.TestCase):
    def test_baseline(self):
        data = analyze()
        by_source = {item['source']: item for item in data['relations']}
        expected = {
            'EV02.PT_REF': ('declared', 'PT01.PT_ID', 8, 8, 0),
            'DX03.REF_A': ('candidate', 'EV02.EV_ID', 9, 10, 1),
            'DX03.REF_B': ('candidate', 'EV02.EV_ID', 3, 10, 1),
        }
        fields = ('status', 'target', 'matched', 'checked', 'nulls')
        self.assertEqual({k: tuple(v[f] for f in fields) for k, v in by_source.items()}, expected)
        self.assertEqual(by_source['DX03.REF_A']['orphans'], [9999])
        executed = {step['sql'] for step in data['trace']}
        for item in by_source.values():
            self.assertIn(item['sql'], executed)
            self.assertIn(item['orphan_sql'], executed)
        self.assertIn(by_source['EV02.PT_REF']['metadata_sql'], executed)

    def test_complete_match_is_still_a_candidate(self):
        with TemporaryDirectory() as tmp:
            edited = Path(tmp) / 'fixture-edited.sql'
            edited.write_text(FIXTURE.read_text(encoding='utf-8').replace('9999', '1008'), encoding='utf-8')
            row = next(r for r in analyze(edited)['relations'] if r['source'] == 'DX03.REF_A')
            self.assertEqual((row['matched'], row['checked'], row['status'], row['orphans']),
                             (10, 10, 'candidate', []))

    def test_command_from_another_directory(self):
        with TemporaryDirectory() as tmp:
            subprocess.run([sys.executable, str(ROOT / 'demo.py')], cwd=tmp, capture_output=True, check=True)
            output = Path(tmp) / 'output'
            evidence = json.loads((output / 'evidence.json').read_text(encoding='utf-8'))
            html = (output / 'report.html').read_text(encoding='utf-8')
            self.assertEqual(evidence, analyze())
            self.assertIn('9999', html)
            self.assertIn('9 / 10', html)
            self.assertIn('Requires review', html)

    def test_local_model_requires_relationship_evidence(self):
        data = analyze()
        tool_call = {'id': 'r1', 'type': 'function', 'function': {
            'name': 'get_schema_evidence', 'arguments': '{"view":"relations"}'}}
        replies = [{'tool_calls': [tool_call]}, {'content': 'Fixture commentary.'}]
        with patch('local_model._complete', side_effect=replies) as server:
            answer = ask_local_model(data, 'http://127.0.0.1:8080/v1', 'test-model')
            returned = server.call_args.args[1]['messages'][-1]
            self.assertEqual(json.loads(returned['content']), {'relations': data['relations']})
            self.assertEqual(answer, 'Fixture commentary.')
        with patch('local_model._complete', return_value={'content': 'Unsupported answer.'}):
            with self.assertRaisesRegex(RuntimeError, 'without retrieving'):
                ask_local_model(data, 'http://127.0.0.1:8080/v1', 'test-model')


if __name__ == '__main__':
    unittest.main()
