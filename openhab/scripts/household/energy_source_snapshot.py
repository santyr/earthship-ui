"""Declared bank parameters and topology-bound AC load share one frozen clock."""
from dataclasses import dataclass
from datetime import timedelta
import re
from .codec import canonical,loads,identity
from .control_contracts import instant
from .snapshot import HouseholdSnapshot
from .model_snapshot import MAX_SOURCE_BYTES
from .weather_snapshot import WeatherSnapshot
from .weather_context import PreparedWeatherContext,MAX_GOOGLE_BYTES as MAX_WEATHER_BYTES
from .energy_configuration import PreparedEnergyConfiguration,project_energy_configuration,MAX_BYTES

CONTEXT_SCHEMA='earthship-household-energy-source-context/v1'


def _configuration_row(role,value,unit,configuration,projection):
    original=configuration.to_dict();source=original['bank_source'];bank=projection['bank']
    reason=bank['reason'] if bank['status']=='unavailable' else 'nominal_capacity_unavailable' if value is None else None
    return dict(value=value,unit=unit,reason=reason,evidence=dict(source_role=role,source_identity=source['source_identity'],
        digest=source['sha256'],source_epoch=None,hardware_epoch=None,observed_at=None,received_at=source['available_at'],
        available_at=source['available_at'],valid_until=bank.get('effective_until'),assessed_at=projection['as_of'],
        quality='retained_configuration_context',reason=reason,parent_digests=[original['configuration_sha256']]))


def _render(source,weather,configuration,revision):
    from .weather_snapshot import _render as render_weather
    original=HouseholdSnapshot(canonical(render_weather(source,weather,revision)))
    return _apply_configuration(original.to_dict(),configuration)


def _apply_configuration(document,configuration,*,schema='earthship-household-snapshot/v5',base_field='base_weather_snapshot_id'):
    """One original bank/topology/load transform for both operational inputs."""
    doc=loads(canonical(document));base_id=doc.pop('snapshot_id');at=instant(doc['as_of'])
    doc['created_at']=max(instant(doc['created_at']),instant(configuration.to_dict()['created_at'])).isoformat()
    projection=project_energy_configuration(configuration,as_of=at);bank=projection['bank'];topology=projection['load_topology']
    energy=doc['domains']['energy']
    energy['physical_bank_epoch']=_configuration_row('physical_bank_epoch',bank.get('epoch_id'),'identity',configuration,projection)
    energy['nominal_bank_kwh']=_configuration_row('nominal_bank_kwh',bank.get('nominal_usable_kwh'),'kWh',configuration,projection)
    energy['nominal_bank_capacity_ah']=_configuration_row('nominal_bank_capacity_ah',bank.get('nominal_capacity_ah'),'Ah',configuration,projection)
    ac=energy['inverter_output_w'];load=loads(canonical(ac));ref=load['evidence']
    load['basis']=topology.get('basis')
    if ref is not None:
        original_digest=ref['digest']
        ref['source_role']='estimated_load_w'
        ref['parent_digests']=list(dict.fromkeys([*ref['parent_digests'],*([original_digest] if original_digest is not None else []),projection['configuration_sha256']]))
        if topology['status']=='attested' and topology['effective_until'] is not None and ref['valid_until'] is not None:
            ref['valid_until']=min(instant(ref['valid_until']),instant(topology['effective_until'])).isoformat()
        ref['digest']=None if original_digest is None else identity(dict(source_role='estimated_load_w',original_inverter_evidence_sha256=original_digest,
            configuration_sha256=projection['configuration_sha256'],topology=topology,valid_until=ref['valid_until']))
    if topology['status']!='attested':load.update(value=None,reason=topology['reason'])
    elif ac['value'] is None or ac['reason'] is not None or ref is None or ref['quality']!='qualified':
        load.update(value=None,reason=ac['reason'] or 'source_unqualified')
    elif (ref['observed_at'] is None or instant(ref['observed_at'])<instant(topology['effective_from']) or
          instant(ref['observed_at'])<instant(topology['cutover']) or
          topology['effective_until'] is not None and instant(ref['observed_at'])>=instant(topology['effective_until'])):
        load.update(value=None,reason='observation_outside_topology')
    if ref is not None and load['value'] is None:
        ref.update(quality='unavailable',reason=load['reason'])
    energy['estimated_load_w']=load
    ages=doc['temporal_policy']['max_age_seconds']
    if 'inverter_output_w' in ages:ages['estimated_load_w']=ages['inverter_output_w']
    doc['temporal_policy']['requirements']['household_ac_load']=['estimated_load_w']
    complete=load['value'] is not None and load['reason'] is None
    doc['completeness']['household_ac_load']=complete
    doc['capability_reasons']['household_ac_load']=None if complete else 'required_source_unavailable'
    doc.update(schema=schema,**{base_field:base_id},
        energy_configuration_sha256=projection['configuration_sha256'],energy_configuration_context=projection,
        energy_configuration_scope='original_declared_bank_and_attested_ac_topology')
    # The new policy's identity covers its added load requirement, not a bank calibration.
    doc['config_revision']=identity(doc['temporal_policy'])
    return doc


