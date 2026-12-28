"""Check the peak simultaneous commitments of the managed source handoff.

Use after the pinned launcher has loaded its resource modules. This is an
early refusal only. Each real job still needs its serialized admission.
"""
import re

PARENT_MIB = 512
WORKER_MIB = 768
OWNER_MIB = 256
FAMILY_CHECK_MIB = 256
COLD_RUNTIME_MIB = 256


def check_capacity(pool, *, parent=None):
    """Check before dispatch and after the ordinary writer drains, before pause."""
    from household_job_pool import HOST_RESERVE, available_memory, check_host_pressure, read_pool
    from household_job_budget import AdmissionDeferred, MiB, admit_memory

    check_host_pressure()
    snapshot = read_pool(pool)
    jobs = snapshot['jobs']
    # The cold runtime uses a separate scope while the reservation owner
    # and its family verification slice are both still alive.
    pending = WORKER_MIB + OWNER_MIB + FAMILY_CHECK_MIB + COLD_RUNTIME_MIB
    if parent is None:
        pending += PARENT_MIB
    elif (not re.fullmatch(r'earthship-job-[0-9a-f]{32}\.service', parent)
          or parent not in jobs or jobs[parent]['limit_bytes'] != PARENT_MIB * MiB):
        raise ValueError('expected managed parent commitment missing or changed')
    available = available_memory()
    required = HOST_RESERVE + sum(job['limit_bytes'] for job in jobs.values()) + pending * MiB
    try:
        admit_memory(available_bytes=available, reserve_bytes=HOST_RESERVE,
                     minimum_bytes=pending * MiB, preferred_bytes=pending * MiB, **snapshot)
    except AdmissionDeferred as error:
        raise AdmissionDeferred(
            f'handoff capacity deferred before pause (host available {available} B, '
            f'host minimum {required} B, pending {pending} MiB, '
            f'pool used {snapshot["pool_used_bytes"]} B, pool limit {snapshot["pool_limit_bytes"]} B)'
        ) from error
    return dict(host_minimum_bytes=required, available_bytes=available, pending_mib=pending)
