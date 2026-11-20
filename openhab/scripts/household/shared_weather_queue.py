"""Shared-weather work in the existing bounded production-scoring database."""
import time
from datetime import timedelta
from pathlib import Path
from .codec import canonical,identity
from .state_fields import clock,DIGEST
from .state_storage import entries
from .shared_weather_emissions import read_shared_weather_emission
from .shared_weather_scoring import score_shared_weather
from .weather_score_targets import POLICY_ID
from weather_learning.production_queue import ProductionQueue
from weather_learning.marginal_outcomes import captured_observations,observation_key
from household_job_budget import AdmissionDeferred


class SharedWeatherQueue(ProductionQueue):
    def __init__(self,state,shared_store,*,db_path=None):
        super().__init__(state,db_path=db_path);self.shared_store=Path(shared_store)
        with self.connect() as db:
            db.execute('CREATE TABLE IF NOT EXISTS shared_weather_emissions (id TEXT PRIMARY KEY,issue TEXT NOT NULL)')
            db.execute('CREATE TABLE IF NOT EXISTS shared_weather_targets (id TEXT PRIMARY KEY,emission TEXT NOT NULL,row TEXT NOT NULL,target TEXT NOT NULL,start TEXT NOT NULL,kind TEXT NOT NULL)')
            db.execute('CREATE TABLE IF NOT EXISTS shared_weather_scores (scope TEXT,id TEXT,body TEXT NOT NULL,PRIMARY KEY(scope,id))')
            db.execute('CREATE TABLE IF NOT EXISTS shared_weather_attempts (scope TEXT,id TEXT,retry TEXT NOT NULL,reason TEXT NOT NULL,PRIMARY KEY(scope,id))')
            db.execute('CREATE TABLE IF NOT EXISTS shared_weather_recovery (id INTEGER PRIMARY KEY CHECK(id=1),after_name TEXT NOT NULL)')
            db.execute('CREATE INDEX IF NOT EXISTS shared_weather_target_time ON shared_weather_targets(target,id)')

    def register_shared(self,pin):
        emission,_,original=read_shared_weather_emission(self.shared_store,pin)
        if not emission['schema'].endswith('/v2'):
            # A validated immutable legacy receipt has no declared score rows.
            # Remember discovery without manufacturing targets retrospectively.
            with self.connect() as db:
                db.execute('INSERT OR IGNORE INTO shared_weather_emissions VALUES(?,?)',(pin,emission['production_issue_id']))
            return False
        rows={identity(row):row for row in original['production']['rows']}
        with self.connect() as db:
            db.execute('INSERT OR IGNORE INTO shared_weather_emissions VALUES(?,?)',(pin,emission['production_issue_id']))
            for ref in emission['score_rows']:
                frame=rows[ref['row_sha256']]['forecast'];key=identity(dict(issue=emission['production_issue_id'],row=ref['row_sha256'],policy=POLICY_ID))
                # Partial/final confirmations of one prediction are one target.
                db.execute('INSERT OR IGNORE INTO shared_weather_targets VALUES(?,?,?,?,?,?)',(key,pin,ref['row_sha256'],frame['target_end'],frame['target_start'],frame['kind']))
        return True

    def recover_shared(self,*,guard,limit=32,seconds=None):
        if type(limit) is not int or not 1<=limit<=32:raise ValueError('bounded shared recovery required')
        if seconds is not None and (type(seconds) is not int or not 1<=seconds<=85):
            raise ValueError('bounded discovery time required')
        deadline=None if seconds is None else time.monotonic()+seconds
        root=self.shared_store/'weather-emissions'
        paths=sorted(p for p in entries(root) if p.suffix=='.json' and DIGEST.fullmatch(p.stem)) if root.exists() else []
        guard()
        with self.connect() as db:
            row=db.execute('SELECT after_name FROM shared_weather_recovery WHERE id=1').fetchone()
            known=set()
            for path in paths:
                guard()
                if db.execute('SELECT 1 FROM shared_weather_emissions WHERE id=?',(path.stem,)).fetchone():
                    known.add(path.stem)
        after='' if row is None else row[0]
        unknown=[p for p in paths if p.stem not in known]
        # Fill the original validation allowance across the cursor boundary.
        chosen=([p for p in unknown if p.name>after]+[p for p in unknown if p.name<=after])[:limit]
        recovered=legacy=invalid=inspected=0
        cursor=after if chosen else ''
        for path in chosen:
            guard()
            if deadline is not None and time.monotonic()>=deadline:
                break
            inspected+=1
            cursor=path.name
            with self.connect() as db:known=db.execute('SELECT 1 FROM shared_weather_emissions WHERE id=?',(path.stem,)).fetchone()
            if known:continue
            try:
                if self.register_shared(path.stem):recovered+=1
                else:legacy+=1
            except (OSError,ValueError,KeyError,TypeError):invalid+=1
        with self.connect() as db:db.execute('INSERT OR REPLACE INTO shared_weather_recovery VALUES(1,?)',(cursor,))
        # These counts describe discovery before this pass. Pending score targets
        # can reach zero even while the archive still contains unknown receipts.
        return dict(archive_receipts_at_scan=len(paths), unindexed_at_scan=len(unknown),
                    inspected=inspected, time_limited=inspected<len(chosen), recovered=recovered,
                    legacy_undeclared=legacy, invalid=invalid)

    def due_shared(self,scope,now,limit):
        with self.connect() as db:
            return db.execute("SELECT t.id,t.emission,t.row,t.target,t.start,t.kind FROM shared_weather_targets t LEFT JOIN shared_weather_scores s ON s.scope=? AND s.id=t.id LEFT JOIN shared_weather_attempts a ON a.scope=? AND a.id=t.id WHERE s.id IS NULL AND t.target<=? AND (a.reason IS NULL OR a.reason!='expired') AND (a.retry IS NULL OR a.retry<=?) ORDER BY t.target,t.id LIMIT ?",(scope,scope,(now-timedelta(minutes=2)).isoformat(),now.isoformat(),limit)).fetchall()

    def defer_shared(self,scope,key,now,reason):
        with self.connect() as db:db.execute('INSERT OR REPLACE INTO shared_weather_attempts VALUES(?,?,?,?)',(scope,key,(now+timedelta(hours=1)).isoformat(),reason))


