from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

TOOL=Path(__file__).resolve().parents[1]/'tools/push_cell_history.py'


class CellPushTests(unittest.TestCase):
    def test_pushes_ordered_checkpoints_and_resumes_without_force(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder); repo=root/'project';repo.mkdir();(repo/'dist').mkdir()
            remote=root/'remote.git'
            def run(*cmd):return subprocess.check_output(cmd,text=True,stderr=subprocess.DEVNULL).strip()
            run('git','init','--bare','--initial-branch=master',str(remote))
            run('git','init','--bare','--initial-branch=master',str(repo/'cells-local.git'))
            git=['git',f'--git-dir={repo/"cells-local.git"}',f'--work-tree={repo/"dist"}']
            run(*git,'config','user.name','Local Test');run(*git,'config','user.email','test@example.invalid')
            run(*git,'remote','add','origin',str(remote))
            commits=[]
            for i in range(3):
                (repo/'dist/cell').write_text(str(i))
                run(*git,'add','cell');run(*git,'commit','-m',f'Cell {i}')
                commits.append(run(*git,'rev-parse','HEAD'))
            cmd=[sys.executable,'-B',str(TOOL),'--repository',str(repo),
                 '--expect-origin',str(remote),'--checkpoint',commits[0],
                 '--checkpoint',commits[1],'--log',str(root/'push.log'),
                 '--state',str(root/'state.json')]
            self.assertEqual(subprocess.run(cmd,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode,0)
            self.assertEqual(run('git',f'--git-dir={remote}','rev-parse','master'),commits[2])
            self.assertEqual(subprocess.run(cmd,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode,0)
            self.assertIn('SKIP 3/3', (root/'push.log').read_text())
            # A mistaken destination cannot receive a push.
            bad=cmd.copy();bad[bad.index('--expect-origin')+1]=str(root/'other.git')
            self.assertNotEqual(subprocess.run(bad,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode,0)
            self.assertEqual(run('git',f'--git-dir={remote}','rev-parse','master'),commits[2])
            # A foreign remote commit must not be overwritten even if the caller
            # still supplies a valid local checkpoint sequence.
            foreign=run('git',f'--git-dir={remote}','-c','user.name=Remote Test',
                        '-c','user.email=remote@example.invalid','commit-tree',
                        run('git',f'--git-dir={remote}','rev-parse','master^{tree}'),'-p',commits[2],'-m','Remote-only change')
            run('git',f'--git-dir={remote}','update-ref','refs/heads/master',foreign)
            self.assertNotEqual(subprocess.run(cmd,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode,0)
            self.assertEqual(run('git',f'--git-dir={remote}','rev-parse','master'),foreign)
