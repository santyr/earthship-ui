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


def check_inventory(names):
    if (len(set(names)) != 36 or len(names) != 36
            or any(not re.fullmatch(r'[A-Za-z0-9_]+', n) for n in names)
            or sha256('\n'.join(sorted(names)).encode()).hexdigest() != NAMES):
        raise ValueError('forecast inventory changed')


def reviewed_sites(names, records, unresolved):
    """Only apply to the previously verified open set from the redacted observer."""
    check_inventory(names)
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


# Rule text includes a generated preamble. The remaining function must match
# the installed file at the reviewed UTF-16 offset, under the same rule UID.
HANDLERS = {
    '066803c89e970bdbd715cfdbab2c87de6b7cfbf306bb2dbc0855433badd2b2a7': (
        'bc269d77427c1fcf197844345992c30a240c7ca9922dbd984f035efa0373dedf',
        3057, 'hex_south_planter_fan', (656,)),
    '281fa3a795e89c037ee1094504e5acbc194d1dc8a95f5db7578a7454e5f4d4e6': (
        '4b275b6ba63e72d52f2a405b20fafdbfc664acecbf42e8bbccdc538a17205d6c',
        4608, 'hex_shade_recommendation_policy', (412,)),
    '561a3f7a7d6fd8b7a2221ed5a81d49dc16b3aca83747644957971a241f172233': (
        '94dc4f242185d1e8c7cfa8481a96608b5ac449426555d02a97e25ef879aebcaa',
        394, 'mycology_light_schedule', (227,)),
    '62a9798f500c53c56e6305d6e6db8e3f47e094ddf1a99c300a6afa5f07b240e5': (
        '4651415f7c1efaeaa13f09ea9045ee1b88e71e817ac8c9f4328cd7ec0ed62786',
        1233, 'hs300_outlets', (863,)),
    'abb0cf316291377dd6fa051b8a871deaa71d19042c9cae6be59108c9cb4d252a': (
        '4eaf99bc634ce0515da45bc617e265598380743a96134ec7ba77b3b125ec9ac8',
        1964, 'lorawan_gateway_health', (141, 234)),
    'ad6f8246dddc595745fe692bbb1cd47eed813233ad5b98677adf9cd4e4490629': (
        'ddc0ce7a744e181fc88673e7533474f509efdef9ea9519e08f2091381e2445cc',
        3007, 'hex_astro_forecast_context', (2291,)),
    'cd116c127350c5f063288dba92ab355ba7b0c829c59bfdc6273eca6261b33dde': (
        '1fdef674b5dc4bc7f54a96e9ddc43de118c972fe7d12a77ab93c16d723a8e349',
        1392, 'ac_metrics_display', (221,)),
}

# Separate review of local callers in standalone programs. These findings
# expire on any source or name-set change. They cannot resolve external calls.
LOCAL_CALLERS = {
    '13f621051a83c827938546db611c8848bd26589ab1cf46527585eab18eacb0d2': (2309, 2566),
    '45dcb2234e30ae954b8f6e661fef34cf2e1975593cbb11d21a249cf2a10ce8a8': (839, 1080, 1197),
    'c36abcab6c127d45ba91d561460dc25d2cd637570b56e7a5dbf6a3d9aae5bfd5': (406,),
    'd9221c940887a73d6c51c51ebf25d8c102c99a4c673476a0fb32f9dc347ede3e': (826,),
    'e905a6fdcdba22bef61e9b429390b982ead2aab31f2d5a8bfa971f83566fb3ec': (1220, 1321),
    'e914322064080507de647f17d21bec81d8b885b171111d513b84ac9bab57612d': (906, 1000),
    'f355f3e04d4d7fc777a5244469a65e12d4828eb61d672690a939f841c651a3bd': (3782, 4277),
}
PREAMBLE = 91
ASTRO = 'Astro_Forecast_Context_JSON'


def review_occurrences(names, files, segments, unresolved):
    """Match original in-memory sources. Return aggregate counts only.

    files contains decoded JS bodies. segments yields (rule UID, text) pairs.
    The caller supplies the remaining disjoint sites from the earlier review.
    """
    check_inventory(names)
    positions = {k: entry[-1] for k, entry in HANDLERS.items()} | LOCAL_CALLERS
    expected = {(key, offset) for key, offsets in positions.items() for offset in offsets}
    if expected != unresolved:
        raise ValueError('different open positions')
    originals = {}
    for text in files:
        key = sha256(text.encode()).hexdigest()
        if key in originals:
            raise ValueError('ambiguous file')
        originals[key] = text
    seen = set()
    mirrored = astro = 0
    for uid, text in segments:
        key = sha256(text.encode()).hexdigest()
        if key not in positions:
            continue
        if key in seen:
            raise ValueError('ambiguous rule segment')
        seen.add(key)
        source = text.encode('utf-16-le')
        for pos in positions[key]:
            if not source.startswith('items.getItem('.encode('utf-16-le'), pos * 2):
                raise ValueError('different expression')
        if key in HANDLERS:
            file_key, offset, owner, sites = HANDLERS[key]
            function = source[2 * PREAMBLE:]
            installed = originals.get(file_key, '').encode('utf-16-le')
            if (uid != owner or not function or not installed.startswith(function, 2 * offset)
                    or installed.count(function) != 1):
                raise ValueError('handler or owner changed')
            mirrored += len(sites)
            if owner == 'hex_astro_forecast_context':
                if ASTRO not in names or "const OUTPUT = 'Astro_Forecast_Context_JSON';" not in originals[file_key]:
                    raise ValueError('different Astro target')
                astro += len(sites)
    if seen != set(positions):
        raise ValueError('missing reviewed rule')
    return dict(mirrored=mirrored, mirrored_forecast_writes=astro,
                standalone_local=len(expected) - mirrored, retire=False)
