"""Dated preparation custody through exact existing original parent files.

This validator reads original receipts using their real filesystem identities.
Private copies supply independent byte custody, never replacement signatures.
No inference, source selection, lifetime policy or collection is performed.
"""
from pathlib import Path
from hashlib import sha256
from .codec import canonical,loads,identity
from .state_fields import clock,DIGEST
from .state_storage import read_private_file,require_private_directory,MAX_ARCHIVE_BYTES,MAX_OBJECTS
from .state_archive_catalog import snapshot_catalog,catalog_rows,revalidate,signature,MAX_FILE
from .state_archive_scan import _index,_sources,PARSER_ROOT
from .state_archive_snapshot import _read_copy,_read_manifest,_document
from .weather_blob_storage import _unpack

SCHEMAS={f'earthship-independent-forecast-preparation/v{v}' for v in (1,2,3,4)}
SCHEMA='earthship-preparation-parent-custody/v1'


class OriginalParentCustody:
    def __init__(self,catalog,*,snapshot_path,snapshot_sha256,guard=lambda:None):
        self.guard=guard;self.catalog=snapshot_catalog(catalog)
        self.path=Path(snapshot_path)
        if (not self.path.is_absolute() or self.path.resolve()!=self.path or self.path.name!='SNAPSHOT.json' or
                not isinstance(snapshot_sha256,str) or not DIGEST.fullmatch(snapshot_sha256)):
            raise ValueError('explicit pinned literal archive snapshot required')
        require_private_directory(self.path.parent);self.pin=snapshot_sha256
        self.manifest_signature=signature(self.path);guard()
        raw=read_private_file(self.path,MAX_FILE)[0]
        if canonical(loads(raw))!=raw or sha256(raw).hexdigest()!=self.pin:
            raise ValueError('same canonical pinned archive snapshot required')
        self.metadata_directory_signature=signature(self.path.parent)
        value,paged,self.metadata_signatures=_read_manifest(loads(raw),self.path.parent,guard)
        value=_document(value,paged=paged)
        if (any(value[k] is not False for k in ('source_lease_active','source_archive_modified',
                'live_consumer_inventory_qualified','collection_authorized','automatic_actuation')) or
                not clock(value['capture_started_at'])<=clock(value['source_capture_finished_at'])<=clock(value['completed_at']) or
                type(value['maximum_store_bytes']) is not int or not 1<=value['maximum_store_bytes']<=MAX_ARCHIVE_BYTES):
            raise ValueError('dated non-authoritative archive snapshot required')
        source=value['source_index'];private=value['archive_index']
        source=_index(source,parser_root=Path(source['parser_root']))
        private=_index(private,parser_root=Path(private['parser_root']))
        self.live=Path(source['store']);self.copied=Path(private['store'])
        if (self.copied!=self.path.parent/'archive' or self.copied!=Path(self.catalog['store']) or
                self.live==self.copied or self.live in self.copied.parents or self.copied in self.live.parents or
                source['parser_root']!=private['parser_root'] or source['parser_sources']!=private['parser_sources'] or
                source['total_bytes']!=private['total_bytes'] or source['total_bytes']>value['maximum_store_bytes']):
            raise ValueError('separate byte-bound original and copied namespaces required')
        self.capture_root=Path(source['parser_root']);self.capture_sources=source['parser_sources']
        self.originals={r['path']:r for r in source['files']};copies={r['path']:r for r in private['files']}
        self.rows={r['path']:r for r in catalog_rows(self.catalog,guard=guard)}
        self.ids={r['id']:name for name,r in self.rows.items()}
        pins=value['file_sha256']
        if (not isinstance(pins,dict) or set(pins)!=set(self.originals) or set(pins)!=set(copies) or
                set(pins)!=set(self.rows) or len(self.ids)!=len(self.rows)):
            raise ValueError('complete original/copy/catalog byte inventory required')
        for name,row in self.rows.items():
            guard();original=self.originals[name];copied=copies[name]
            if (original['bucket']!=copied['bucket'] or original['signature'][5]!=row['bytes'] or
                    row['signature']!=copied['signature'] or pins[name]!=row['bytes_sha256'] or
                    not isinstance(pins[name],str) or not DIGEST.fullmatch(pins[name])):
                raise ValueError('same original and copied object bytes required')
        self.snapshot_id=value['snapshot_id'];self.validation_sources=_sources(guard)
        self.binding=dict(schema='earthship-original-parent-custody-binding/v1',catalog_id=self.catalog['catalog_id'],
            snapshot_id=self.snapshot_id,snapshot_path=str(self.path),snapshot_sha256=self.pin,
            original_store=str(self.live),copied_store=str(self.copied),capture_parser_root=str(self.capture_root),
            capture_parser_sources_id=identity(self.capture_sources),validator_root=str(PARSER_ROOT),
            validator_sources_id=identity(self.validation_sources))
        self.binding['binding_id']=identity(self.binding)
        self._verify()

    def _verify(self):
        self.guard();revalidate(self.catalog,guard=self.guard)
        if (_sources(self.guard,root=self.capture_root)!=self.capture_sources or
                _sources(self.guard)!=self.validation_sources):
            raise ValueError('original capture or validation sources changed')
        self._terminal(set())

    def _terminal(self,names):
        if self.metadata_signatures and (signature(self.path.parent)!=self.metadata_directory_signature or
                any(signature(self.path.parent/name)!=sig for name,sig in self.metadata_signatures.items())):
            raise ValueError('snapshot metadata changed during parent custody')
        # No callbacks after these final checks can alter an earlier parent.
        for name in names:
            if signature(self.live/name)!=self.originals[name]['signature'] or signature(self.copied/name)!=self.rows[name]['signature']:
                raise ValueError('original or copied parent changed at boundary')
        for root,sources in ((self.capture_root,self.capture_sources),(PARSER_ROOT,self.validation_sources)):
            for name,pin in sources.items():
                if signature(root/name)!=pin['signature']:raise ValueError('parser source changed at boundary')
        if signature(self.path)!=self.manifest_signature or sha256(read_private_file(self.path,MAX_FILE)[0]).hexdigest()!=self.pin:
            raise ValueError('pinned archive snapshot changed')

    def _closure(self,object_id):
        if not isinstance(object_id,str) or object_id not in self.ids:raise ValueError('cataloged original preparation required')
        pending=[self.ids[object_id]];names=set()
        while pending:
            self.guard();name=pending.pop()
            if name in names:continue
            if name not in self.rows or len(names)>=MAX_OBJECTS:raise ValueError('bounded closed original parent graph required')
            names.add(name);pending.extend(self.rows[name]['required_paths'])
        return names

    def _check_bytes(self,names,*,original_hash_mode='buffered/v1'):
        if original_hash_mode not in ('buffered/v1','rwf_dontcache/v1'):
            raise ValueError('explicit supported original hash mode required')
        for name in sorted(names):
            self.guard();row=self.rows[name];path=self.live/name
            if signature(path)!=self.originals[name]['signature']:raise ValueError('original parent signature changed')
            if original_hash_mode=='rwf_dontcache/v1':
                from .state_original_hash import original_sha256
                pin=original_sha256(path,expected_signature=self.originals[name]['signature'],guard=self.guard)
            else:
                raw=read_private_file(path,MAX_FILE)[0];pin=sha256(raw).hexdigest()
            if signature(path)!=self.originals[name]['signature'] or pin!=row['bytes_sha256']:
                raise ValueError('original parent bytes changed')
            path=self.copied/name
            if signature(path)!=row['signature']:raise ValueError('copied parent signature changed')
            raw=_read_copy(path)
            if signature(path)!=row['signature'] or sha256(raw).hexdigest()!=row['bytes_sha256']:
                raise ValueError('copied parent bytes changed')

    def _blob_payload(self,name,names):
        if name not in names or name not in self.rows or Path(name).parent.as_posix()!='weather-blobs':
            raise ValueError('declared original blob parent required')
        row=self.rows[name];path=self.copied/name
        if signature(path)!=row['signature']:raise ValueError('copied blob parent changed')
        raw=_read_copy(path);outer=loads(raw)
        if (signature(path)!=row['signature'] or sha256(raw).hexdigest()!=row['bytes_sha256'] or canonical(outer)!=raw or
                set(outer)!=set('schema bytes_sha256 uncompressed_bytes gzip_base64'.split()) or outer['schema']!='earthship-weather-original-blob/v1'):
            raise ValueError('same canonical original blob parent required')
        payload=_unpack(outer['gzip_base64']);pin=sha256(payload).hexdigest()
        if type(outer['uncompressed_bytes']) is not int or outer['uncompressed_bytes']!=len(payload) or outer['bytes_sha256']!=pin or Path(name).stem!=pin:
            raise ValueError('same original blob payload bytes required')
        return payload

    def validate_thermal_result(self,object_id):
        """Validate an independent retained result without inventing a handoff."""
        try:return self._validate_thermal_result(object_id)
        except (KeyError,TypeError,AttributeError,IndexError) as error:
            raise ValueError('malformed original thermal result custody') from error

    def _validate_thermal_result(self,object_id):
        from . import weather_originals as storage
        from .thermal_inputs import FrozenThermalInputs
        from .thermal_result_originals import restore_thermal_result_original,SCHEMAS as THERMAL_SCHEMAS
        names=self._closure(object_id);name=self.ids[object_id]
        self._check_bytes(names,original_hash_mode='rwf_dontcache/v1')
        value=loads(self._blob_payload(name,names))
        if value.get('schema') not in THERMAL_SCHEMAS:raise ValueError('registered original thermal result required')
        capsule=self._blob_payload('weather-blobs/'+value['input_capsule_sha256']+'.json',names);data=loads(capsule)
        buffers=tuple((path,self._blob_payload('weather-blobs/'+entry['bytes_sha256']+'.json',names))
            for path,entry in sorted(data['native_sources'].items()))
        frozen=FrozenThermalInputs(capsule,buffers);opened=set()
        def checked(path):
            self.guard()
            if not path.is_absolute() or path.resolve()!=path or not path.is_relative_to(self.live):
                raise ValueError('literal original thermal parent read required')
            relative=path.relative_to(self.live).as_posix()
            if relative not in names or signature(path)!=self.originals[relative]['signature']:
                raise ValueError('original thermal read outside declared unchanged parent closure')
            opened.add(relative)
        with storage.original_read_guard(checked),storage.retained_input_reads():
            weather=None if value['schema']=='earthship-thermal-result-original/v1' else storage.read_weather_inputs(self.live,value['weather_input_retention'])
            restored=restore_thermal_result_original(value,frozen=frozen,weather=weather)
        self._check_bytes(names,original_hash_mode='rwf_dontcache/v1');self._verify();self._terminal(names)
        result=dict(schema='earthship-thermal-result-parent-custody/v1',binding_id=self.binding['binding_id'],
            catalog_id=self.catalog['catalog_id'],snapshot_id=self.snapshot_id,object_id=object_id,
            original_bytes_sha256=self.rows[name]['bytes_sha256'],payload_schema=value['schema'],payload_bytes_sha256=Path(name).stem,
            thermal_id=restored['thermal_id'],capture_sha256=restored['capture']['capture_sha256'],
            issued_at=value['issued_at'],computed_at=value['computed_at'],original_input_captured_at=data['captured_at'],
            input_capsule_sha256=value['input_capsule_sha256'],parent_object_ids=sorted(self.rows[n]['id'] for n in names),
            original_read_paths=sorted(opened),original_hash_mode='rwf_dontcache/v1',original_clock_qualified=True,
            original_signatures_substituted=False,numerical_inference_executed=False,retention_receipt_synthesized=False,
            original_result_available_at=None,original_result_availability_qualified=False,
            publication_or_delivery_qualified=False,complete_thermal_coverage_qualified=False,lifecycle_assigned=False,
            production_modified=False,collection_authorized=False,automatic_actuation=False)
        result['proof_id']=identity(result)
        return result

    def validate_preparation(self,object_id):
        from . import weather_originals as storage
        from .forecast_originals import read_preparation_original
        names=self._closure(object_id);name=self.ids[object_id]
        self._check_bytes(names)
        outer=loads(_read_copy(self.copied/name))
        if outer.get('schema')!='earthship-weather-original-blob/v1':raise ValueError('original preparation blob required')
        raw=_unpack(outer['gzip_base64']);value=loads(raw)
        if (value.get('schema') not in SCHEMAS or canonical(value)!=raw or
                sha256(raw).hexdigest()!=Path(name).stem or outer['bytes_sha256']!=Path(name).stem or
                type(outer['uncompressed_bytes']) is not int or outer['uncompressed_bytes']!=len(raw)):
            raise ValueError('same canonical original preparation required')
        opened=set()
        def checked(path):
            self.guard()
            if not path.is_absolute() or path.resolve()!=path or not path.is_relative_to(self.live):
                raise ValueError('literal original parent read required')
            relative=path.relative_to(self.live).as_posix()
            if relative not in names or signature(path)!=self.originals[relative]['signature']:
                raise ValueError('original read outside declared unchanged parent closure')
            opened.add(relative)
        thermal_result=None
        with storage.original_read_guard(checked),storage.retained_input_reads():
            original,frozen,bundle=read_preparation_original(self.live,Path(name).stem)
            if original!=value:raise ValueError('complete retained original differs')
            thermal=value.get('thermal')
            if thermal is not None and thermal.get('handoff') is not None:
                ref=thermal['handoff'];payload=loads(storage._read_input_blob(self.live,ref));target='weather-blobs/'+ref['blob_sha256']+'.json'
                if target not in names:raise ValueError('declared original thermal result required')
                thermal_result=dict(object_id=self.rows[target]['id'],original_bytes_sha256=self.rows[target]['bytes_sha256'],
                    payload_schema=payload['schema'],payload_bytes_sha256=ref['blob_sha256'],
                    thermal_id=payload['thermal_id'],computed_at=payload['computed_at'])
        self._check_bytes(names);self._verify();self._terminal(names)
        result=dict(schema=SCHEMA,binding_id=self.binding['binding_id'],catalog_id=self.catalog['catalog_id'],
            snapshot_id=self.snapshot_id,object_id=object_id,original_bytes_sha256=self.rows[name]['bytes_sha256'],
            payload_schema=value['schema'],payload_bytes_sha256=Path(name).stem,preparation_id=value['preparation_id'],
            original_input_captured_at=frozen.to_dict()['captured_at'],prepared_at=value['prepared_at'],bundle_id=bundle['bundle_id'],
            parent_object_ids=sorted(self.rows[n]['id'] for n in names),original_read_paths=sorted(opened),
            thermal_result=thermal_result,original_clock_qualified=True,original_signatures_substituted=False,
            numerical_inference_executed=False,complete_derived_coverage_qualified=False,
            lifecycle_assigned=False,production_modified=False,collection_authorized=False,automatic_actuation=False)
        result['proof_id']=identity(result);return result
