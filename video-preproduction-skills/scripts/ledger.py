#!/usr/bin/env python3
"""Read or update the local production ledger as its designated single writer."""
import argparse
import json
from pathlib import Path

from cp2.ledger import Ledger, StageLockError


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project', required=True, type=Path)
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('status').add_argument('artifact')
    commands.add_parser('mark-stale').add_argument('ref')
    bump = commands.add_parser('bump')
    bump.add_argument('artifact')
    bump.add_argument('path', type=Path)
    bump.add_argument('--consumes', action='append')
    register = commands.add_parser('register')
    register.add_argument('artifact')
    register.add_argument('path', type=Path)
    register.add_argument('version', type=int)
    register.add_argument('--consumes', action='append', default=[])
    args = parser.parse_args()
    try:
        book = Ledger.load(args.project)
        if args.command == 'register':
            book.register(args.artifact, args.path, args.version, args.consumes)
            result = {'status': book.status(args.artifact)}
        elif args.command == 'bump':
            version = book.bump(args.artifact, args.path, args.consumes)
            result = {'status': book.status(args.artifact), 'version': version}
        elif args.command == 'mark-stale':
            result = {'stale': book.mark_stale(args.ref)}
        else:
            result = {'status': book.status(args.artifact)}
    except StageLockError as error:
        print(json.dumps(error.blocker, ensure_ascii=False))
        return 1
    except (OSError, ValueError, TypeError) as error:
        parser.error(str(error))
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
