import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from subprocess import CompletedProcess
from unittest.mock import patch

from case_agent import FIXTURE, main, perform, start, verify


class CaseAgentTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.run = self.root / 'case'
        self.trace = self.run / 'trace.json'
        self.visit = 'EV02.EV_ID'
        self.a = 'DX03.REF_A'
        self.b = 'DX03.REF_B'
        self.person_link = {'source': 'EV02.PT_REF', 'target': 'PT01.PT_ID'}

    def conclude(self, run, choice):
        proposal = {
            'candidate': choice,
            'target': self.visit,
            'declared_source': self.person_link['source'],
            'declared_target': self.person_link['target'],
            'reasoning': 'I propose this field as a hypothesis for the owner to investigate.',
            'owner_question': 'Which identifier denotes the diagnosis visit in the source dictionary?',
        }
        return perform(run, 'conclude', proposal)

    def investigate(self, run, choice, fixture=FIXTURE):
        start(run, fixture, driver='unit test')
        perform(run, 'catalog', {})
        for source in [self.a, self.b]:
            perform(run, 'profile', {'source': source, 'target': self.visit})
        perform(run, 'profile', self.person_link)
        perform(run, 'orphans', {'source': choice, 'target': self.visit})
        return self.conclude(run, choice)['result']

    def test_replay_reexecutes_sql_and_rejects_changed_result_or_fixture(self):
        result = self.investigate(self.run, self.a)
        self.assertEqual(result['evidence']['orphan_check']['orphans'], [9999])
        self.assertEqual(verify(self.trace, FIXTURE)['sql_statements'], 11)
        changed_fixture = self.root / 'edited.sql'
        changed_fixture.write_text(FIXTURE.read_text().replace('9999', '1008'))
        with self.assertRaisesRegex(ValueError, 'fingerprint'):
            verify(self.trace, changed_fixture)
        document = json.loads(self.trace.read_text())
        document['events'][2]['sql'][0]['rows'][0]['matched'] = 10
        self.trace.write_text(json.dumps(document))
        with self.assertRaisesRegex(ValueError, 'differs from live SQLite'):
            verify(self.trace, FIXTURE)

    def test_model_can_propose_either_measured_candidate_regardless_of_coverage(self):
        # Evidence validation authenticates the recorded counts, not a field's clinical meaning.
        for name, choice, expected in [('first', self.a, 9), ('second', self.b, 3)]:
            with self.subTest(choice=choice):
                run = self.root / name
                result = self.investigate(run, choice)
                self.assertEqual(result['candidate'], choice)
                self.assertEqual(result['status'], 'candidate')
                profiles = result['evidence']['candidate_profiles']
                matches = {row['source']: row['matched'] for row in profiles}
                self.assertEqual(matches[choice], expected)
                self.assertTrue(verify(run / 'trace.json', FIXTURE)['verified'])

    def test_run_starts_empty_and_rejects_missing_evidence(self):
        start(self.run)
        events = json.loads(self.trace.read_text())['events']
        self.assertEqual([event['action'] for event in events], ['start'])
        with self.assertRaisesRegex(ValueError, 'Inspect the catalog'):
            perform(self.run, 'profile', self.person_link)
        perform(self.run, 'catalog', {})
        with self.assertRaisesRegex(ValueError, 'Unknown catalog column'):
            perform(self.run, 'profile', {'source': 'DX03.UNKNOWN', 'target': self.visit})
        with self.assertRaisesRegex(ValueError, 'before concluding'):
            self.conclude(self.run, self.a)
        with self.assertRaisesRegex(ValueError, 'already exists'):
            start(self.run)
        with self.assertRaisesRegex(ValueError, 'final verdict'):
            verify(self.trace, FIXTURE)

    def test_solve_requires_real_tool_events_even_if_hermes_exits_successfully(self):
        stderr = StringIO()
        with patch('case_agent.subprocess.run', return_value=CompletedProcess([], 0)) as run:
            with redirect_stdout(StringIO()), redirect_stderr(stderr):
                status = main([
                    'solve', '--run-dir', str(self.run), '--provider', 'test', '--model', 'example'
                ])
        self.assertEqual(status, 1)
        argv = run.call_args.args[0]
        self.assertEqual(
            argv[:9],
            ['hermes', 'chat', '-Q', '-t', 'terminal', '--provider', 'test', '--model', 'example'],
        )
        self.assertIn('final verdict', stderr.getvalue())


if __name__ == '__main__':
    unittest.main()
