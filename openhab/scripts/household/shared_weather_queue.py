"""Shared-weather work in the existing bounded production-scoring database."""
import heapq
import time
from datetime import datetime, time as local_time, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
from .codec import canonical,identity,loads
from .state_fields import clock,DIGEST
from .state_storage import entries,read_private_file
from .shared_weather_emissions import read_shared_weather_emission
from .shared_weather_scoring import score_shared_weather
from .weather_score_targets import POLICY_ID
from weather_learning.production_queue import CONTRACT,ProductionQueue
from weather_learning.marginal_outcomes import captured_observations,load_observation,observation_key
from household_job_budget import AdmissionDeferred

MAX_RECOVERY_ARCHIVE_RECEIPTS=32768
CALENDAR_ZONE=ZoneInfo('America/Denver')
RETAINED_LABEL_DAY_LIMIT=64
RETAINED_LABEL_HINT_BYTES=1024**2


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
        rows = {}
        if emission['score_rows']:
            rows = {identity(row): row for row in original['production']['rows']}
        with self.connect() as db:
            db.execute('INSERT OR IGNORE INTO shared_weather_emissions VALUES(?,?)',(pin,emission['production_issue_id']))
            for ref in emission['score_rows']:
                frame=rows[ref['row_sha256']]['forecast'];key=identity(dict(issue=emission['production_issue_id'],row=ref['row_sha256'],policy=POLICY_ID))
                # Partial/final confirmations of one prediction are one target.
                db.execute('INSERT OR IGNORE INTO shared_weather_targets VALUES(?,?,?,?,?,?)',(key,pin,ref['row_sha256'],frame['target_end'],frame['target_start'],frame['kind']))
        return True

    @staticmethod
    def _known_emission_ids(db, paths, guard):
        known = set()
        for offset in range(0, len(paths), 128):
            guard()
            pins = [path.stem for path in paths[offset:offset + 128]]
            placeholders = ','.join('?' for _ in pins)
            rows = db.execute(f'SELECT id FROM shared_weather_emissions WHERE id IN ({placeholders})', pins)
            known.update(row[0] for row in rows)
        return known

    @staticmethod
    def _discovery_order(archive,limit,guard):
        if len(archive)<=limit or limit<2:
            return [(p,True) for p in archive[:limit]]
        # Arrival time is only a shortlist hint. Full admission still reads the
        # original forecast, declaration and confirmation independently.
        def arrivals():
            for i,path in enumerate(archive[1:]):
                if i%128==0:guard()
                try:mtime=path.lstat().st_mtime_ns
                except FileNotFoundError:continue
                yield mtime,path
        priority=[]
        recent = [path for _, path in heapq.nlargest(32, arrivals())]
        priority_slots = min(4, limit // 2)
        pools = [(recent, priority_slots)]
        if limit == 32:
            pools = [(recent[:16], 2), (archive[1:129], 4)]
        inspected = set()
        for pool, slots in pools:
            taken = 0
            for path in pool:
                if path in inspected:
                    continue
                guard()
                inspected.add(path)
                try:
                    receipt = loads(read_private_file(path, 128 * 1024)[0])
                except (OSError, ValueError, RecursionError):
                    continue
                if isinstance(receipt, dict) and receipt.get('emission_id') == path.stem and receipt.get('score_rows'):
                    priority.append(path)
                    taken += 1
                    if taken == slots:
                        break
        selected=set(priority)
        # Always advance at least once in cursor order. Priority attempts must
        # never move the durable archive cursor beyond uninspected receipts.
        order=[(archive[0],True)]+[(p,False) for p in priority]
        for path in archive[1:]:
            if len(order)>=limit:break
            if path not in selected:order.append((path,True))
        return order

    def recover_shared(self,*,guard,limit=32,seconds=None):
        if type(limit) is not int or not 1<=limit<=32:raise ValueError('bounded shared recovery required')
        if seconds is not None and (type(seconds) is not int or not 1<=seconds<=85):
            raise ValueError('bounded discovery time required')
        deadline=None if seconds is None else time.monotonic()+seconds
        root=self.shared_store/'weather-emissions'
        # Cover the projected four-week confirmation population while keeping
        # discovery separate from the larger publisher inventory allowance.
        paths=sorted(p for p in entries(root,maximum=MAX_RECOVERY_ARCHIVE_RECEIPTS)
                     if p.suffix=='.json' and DIGEST.fullmatch(p.stem)) if root.exists() else []
        guard()
        with self.connect() as db:
            row=db.execute('SELECT after_name FROM shared_weather_recovery WHERE id=1').fetchone()
            known=self._known_emission_ids(db,paths,guard)
        after='' if row is None else row[0]
        unknown=[p for p in paths if p.stem not in known]
        # Fill the original validation allowance across the cursor boundary.
        archive=[p for p in unknown if p.name>after]+[p for p in unknown if p.name<=after]
        chosen=self._discovery_order(archive,limit,guard)
        recovered=legacy=invalid=inspected=0
        cursor=after if chosen else ''
        for path,advance_cursor in chosen:
            guard()
            if deadline is not None and time.monotonic()>=deadline:
                break
            inspected+=1
            if advance_cursor:cursor=path.name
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

    def due_shared(self,scope,now,limit,*,observation_policy_sha256=None,guard=lambda:None):
        ordered=self._due_windows(scope, now, limit, shared=True)
        if len(ordered)<2 or observation_policy_sha256 is None:
            return ordered
        retained = self._retained_label_candidate(scope, now, observation_policy_sha256, ordered, guard)
        recent = self._recent_wind_candidate(scope, now, ordered, guard) if len(ordered) >= 3 else None
        # Keep the ordinary head, including an imminent acquisition deadline.
        # Give one recent wind window a turn alongside retained-label replay.
        priority = [row for row in (recent, retained) if row is not None]
        return [ordered[0], *priority, *ordered[1:limit-len(priority)]]

    def _recent_wind_candidate(self, scope, now, ordered, guard):
        """Rotate one slot among recent mature wind hours outside the backlog head."""
        present = {(start, target) for _, _, _, target, start, kind in ordered if kind == 'wind'}
        floor = now - timedelta(hours=24)
        mature = now - timedelta(seconds=CONTRACT['maturity_seconds'])
        guard()
        with self.connect() as db:
            db.execute('BEGIN')
            due = db.execute("""
                SELECT t.start, t.target, MIN(t.id)
                FROM shared_weather_targets t
                LEFT JOIN shared_weather_scores s ON s.scope=? AND s.id=t.id
                LEFT JOIN shared_weather_attempts a ON a.scope=? AND a.id=t.id
                WHERE t.kind='wind' AND t.target>=? AND t.target<=?
                    AND s.id IS NULL AND (a.reason IS NULL OR a.reason!='expired')
                    AND (a.retry IS NULL OR a.retry<=?)
                GROUP BY t.start, t.target ORDER BY t.target, t.start LIMIT 24
            """, (scope, scope, floor.isoformat(), mature.isoformat(), now.isoformat())).fetchall()
            candidates = [key for start, target, key in due if (start, target) not in present]
            if not candidates:
                return None
            key = candidates[int(now.timestamp() // 1800) % len(candidates)]
            guard()
            return db.execute('SELECT id,emission,row,target,start,kind FROM shared_weather_targets WHERE id=?',
                              (key,)).fetchone()

    def _retained_label_candidate(self,scope,now,policy,ordered,guard):
        # Rotate through complete local days. Neither expected errors nor the
        # availability of a model variant determines the order of outcomes.
        past_days=CONTRACT['arrival_allowance_days']
        offset=1+int(now.timestamp()//1800)%past_days
        day=now.astimezone(CALENDAR_ZONE).date()-timedelta(days=offset)
        begin=datetime.combine(day,local_time.min,CALENDAR_ZONE).astimezone(timezone.utc)
        end=datetime.combine(day+timedelta(days=1),local_time.min,CALENDAR_ZONE).astimezone(timezone.utc)
        mature=now-timedelta(seconds=CONTRACT['maturity_seconds'])
        present={(kind,start,target) for _,_,_,target,start,kind in ordered}
        deadline=time.monotonic()+0.25
        guard()
        with self.connect() as db:
            db.execute('BEGIN')
            labels=db.execute("""
                SELECT t.kind,t.start,t.target,MIN(t.id)
                FROM shared_weather_targets t
                LEFT JOIN shared_weather_scores s ON s.scope=? AND s.id=t.id
                LEFT JOIN shared_weather_attempts a ON a.scope=? AND a.id=t.id
                WHERE s.id IS NULL AND (a.reason IS NULL OR a.reason!='expired')
                    AND (a.retry IS NULL OR a.retry<=?)
                    AND t.target>=? AND t.target<? AND t.target<=?
                GROUP BY t.target,t.kind,t.start ORDER BY t.target,t.kind,t.start LIMIT ?
            """,(scope,scope,now.isoformat(),begin.isoformat(),end.isoformat(),
                  mature.isoformat(),RETAINED_LABEL_DAY_LIMIT+1)).fetchall()
            if len(labels)>RETAINED_LABEL_DAY_LIMIT:
                return None
            for kind,start,target,key in labels:
                guard()
                if time.monotonic()>=deadline:
                    break
                if (kind,start,target) in present:
                    continue
                try:
                    work=dict(kind=kind,start=start,end=target)
                    pin=observation_key(work,policy)
                    path=self.state.root/'weather-outcomes'/(pin+'.marginal.json')
                    label=load_observation(loads(read_private_file(path,RETAINED_LABEL_HINT_BYTES)[0])).to_dict()
                    acquired=clock(label['available_at'])
                    target_end=clock(target)
                    timely=target_end<=acquired<=min(now,target_end+timedelta(days=past_days))
                    matches=(label['kind'],label['target_start'],label['target_end'],label['observation_policy_sha256'])==(kind,start,target,policy)
                except (OSError,ValueError,KeyError,TypeError,RecursionError):
                    continue
                if matches and timely and label['measurement_health_qualified'] is True and time.monotonic()<deadline:
                    return db.execute('SELECT id,emission,row,target,start,kind FROM shared_weather_targets WHERE id=?',(key,)).fetchone()
        return None

    @staticmethod
    def pending_maturity(db,scope,now):
        # These are acquisition deadlines. An on-time retained observation
        # can still be scored after the deadline.
        rows=db.execute("""
            SELECT CASE
                WHEN t.target > ? THEN 'immature'
                WHEN t.target < ? THEN 'past_deadline'
                WHEN t.target <= ? THEN 'deadline_within_24h'
                ELSE 'open' END, COUNT(*)
            FROM shared_weather_targets t
            LEFT JOIN shared_weather_scores s ON s.scope=? AND s.id=t.id
            LEFT JOIN shared_weather_attempts a ON a.scope=? AND a.id=t.id
            WHERE s.id IS NULL AND (a.reason IS NULL OR a.reason!='expired')
            GROUP BY 1
        """, ((now-timedelta(minutes=2)).isoformat(), (now-timedelta(days=7)).isoformat(),
              (now-timedelta(days=6)).isoformat(), scope, scope))
        counts=dict(immature=0,open=0,deadline_within_24h=0,past_deadline=0)
        counts.update(rows)
        return counts

    def defer_shared(self,scope,key,now,reason):
        with self.connect() as db:db.execute('INSERT OR REPLACE INTO shared_weather_attempts VALUES(?,?,?,?)',(scope,key,(now+timedelta(hours=1)).isoformat(),reason))


def monitor_shared_weather(queue,*,now,observation_policy_sha256,read_observation,limit,clock_now,guard,prepared_recovery=None,can_start_target=lambda:True):
    from weather_learning.evidence import utc
    now=clock(now) if isinstance(now,str) else utc(now)
    if type(limit) is not int or not 0<=limit<=48:raise ValueError('existing shared observation allowance required')
    if not isinstance(observation_policy_sha256,str) or not DIGEST.fullmatch(observation_policy_sha256):raise ValueError('original observation policy required')
    scope=shared_weather_scope(observation_policy_sha256)
    recovery=queue.recover_shared(guard=guard) if prepared_recovery is None else prepared_recovery
    attempted=completed=raw_callbacks=0;withheld={}
    failures_by_stage={}
    missing_labels=set()
    def defer(key,reason):
        withheld[reason]=withheld.get(reason,0)+1;queue.defer_shared(scope,key,now,reason)
    # Expired targets without a retained label require no original validation
    # or observation read. Inspect at most 48 rows, even on an expired backlog.
    validation_slots=limit
    prioritize=observation_policy_sha256 if limit>1 and can_start_target() else None
    for key,pin,row,target,start,kind in queue.due_shared(scope,now,48 if limit else 0,
            observation_policy_sha256=prioritize,guard=guard):
        guard()
        if not can_start_target():
            break
        work=dict(kind=kind,start=start,end=target)
        observation_pin=observation_key(work,observation_policy_sha256)
        if now>clock(target)+timedelta(days=7) and not (queue.state.root/'weather-outcomes'/(observation_pin+'.marginal.json')).exists():
            defer(key,'expired');continue
        if validation_slots==0:continue
        validation_slots-=1
        stage='retained_observation'
        try:
            def validate_membership():
                nonlocal stage
                stage='forecast_confirmation'
                emission,_,_=read_shared_weather_emission(queue.shared_store,pin)
                if row not in {r['row_sha256'] for r in emission['score_rows']}:
                    raise ValueError('original shared target differs')
            requested=False
            def acquire(request,assessed):
                nonlocal requested,attempted,raw_callbacks,stage
                validate_membership()
                requested=True
                attempted+=1
                # Distinct forecasts retain their own validation and retry.
                # Only the raw missing-label query is shared in this pass.
                if observation_pin in missing_labels:
                    stage='observation_admission'
                    return None
                stage='observation_acquisition'
                raw_callbacks+=1
                value=read_observation(request,assessed)
                stage='observation_admission'
                return value
            captured=captured_observations(queue.state,[work],now=now,observation_policy_sha256=observation_policy_sha256,
                read=acquire,apply=True,clock=clock_now,guard=guard)
            observation=captured.get(observation_pin)
            if observation is None:
                missing_labels.add(observation_pin)
                defer(key,'missing_outcome')
                continue
            if clock(observation.to_dict()['available_at'])>clock(target)+timedelta(days=7):
                if not requested:
                    validate_membership()
                    attempted+=1
                defer(key,'expired');continue
            # The scorer validates the original and its row before computing
            # anything. A retained, timely label needs only that validation.
            stage='original_score_replay'
            score=score_shared_weather(queue.shared_store,emission_id=pin,row_sha256=row,observation=observation,assessed_at=max(now,clock_now()).isoformat())
            if not requested:attempted+=1
        except (TimeoutError,AdmissionDeferred,MemoryError):raise
        except (OSError,ValueError,KeyError,TypeError):
            failures_by_stage[stage]=failures_by_stage.get(stage,0)+1
            defer(key,'original_or_outcome_unqualified')
            continue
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
        maturity=queue.pending_maturity(db,scope,now)
        expired=db.execute("SELECT COUNT(*) FROM shared_weather_attempts WHERE scope=? AND reason='expired'",(scope,)).fetchone()[0]
    return dict(status='assessed',scope_id=scope,observations_attempted=attempted,completed_scores=total,new_scores=completed,pending=sum(maturity.values()),pending_by_acquisition_window=maturity,
                acquisition_windows_as_of=now.isoformat(),expired=expired,recovery=recovery,withheld=withheld,
                raw_observation_callbacks=raw_callbacks,qualification_failures_by_stage=failures_by_stage,
                automatic_actuation=False)


def shared_weather_scope(observation_policy_sha256):
    if not isinstance(observation_policy_sha256,str) or not DIGEST.fullmatch(observation_policy_sha256):raise ValueError('original observation policy required')
    from hashlib import sha256
    from weather_learning.production_queue import _producer
    return identity(dict(observation_policy=observation_policy_sha256,score_policy=POLICY_ID,metric_producer=_producer(),
        shared_sources={name:sha256(Path(__file__).with_name(name).read_bytes()).hexdigest() for name in ('shared_weather_scoring.py','shared_weather_emissions.py','weather_score_targets.py')}))
