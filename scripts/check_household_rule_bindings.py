"""Read-only checks for the December HOME consumer review. Never execute rule text."""
from hashlib import sha256
import re

# Exact source bodies reviewed in household-state-consumers-20261220.md.
# Positions are Acorn CallExpression offsets, not invocation counts.
REVIEWED = {
    'd1bb68fd676a3e05c7192b2cd6d8e02fc5c2baf47b9c4abf8c34e2e5814ff0e3': ('files', (358,)),
    'bc269d77427c1fcf197844345992c30a240c7ca9922dbd984f035efa0373dedf': ('files', (372,)),
    'fb41b43161fb6a69e55199d02d15c9f2645d76ddd61d4b327f8a06c3f366373e':
        ('rules', (8018, 8942, 18787, 22869, 23100, 32298)),
    '4c34780e544d80af8eb36d047a949fa30e0198bb50fa57650285052db3c52d9b':
        ('rules', (5249, 5358, 5537, 21106)),
}
NAMES = '7122807e1c743894e0a2ed5594f3b9a82ae38c4c75329cd455c956d48a178e21'
SUPERVISION = 'a834cc0c16767f3e5d16e6b3bc3baf7e6ed8d723928f710ea203d9e7900a6c0e'
DSL = '01e841f3b64449e5d6ccda4a3c86ceee00b91d37ef201fc174a0d2beebdec0b6'


def reviewed_sites(names, records, unresolved):
    """Only apply to the previously verified open set from the redacted observer."""
    if (len(set(names)) != 36 or len(names) != 36
            or any(not re.fullmatch(r'[A-Za-z0-9_]+', n) for n in names)
            or sha256('\n'.join(sorted(names)).encode()).hexdigest() != NAMES):
        raise ValueError('forecast inventory changed')
    sites = set()
    for digest, (group, positions) in REVIEWED.items():
        record, = [r for r in records if r['content'] == digest]
        if record['group'] != group or record['parsed'] is not True:
            raise ValueError('different rule source')
        offsets = [r['pos'] for r in record['local'] if r['basis'] != 'constant' and r['candidates']]
        for pos in positions:
            if offsets.count(pos) != 1 or (digest, pos) not in unresolved:
                raise ValueError('lookup absent or previously classified')
            sites.add((digest, pos))
    return sites


# Only accept a single state read, string case table and direct postUpdate.
# Limit the body before matching and consume one case at a time.
TOKEN = re.compile(r"""[A-Za-z_]\w*|'[^'\\\r\n]*'|"[^"\\\r\n]*"|[=.{}():]|\s+""", re.ASCII)


def check_table(body, items, forecast_names):
    if not 0 < len(body) <= 4096:
        raise ValueError('unexpected table size')
    tokens = TOKEN.findall(body)
    if ''.join(tokens) != body:
        raise ValueError('unknown syntax')
    it = iter(t for t in tokens if not t.isspace())

    def expect(*values):
        if any(next(it, None) != v for v in values):
            raise ValueError('unexpected table syntax')

    def name():
        token = next(it, '')
        if not re.fullmatch(r'[A-Za-z_]\w*', token, re.ASCII):
            raise ValueError('expected identifier')
        return token

    def literal():
        if not next(it, '').startswith(("'", '"')):
            raise ValueError('expected literal')

    expect('val')
    key = name()
    expect('=')
    source = name()
    expect('.', 'state', '.', 'toString', 'var')
    output = name()
    expect('=')
    literal()
    expect('switch', key, '{')
    count = 0
    while True:
        token = next(it, None)
        if token == '}':
            break
        if token != 'case':
            raise ValueError('expected case')
        literal()
        expect(':', output, '=')
        literal()
        count += 1
    target = name()
    expect('.', 'postUpdate', '(', output, ')')
    if (not count or next(it, None) is not None or len({key, output, source, target}) != 4
            or not {source, target} <= set(items) or {source, target}.intersection(forecast_names)):
        raise ValueError('unexpected table binding')
    return count
