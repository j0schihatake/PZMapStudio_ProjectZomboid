#!/usr/bin/env python3
"""Resume ordered fast-forward cell pushes with durable logs and remote checks.

Checkpoints are caller-selected ancestors, each prechecked for GitHub's push
size limit. This tool does not rewrite, squash, force-push or change any map.
"""
import argparse
import fcntl
import json
from pathlib import Path
import subprocess
import time


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repository',type=Path,required=True)
    p.add_argument('--expect-origin',required=True)
    p.add_argument('--checkpoint',action='append',default=[])
    p.add_argument('--log',type=Path,required=True)
    p.add_argument('--state',type=Path,required=True)
    p.add_argument('--post-buffer-mib',type=int,default=0,help='Optional bounded buffer to diagnose chunked HTTP failures')
    args=p.parse_args()
    if not 0<=args.post_buffer_mib<=512:p.error("POST buffer must be 0..512 MiB")
    args.log.parent.mkdir(parents=True,exist_ok=True)
    upload_lock=args.log.with_name(args.log.name+".lock").open("a")
    fcntl.flock(upload_lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    root=args.repository.resolve()
    git=['git','-c','http.version=HTTP/1.1','-c','pack.threads=2','-c','pack.windowMemory=128m',
         f'--git-dir={root/"cells-local.git"}',f'--work-tree={root/"dist"}']
    if args.post_buffer_mib:git[1:1]=['-c',f'http.postBuffer={args.post_buffer_mib*1024*1024}']
    def output(*cmd):return subprocess.check_output(git+list(cmd),text=True).strip()
    def ancestor(a,b):return subprocess.run(git+['merge-base','--is-ancestor',a,b],
          stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode==0
    if output('remote','get-url','origin')!=args.expect_origin:
        raise SystemExit('Origin mismatch; no push performed')
    head=output('rev-parse','HEAD')
    checkpoints=[output('rev-parse',rev+'^{commit}') for rev in args.checkpoint]
    for i,rev in enumerate(checkpoints):
        if not ancestor(rev,head) or (i and not ancestor(checkpoints[i-1],rev)):
            raise SystemExit('Checkpoints must be ordered ancestors of HEAD')
    if not checkpoints or checkpoints[-1]!=head:checkpoints.append(head)
    args.log.parent.mkdir(parents=True,exist_ok=True)
    args.state.parent.mkdir(parents=True,exist_ok=True)
    state={'status':'running','head_at_start':head,'confirmed':[],
           'started_at':time.time(),'origin':args.expect_origin}
    def save():
        temp=args.state.with_suffix(args.state.suffix+'.tmp')
        temp.write_text(json.dumps(state,indent=2)+'\n');temp.replace(args.state)
    def remote_tip():
        value=output('ls-remote','--heads','origin','master').split()
        return value[0] if value else None
    try:
        with args.log.open('a',buffering=1) as log:
            for i,rev in enumerate(checkpoints,1):
                tip=remote_tip()
                if tip and not ancestor(tip,head):
                    raise RuntimeError('Remote divergence; no overwrite performed')
                if tip and ancestor(rev,tip):
                    log.write(f'SKIP {i}/{len(checkpoints)} {rev}\n');continue
                state.update(checkpoint=i,target=rev);save()
                log.write(f'PUSH {i}/{len(checkpoints)} {rev}\n')
                result=subprocess.run(git+['push','--progress','origin',f'{rev}:refs/heads/master'],
                     stdout=log,stderr=subprocess.STDOUT)
                received=remote_tip()
                if received!=rev:
                    raise RuntimeError(f'Push status={result.returncode}; remote SHA did not reach target')
                if result.returncode:
                    log.write('Recovered lost client acknowledgement: target verified on remote\n')
                state['confirmed'].append(rev);save()
                log.write(f'CONFIRMED {i}/{len(checkpoints)} {rev}\n')
            state.update(status='complete',remote_sha=remote_tip(),finished_at=time.time());save()
            log.write(f'COMPLETE {state["remote_sha"]}\n')
    except Exception as error:
        state.update(status='failed',error=str(error),finished_at=time.time());save()
        raise


if __name__=='__main__':main()