@dataclass(frozen=True)
class EnergySourceSnapshot(WeatherSnapshot):
    original_energy_configuration:bytes

    def __post_init__(self):
        HouseholdSnapshot.__post_init__(self)
        for data,maximum in ((self.original_source,MAX_SOURCE_BYTES),(self.original_weather,MAX_WEATHER_BYTES),(self.original_energy_configuration,MAX_BYTES)):
            if not isinstance(data,bytes) or len(data)>maximum:raise ValueError('bounded immutable original energy sources required')
        doc=loads(self.content)
        if doc.get('schema')!='earthship-household-snapshot/v5' or doc.get('planner_authority')!='none':raise ValueError('original energy-source snapshot required')
        weather=PreparedWeatherContext(self.original_weather);configuration=PreparedEnergyConfiguration(self.original_energy_configuration)
        if canonical(_render(loads(self.original_source),weather,configuration,doc['code_revision']))!=self.content:
            raise ValueError('original energy-source snapshot differs')
        object.__setattr__(self,'weather',weather)

    @property
    def energy_configuration(self):return PreparedEnergyConfiguration(self.original_energy_configuration)

    @property
    def source_context(self):return dict(schema=CONTEXT_SCHEMA,power_receipt=self.source_receipt,
        weather_inputs=self.weather.to_dict(),energy_configuration=self.energy_configuration.to_dict())


def bind_energy_source_snapshot(*,source_receipt,source_runtime_manifest,weather_context,energy_configuration,code_revision):
    if not isinstance(weather_context,PreparedWeatherContext) or not isinstance(energy_configuration,PreparedEnergyConfiguration):
        raise ValueError('original prepared weather and configuration required')
    from .power_snapshot import replay_power_snapshot
    source=replay_power_snapshot(source_receipt,runtime_manifest=source_runtime_manifest)
    return EnergySourceSnapshot(canonical(_render(source,weather_context,energy_configuration,code_revision)),
        canonical(source),canonical(weather_context.to_dict()),canonical(energy_configuration.to_dict()))


def restore_energy_source_snapshot(document,context):
    if (not isinstance(context,dict) or set(context)!={'schema','power_receipt','weather_inputs','energy_configuration'} or
        context['schema']!=CONTEXT_SCHEMA):raise ValueError('closed original energy source context required')
    value=EnergySourceSnapshot(canonical({k:v for k,v in document.items() if k!='snapshot_id'}),
        canonical(context['power_receipt']),canonical(context['weather_inputs']),canonical(context['energy_configuration']))
    if value.snapshot_id!=document['snapshot_id']:raise ValueError('original energy source snapshot identity differs')
    return value


INDEPENDENT_SCHEMA='earthship-household-independent-energy-source-context/v1'


def _render_independent(source,configuration,*,issue,created_at,code_revision):
    """Interpret retained observations at issue without a thermal descendant.

    Source-producer/decoder verification is the coordinator's prerequisite.
    This validates identities and clocks; it does not execute a different
    decoder under the original runtime's asserted manifest.
    """
    try:return _render_independent_checked(source,configuration,issue=issue,created_at=created_at,code_revision=code_revision)
    except (KeyError,TypeError,AttributeError,IndexError) as error:
        raise ValueError('malformed independent energy source') from error