def monitor_shared_weather(queue,*,now,observation_policy_sha256,read_observation,limit,clock_now,guard,prepared_recovery=None):
    from weather_learning.evidence import utc
    now=clock(now) if isinstance(now,str) else utc(now)
    if type(limit) is not int or not 0<=limit<=48:raise ValueError('existing shared observation allowance required')
    if not isinstance(observation_policy_sha256,str) or not DIGEST.fullmatch(observation_policy_sha256):raise ValueError('original observation policy required')
    scope=shared_weather_scope(observation_policy_sha256)
    recovery=queue.recover_shared(guard=guard) if prepared_recovery is None else prepared_recovery
    attempted=completed=0;withheld={}
    def defer(key,reason):
        withheld[reason]=withheld.get(reason,0)+1;queue.defer_shared(scope,key,now,reason)
    # Expired targets without a retained label require no original validation
    # or observation read. Inspect at most 48 rows, even on an expired backlog.
    validation_slots=limit
    for key,pin,row,target,start,kind in queue.due_shared(scope,now,48 if limit else 0):
        if validation_slots==0:break
        guard();work=dict(kind=kind,start=start,end=target)
        observation_pin=observation_key(work,observation_policy_sha256)
        if now>clock(target)+timedelta(days=7) and not (queue.state.root/'weather-outcomes'/(observation_pin+'.marginal.json')).exists():
            defer(key,'expired');continue
        validation_slots-=1
        try:
            # Validate retained original membership before requesting a label.
            emission,_,_=read_shared_weather_emission(queue.shared_store,pin)
            if row not in {r['row_sha256'] for r in emission['score_rows']}:raise ValueError('original shared target differs')
            attempted+=1
            captured=captured_observations(queue.state,[work],now=now,observation_policy_sha256=observation_policy_sha256,
                read=read_observation,apply=True,clock=clock_now,guard=guard)
            observation=captured.get(observation_pin)
            if observation is None:defer(key,'missing_outcome');continue
            if clock(observation.to_dict()['available_at'])>clock(target)+timedelta(days=7):defer(key,'expired');continue
            score=score_shared_weather(queue.shared_store,emission_id=pin,row_sha256=row,observation=observation,assessed_at=max(now,clock_now()).isoformat())
        except (TimeoutError,AdmissionDeferred,MemoryError):raise
        except (OSError,ValueError,KeyError,TypeError):defer(key,'original_or_outcome_unqualified');continue
        encoded=canonical(score).decode()
        with queue.connect() as db:
            prior=db.execute('SELECT body FROM shared_weather_scores WHERE scope=? AND id=?',(scope,key)).fetchone()
            if prior is not None and prior[0]!=encoded:raise ValueError('immutable shared score differs')
            added=db.execute('INSERT OR IGNORE INTO shared_weather_scores VALUES(?,?,?)',(scope,key,encoded)).rowcount
            db.execute('DELETE FROM shared_weather_attempts WHERE scope=? AND id=?',(scope,key))
        completed+=added
    guard()
    with queue.connect() as db:
        total=db.execute('SELECT COUNT(*) FROM shared_weather_scores WHERE scope=?',(scope,)).fetchone()[0]
        pending=db.execute("SELECT COUNT(*) FROM shared_weather_targets t LEFT JOIN shared_weather_scores s ON s.scope=? AND s.id=t.id LEFT JOIN shared_weather_attempts a ON a.scope=? AND a.id=t.id WHERE s.id IS NULL AND (a.reason IS NULL OR a.reason!='expired')",(scope,scope)).fetchone()[0]
        expired=db.execute("SELECT COUNT(*) FROM shared_weather_attempts WHERE scope=? AND reason='expired'",(scope,)).fetchone()[0]
    return dict(status='assessed',scope_id=scope,observations_attempted=attempted,completed_scores=total,new_scores=completed,pending=pending,expired=expired,recovery=recovery,withheld=withheld,automatic_actuation=False)


def shared_weather_scope(observation_policy_sha256):
    if not isinstance(observation_policy_sha256,str) or not DIGEST.fullmatch(observation_policy_sha256):raise ValueError('original observation policy required')
    from hashlib import sha256
    from weather_learning.production_queue import _producer
    return identity(dict(observation_policy=observation_policy_sha256,score_policy=POLICY_ID,metric_producer=_producer(),
        shared_sources={name:sha256(Path(__file__).with_name(name).read_bytes()).hexdigest() for name in ('shared_weather_scoring.py','shared_weather_emissions.py','weather_score_targets.py')}))
