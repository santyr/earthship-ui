from pathlib import Path
import shlex, json
from route_inventory import survey
from household.state_storage import read_private_file
from household.calibrated_receipt_selection import ReceiptSelection
from household_cycle_pressure import PublicationHeadroom
root, = Path.cwd().glob('inventory-*')
manifest=json.loads(read_private_file(root/'MANIFEST.json',1<<20)[0])
args=shlex.split(json.loads(Path('SCORER-SELECTION.private.json').read_bytes())['command'])
pin=args[args.index('--multiday-receipt-selection-sha256')+1]
assert pin==json.loads(Path('plan.private.json').read_bytes())['receiptSelectionSha256']
owner=Path.home()/'.local/state/household-intel/calibrated-energy'
selection=ReceiptSelection(Path(args[args.index('--multiday-receipt-selection')+1]),manifest_sha256=pin,owner_store=owner)
result=survey(manifest,expected=root.name.removeprefix('inventory-'),owner=owner,selection=selection,
              read=lambda pin,limit:read_private_file(root/(pin+'.json'),limit)[0], read_receipt=lambda path,limit:read_private_file(path,limit)[0], read_marker=lambda path,limit:read_private_file(path,limit)[0], guard=PublicationHeadroom().check)
with Path('route-audit/unclaimed/links.private.json').open('x') as f:json.dump(result,f)
print(result['detail'])
