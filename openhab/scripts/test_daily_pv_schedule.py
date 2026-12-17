"""Daily forecast issue time follows collection and avoids the shared forecast launch."""
from configparser import ConfigParser
from datetime import datetime,timedelta,timezone
from hashlib import sha256
from pathlib import Path
from zoneinfo import ZoneInfo
import unittest

TIMER=Path(__file__).resolve().parents[2]/'deploy/daily-pv-potential.timer'
DEVICE=ZoneInfo('America/Denver')
UTC=timezone.utc

def read():
    config=ConfigParser(interpolation=None)
    config.read_string(TIMER.read_text())
    return config['Timer']

class Trigger(unittest.TestCase):
    def test_only_the_hourly_pv_schedule_changes(self):
        self.assertEqual(read()['OnCalendar'],'*-*-* *:48:45 UTC')
        data=TIMER.read_bytes().replace(b'*:48:45 UTC',b'*:46:00')
        self.assertEqual(sha256(data).hexdigest(),'8e1180c63f2df4ee86d57bfdd166e6cf625308f66bf1c478ab1ca42eb6ce4eb1')
    def test_worker_and_settings(self):
        slot=read()
        self.assertEqual(slot['Unit'],'daily-pv-potential.service')
        self.assertTrue(slot.getboolean('Persistent'))
        self.assertEqual(slot['RandomizedDelaySec'],'15')
        self.assertEqual(sha256(TIMER.with_suffix('.service').read_bytes()).hexdigest(),'0dc79aa3e64afa0a8bdd042e63dd94322d5ab7b55a020fe70963600eb16629ef')
    def test_same_utc_hours_including_both_folds(self):
        self.assertEqual(read()['OnCalendar'],'*-*-* *:48:45 UTC')
        for day,size in [(datetime(2026,3,8),23),(datetime(2026,11,1),25),(datetime(2026,12,16),24)]:
            start=day.replace(tzinfo=DEVICE).astimezone(UTC)
            end=(day+timedelta(days=1)).replace(tzinfo=DEVICE).astimezone(UTC)
            self.assertEqual((end-start).total_seconds(),size*3600)
            earlier=[start+timedelta(hours=i,minutes=46) for i in range(size)]
            for seconds in (0,15,75):
                selected=[x+timedelta(seconds=165+seconds) for x in earlier]
                def label(t):
                    local=t.astimezone(DEVICE)
                    return (local.date(),local.hour,local.fold)
                self.assertEqual(list(map(label,earlier)),list(map(label,selected)))
                self.assertEqual(len(set(map(label,selected))),size)
                self.assertTrue(all(b-a==timedelta(hours=1) for a,b in zip(selected,selected[1:])))
                self.assertTrue(all(0<(end-a).total_seconds() for a in selected))
                self.assertTrue(selected[-1]+timedelta(seconds=85)<end)

if __name__=="__main__":unittest.main()
