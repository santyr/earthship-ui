"""Reopen a private overnight JDBC capture. No access to a live data source.

Wind is the existing time-weighted station diagnostic. Relative humidity is
context only. Changes-only persistence cannot support forward fills.
"""
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from math import isfinite
from pathlib import Path

from household.codec import loads, identity
from household.state_fields import clock
from review_thermal_inputs import read, check
from weather_learning.weather_response import wind_hour
from weather_learning.wind_history import ITEM

HUMIDITY = 'AmbientWeatherWS2902A_WeatherDataWs2902a_RelativeHumidity'
UTC = timezone.utc
HOUR = timedelta(hours=1)
NIGHT = 13
STEP = timedelta(seconds=120)
SCHEMA = 'earthship-historical-weather-inventory-source/v1'


def records(packet, item, start):
    end = start + NIGHT*HOUR
    unit, top = ('mph',112) if item == ITEM else ('%',100)
    check(start.utcoffset() == timedelta(0) and
          start == start.astimezone(UTC).replace(hour=0,minute=0,second=0,microsecond=0)
          and item in (ITEM, HUMIDITY) and packet['item'] == item and packet['schema'] == SCHEMA
          and packet['automatic_actuation'] is False
          and packet['source_sha256'] == identity({k:v for k,v in packet.items() if k!='source_sha256'})
          and end <= clock(packet['requested_at']) <= clock(packet['received_at'])
          and packet['query_start'] == (start-STEP).isoformat() and packet['query_end'] == end.isoformat(),
          'wrong overnight receipt')
    response = loads(packet['raw'])
    # This exact humidity Item is openHAB Number. The station producer
    # forwards 0..100 humidity and JDBC omits the unit for a plain scalar.
    # Never supply a default for speed or override an explicit unit.
    scalar_pct = item == HUMIDITY and 'unit' not in response
    check(response['name'] == item and (scalar_pct or response.get('unit') == unit)
          and type(response['data']) is list and
          len(response['data']) <= 10000, 'invalid JDBC item, unit or history bounds')
    rows = []
    for point in response['data']:
        ms = point['time']
        check(type(ms) is int and type(point['state']) is str and len(point['state']) <= 128,
              'invalid JDBC observation')
        at = datetime.fromtimestamp(ms/1000, UTC)
        check(start-STEP <= at <= end and (not rows or at >= rows[-1][0]),
              'out-of-window or unordered history')
        parts = point['state'].split()
        check(len(parts) <= 1 or len(parts) == 2 and parts[1] == unit, 'unexpected unit')
        try:
            x = float(parts[0])
        except (IndexError,ValueError):
            x = None
        if x is not None and (not isfinite(x) or not 0 <= x <= top):
            x = None
        if rows and at == rows[-1][0]:
            if rows[-1][1] != x:
                rows[-1] = at, None
        else:
            rows.append((at, x))
    return rows


def context(packet, start):
    wind, humidity = [records(p, i, start) for p,i in zip(packet, (ITEM,HUMIDITY),strict=True)]
    result = {}
    for h in range(NIGHT):
        t = start+h*HOUR
        values = [x for at,x in humidity if t <= at < t+HOUR and x is not None]
        # Include the same 120 s support before each native UTC hour.
        speed = wind_hour([(at,x) for at,x in wind if t-STEP <= at < t+HOUR], start=t)
        result[t] = dict(speed, humidity_updates=len(values),
                         humidity_pct_range=[min(values), max(values)] if values else None)
    return result


def reopen(paths, guard, cutoff):
    check(1 <= len(paths) <= 24, 'bounded station batches required')
    hashes, table = [], {}
    for path in paths:
        guard()
        raw = read(Path(path), 16 << 20)
        hashes.append(sha256(raw).hexdigest())
        lines = raw.splitlines()
        check(1 <= len(lines) <= 10, 'bounded original nights required')
        for line in lines:
            guard()
            packet = loads(line)['receipts']
            check(type(packet) is list and len(packet) == 2, 'two receipt roles required')
            start = clock(packet[0]['query_start']) + STEP
            check(start not in table and len(table) < 90*NIGHT and
                  max(clock(p['received_at']) for p in packet) <= cutoff,
                  'future or duplicate observations')
            table.update(context(packet, start))
    return table, hashes
