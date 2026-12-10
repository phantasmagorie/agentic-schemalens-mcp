import json
import subprocess
import sys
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

    def test_solve_requires_recorded_tool_events_even_if_codex_exits_successfully(self):
        stderr = StringIO()
        with patch('case_agent.subprocess.run', return_value=CompletedProcess([], 0)) as run:
            with redirect_stdout(StringIO()), redirect_stderr(stderr):
                status = main(['solve', '--run-dir', str(self.run), '--model', 'example'])
        self.assertEqual(status, 1)
        argv = run.call_args.args[0]
        self.assertEqual(argv[:4], ['codex', '--ask-for-approval', 'never', 'exec'])
        self.assertIn('workspace-write', argv)
        self.assertIn('--skip-git-repo-check', argv)
        self.assertIn('--ephemeral', argv)
        self.assertIn('--ignore-user-config', argv)
        self.assertEqual(argv[-3:], ['--model', 'example', '-'])
        self.assertNotEqual(run.call_args.kwargs['cwd'], self.run)
        self.assertIn(b'case_agent.py --run-dir "run"', run.call_args.kwargs['input'])
        self.assertNotIn(str(self.run).encode(), run.call_args.kwargs['input'])
        self.assertIn('final verdict', stderr.getvalue())

    def test_portable_workspace_supports_any_runner_and_survives_relocation(self):
        original = self.root / 'portable'
        with redirect_stdout(StringIO()):
            status = main(['prepare', '--workspace', str(original), '--driver', 'Chosen AI'])
        self.assertEqual(status, 0)
        workspace = original.rename(self.root / 'moved portable case')
        self.assertEqual(
            {p.name for p in workspace.iterdir()}, {'case_agent.py', 'fixture.sql', 'run', 'TASK.md'}
        )
        prompt = (workspace / 'TASK.md').read_text(encoding='utf-8')
        self.assertIn('py -3', prompt)
        self.assertNotIn(str(original), prompt)

        def invoke(*args):
            output = subprocess.check_output(
                [sys.executable, 'case_agent.py', *args], cwd=workspace, text=True
            )
            return json.loads(output)

        def action(*args):
            return invoke('--run-dir', 'run', *args)['result']

        self.assertEqual(set(action('catalog')['tables']), {'DX03', 'EV02', 'PT01'})
        for source in [self.a, self.b]:
            action('profile', source, self.visit)
        action('profile', self.person_link['source'], self.person_link['target'])
        action('orphans', self.a, self.visit)
        action(
            'conclude', '--candidate', self.a, '--target', self.visit,
            '--declared-source', self.person_link['source'],
            '--declared-target', self.person_link['target'],
            '--reasoning', 'The measured values favor this hypothesis.',
            '--owner-question', 'Which field denotes the visit?',
        )
        self.assertTrue(invoke('verify', 'run/trace.json')['verified'])
        trace = json.loads((workspace / 'run' / 'trace.json').read_text(encoding='utf-8'))
        self.assertEqual(trace['driver'], 'Chosen AI')

    def test_codex_result_is_replayed_outside_workspace_and_existing_evidence_is_protected(self):
        def respond(command, *, cwd, input):
            self.assertEqual(input.decode().strip(), (cwd / 'TASK.md').read_text().strip())
            self.assertNotIn('README.md', [p.name for p in cwd.iterdir()])
            scratch_run = cwd / 'run'
            perform(scratch_run, 'catalog', {})
            for source in [self.a, self.b]:
                perform(scratch_run, 'profile', {'source': source, 'target': self.visit})
            perform(scratch_run, 'profile', self.person_link)
            perform(scratch_run, 'orphans', {'source': self.b, 'target': self.visit})
            self.conclude(scratch_run, self.b)
            return CompletedProcess(command, 0)

        with patch('case_agent.subprocess.run', side_effect=respond):
            with redirect_stdout(StringIO()):
                self.assertEqual(main(['solve', '--run-dir', str(self.run)]), 0)
        recorded = self.trace.read_bytes()
        self.assertEqual(json.loads(recorded)['driver'], 'OpenAI Codex CLI')
        self.assertEqual(verify(self.trace, FIXTURE)['candidate'], self.b)
        with redirect_stderr(StringIO()):
            self.assertEqual(main(['solve', '--run-dir', str(self.run)]), 1)
        self.assertEqual(self.trace.read_bytes(), recorded)


if __name__ == '__main__':
    unittest.main()
