"""Bounded serial replay of private assessments in a read-only projection."""
from pathlib import Path
from time import monotonic
import runpy
import sys

from grouped import check, read, schedule, PublicationHeadroom


def pending(folder, rows):
    keys = set()
    for row in sorted(rows, key=lambda r: r['origin']):
        key = row['retention_id']
        check(schedule.DIGEST.fullmatch(key) and key not in keys and
              schedule.MARKER.fullmatch(row['name']), 'invalid or duplicate candidate')
        keys.add(key)
        if (folder/'reports'/(key+'.private.json')).exists() and not (
                folder/(key+'.replay.private.json')).exists():
            yield row


def main():
    started = monotonic()
    root = Path.cwd()
    folder = root/'meter-recovery'
    rows = read(root/'census-182733.private.json')['missing']
    check(len(rows) == 73, 'fixed census required')
    backlog = list(pending(folder, rows))
    print('awaiting replay', len(backlog), flush=True)
    guard = PublicationHeadroom().check
    for row in backlog[:6]:
        if monotonic()-started > 20:
            break
        guard()
        sys.argv = [str(folder/'replay.py'), row['origin']]
        runpy.run_path(sys.argv[0], run_name='__main__')
        guard()
        print('elapsed seconds', round(monotonic()-started, 2), flush=True)


if __name__ == '__main__':
    main()
