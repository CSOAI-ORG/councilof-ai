"""The publisher's failure receipt survives GitHub's default bash -e wrapper."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import textwrap
import unittest


class CapsuleFailureReceiptTest(unittest.TestCase):
    def test_failed_producer_still_reports_its_json_and_original_exit_status(self):
        repo = Path(__file__).resolve().parents[2]
        workflow = (repo/'.github/workflows/capsule-index-daily.yml').read_text()
        block = workflow.split('          rc=0\n', 1)[1].split('      - name: Hand the laid-out site tree', 1)[0]
        script = 'ARGS=()\nrc=0\n' + textwrap.dedent(block)
        with tempfile.TemporaryDirectory() as root:
            root = Path(root)
            binary = root/'python'
            binary.write_text('#!/bin/sh\n'
                'if [ "$1" = "packages/venturi-capsule/actions_daily.py" ]; then\n'
                '  echo \'{"state":"FAILED","step":"carry","why":"fixture"}\'\n'
                '  echo "fixture diagnostic" >&2\n'
                '  exit 29\n'
                'fi\n'
                'exec "$ACTUAL_PYTHON" "$@"\n')
            binary.chmod(0o700)
            env = dict(os.environ, PATH=str(root)+os.pathsep+os.environ.get('PATH',''),
                       RUNNER_TEMP=str(root), GITHUB_OUTPUT=str(root/'output'),
                       GITHUB_STEP_SUMMARY=str(root/'summary'), ACTUAL_PYTHON=sys.executable)
            run = subprocess.run(['bash', '-e', '-c', script], env=env, capture_output=True, text=True)
            self.assertEqual(run.returncode, 29, run.stdout+run.stderr)
            self.assertIn('fixture diagnostic', run.stdout)
            self.assertIn('"state": "FAILED"', run.stdout)
            self.assertIn('state=FAILED', (root/'output').read_text())
            self.assertIn('"step": "carry"', (root/'summary').read_text())


if __name__ == '__main__':
    unittest.main()