def _render_independent_checked(source,configuration,*,issue,created_at,code_revision):
    from .power_snapshot import RECEIPT_FIELDS,MAX_BYTES as POWER_BYTES
    if (not isinstance(source,dict) or set(source)!=RECEIPT_FIELDS or source['schema']!='earthship-household-power-snapshot-receipt/v1' or
            source['automatic_actuation'] is not False or len(canonical(source))>POWER_BYTES or
            source['receipt_sha256']!=identity({k:v for k,v in source.items() if k!='receipt_sha256'})):
        raise ValueError('original independent energy source receipt required')
    if not isinstance(code_revision,str) or not re.fullmatch('[a-f0-9]{40}',code_revision):raise ValueError('explicit independent energy code revision required')
    original=source['snapshot']
    if not isinstance(original,dict) or original.get('schema')!='earthship-household-snapshot/v2' or original.get('planner_authority')!='none':
        raise ValueError('original expanded power snapshot required')
    source_id=original['snapshot_id']
    if identity({k:v for k,v in original.items() if k!='snapshot_id'})!=source_id:raise ValueError('original power snapshot identity differs')
    issue=instant(issue);created=instant(created_at)
    if not instant(original['as_of'])<=instant(original['created_at'])<=issue<=created:
        raise ValueError('independent energy observation or construction clock differs')
    if instant(configuration.to_dict()['created_at'])>issue:raise ValueError('energy configuration unavailable before issue')
    body=loads(canonical({k:v for k,v in original.items() if k!='snapshot_id'}))
    body.update(as_of=issue.isoformat(),created_at=created.isoformat(),code_revision=code_revision)
    policy=body['temporal_policy'];rows={name:row for domain in body['domains'].values() for name,row in domain.items()}
    for role,row in rows.items():
        ref=row.get('evidence')
        if ref is None or ref['quality'] not in ('qualified','derived_context') or row['reason'] is not None:continue
        observed=instant(ref['observed_at'] or ref['received_at']);reason=None
        if instant(ref['available_at'])>issue or instant(ref['assessed_at'])>issue:reason='future_source'
        elif issue>=instant(ref['valid_until']):reason='expired_source'
        elif issue-observed>timedelta(seconds=policy['max_age_seconds'][role]):reason='source_too_old'
        if reason is not None:row.update(value=None,reason=reason)
    for name,roles in policy['requirements'].items():
        complete=all(rows[role]['value'] is not None and rows[role]['reason'] is None for role in roles)
        if complete:
            stamps=[instant(rows[role]['evidence']['observed_at'] or rows[role]['evidence']['received_at']) for role in roles]
            complete=(max(stamps)-min(stamps)).total_seconds()<=policy['max_skew_seconds']
        body['completeness'][name]=complete
        body['capability_reasons'][name]=None if complete else 'required_source_unavailable'
    base=HouseholdSnapshot(canonical(body)).to_dict()
    value=_apply_configuration(base,configuration,schema='earthship-household-snapshot/v8',base_field='base_power_snapshot_id')
    value.update(original_power_snapshot_id=source_id,source_receipt_sha256=source['receipt_sha256'])
    return value


@dataclass(frozen=True)
class IndependentEnergySnapshot(HouseholdSnapshot):
    original_source:bytes
    original_energy_configuration:bytes

    def __post_init__(self):
        HouseholdSnapshot.__post_init__(self)
        if not isinstance(self.original_source,bytes) or len(self.original_source)>MAX_SOURCE_BYTES:
            raise ValueError('bounded original independent source required')
        configuration=PreparedEnergyConfiguration(self.original_energy_configuration);doc=loads(self.content)
        if doc.get('schema')!='earthship-household-snapshot/v8' or doc.get('planner_authority')!='none':raise ValueError('original independent energy snapshot required')
        rebuilt=_render_independent(loads(self.original_source),configuration,issue=doc['as_of'],created_at=doc['created_at'],code_revision=doc['code_revision'])
        if canonical(rebuilt)!=self.content:raise ValueError('independent energy interpretation differs')

    @property
    def energy_configuration(self):return PreparedEnergyConfiguration(self.original_energy_configuration)

    @property
    def source_receipt(self):return loads(self.original_source)

    @property
    def source_context(self):return dict(schema=INDEPENDENT_SCHEMA,power_receipt=self.source_receipt,energy_configuration=self.energy_configuration.to_dict())


def bind_independent_energy_snapshot(*,source_receipt,energy_configuration,issue,created_at,code_revision):
    if not isinstance(energy_configuration,PreparedEnergyConfiguration):raise ValueError('original energy configuration required')
    document=_render_independent(source_receipt,energy_configuration,issue=issue,created_at=created_at,code_revision=code_revision)
    return IndependentEnergySnapshot(canonical(document),canonical(source_receipt),energy_configuration.content)


def restore_independent_energy_snapshot(document,context):
    if not isinstance(context,dict) or set(context)!={'schema','power_receipt','energy_configuration'} or context['schema']!=INDEPENDENT_SCHEMA:
        raise ValueError('closed original independent energy context required')
    snapshot=IndependentEnergySnapshot(canonical({k:v for k,v in document.items() if k!='snapshot_id'}),
        canonical(context['power_receipt']),canonical(context['energy_configuration']))
    if snapshot.snapshot_id!=document['snapshot_id']:raise ValueError('independent energy snapshot identity differs')
    return snapshot
