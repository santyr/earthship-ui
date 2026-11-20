#!/usr/bin/env python3
"""Score one confirmed shared forecast against replayed whole-night BMS observations."""
import argparse
import gzip
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'openhab/scripts'))
from household.codec import canonical, loads
from household.energy_outcome_sources import MAX_BYTES
from household.state_confirmation import validate_marker
from household.state_storage import read_private_file
from household.storage_night_evaluation import evaluate_shared_night


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('shared-store','outcomes','packet'):
        parser.add_argument('--'+name,type=Path,required=True)
    parser.add_argument('--packet-sha256',required=True)
    args=parser.parse_args()
    limit=MAX_BYTES+131072
    compressed=read_private_file(args.packet,limit)[0]
    if sha256(compressed).hexdigest()!=args.packet_sha256:
        raise ValueError('fixed whole-night archive required')
    with gzip.GzipFile(fileobj=BytesIO(compressed)) as stream:
        raw=stream.read(limit+1)
    if len(raw)>limit:
        raise ValueError('bounded whole-night archive required')
    doc=loads(raw)
    if set(doc)!={'marker','source','index_row'} or canonical(doc)!=raw:
        raise ValueError('original canonical whole-night archive required')
    out=evaluate_shared_night(args.shared_store,args.outcomes,doc['index_row'],doc['source'],guard=lambda:None)
    if doc['marker']['confirmation_id']!=out['confirmation_id']:
        raise ValueError('original forecast confirmation differs')
    validate_marker(doc['marker'])
    print(canonical(out).decode())


if __name__=='__main__':
    main()
