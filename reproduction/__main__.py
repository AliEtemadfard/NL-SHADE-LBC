"""Command line entry points for preparation, experiments, and analysis."""
import argparse
import json
from pathlib import Path

def main():
    parser=argparse.ArgumentParser(description='NL-SHADE-LBC paper reproduction')
    commands=parser.add_subparsers(dest='command',required=True)
    setup=commands.add_parser('setup'); setup.add_argument('--force',action='store_true')
    run=commands.add_parser('run'); run.add_argument('--config',default='configs/smoke.json')
    run.add_argument('--output'); run.add_argument('--workers',type=int)
    analysis=commands.add_parser('analyze'); analysis.add_argument('directory')
    args=parser.parse_args()
    if args.command=='setup':
        from .sources import prepare_sources
        from .native import build_native
        prepare_sources(); build_native(force=args.force)
    elif args.command=='run':
        from .experiments import load_config,run_experiment
        config=load_config(args.config)
        frame=run_experiment(config,args.output,args.workers)
        if not frame.status.eq('complete').all():
            raise SystemExit('Some jobs failed. Read result.json/native.log before interpreting results.')
    else:
        from .analysis import analyze
        print(json.dumps(analyze(args.directory)['status'],indent=2))

if __name__=='__main__':
    main()
