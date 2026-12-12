"""RAM admission reserves future growth of concurrent jobs."""
import pytest

MiB=1024**2
GiB=1024**3


def admission(**changes):
    from household_job_budget import admit_memory
    values=dict(available_bytes=8*GiB,pool_limit_bytes=6*GiB,pool_used_bytes=0,
        jobs={},minimum_bytes=256*MiB,preferred_bytes=2*GiB,reserve_bytes=3*GiB)
    values.update(changes)
    return admit_memory(**values)


def test_idle_job_receives_preferred_budget_when_host_and_pool_have_room():
    assert admission()==2*GiB


def test_parent_leaves_child_minimum_even_after_growing_to_full_cap():
    from household_job_budget import AdmissionDeferred,admit_memory
    with pytest.raises(AdmissionDeferred):
        admission(available_bytes=3*GiB,jobs={'parent':{'used_bytes':2*GiB,'limit_bytes':2*GiB}})
    parent=admission(available_bytes=5*GiB,minimum_bytes=512*MiB,child_minimum_bytes=256*MiB)
    assert parent==896*MiB
    child=admit_memory(available_bytes=5*GiB-parent,pool_limit_bytes=6*GiB,pool_used_bytes=parent,
        jobs={'parent':{'used_bytes':parent,'limit_bytes':parent}},minimum_bytes=256*MiB,
        preferred_bytes=256*MiB,reserve_bytes=3*GiB)
    assert child==256*MiB


def test_planned_child_does_not_lower_parent_minimum_or_overcommit_pool():
    from household_job_budget import AdmissionDeferred
    with pytest.raises(AdmissionDeferred):
        admission(available_bytes=3*GiB+1279*MiB,minimum_bytes=512*MiB,child_minimum_bytes=256*MiB)
    assert admission(available_bytes=16*GiB,pool_used_bytes=4*GiB,child_minimum_bytes=256*MiB)==1792*MiB


@pytest.mark.parametrize('value',[-1,True,1.5])
def test_unknown_planned_child_budget_refused(value):
    with pytest.raises(ValueError):admission(child_minimum_bytes=value)


def test_outstanding_sibling_growth_is_reserved_before_new_job():
    # Four GiB available includes the sibling's present one GiB usage.
    # Another one GiB is already promised to it, leaving nothing above reserve.
    from household_job_budget import AdmissionDeferred
    with pytest.raises(AdmissionDeferred):
        admission(available_bytes=4*GiB,pool_used_bytes=GiB,
            jobs={'training':{'used_bytes':GiB,'limit_bytes':2*GiB}})


def test_preferred_budget_reduces_to_available_capacity_above_minimum():
    assert admission(available_bytes=3*GiB+700*MiB+123)==700*MiB


def test_pool_cap_counts_parent_charges_and_child_reservations():
    # Child currently consumes1GiB, can grow to3GiB. Another2GiB is
    # charged directly to the pool. Six GiB ceiling leaves only1GiB.
    assert admission(pool_used_bytes=3*GiB,
        jobs={'training':{'used_bytes':GiB,'limit_bytes':3*GiB}})==GiB


def test_new_job_cannot_overcommit_sum_of_sibling_maximums():
    assert admission(jobs={'a':{'used_bytes':0,'limit_bytes':3*GiB},
        'b':{'used_bytes':0,'limit_bytes':2*GiB}},available_bytes=16*GiB)==GiB


def test_minimum_is_not_silently_reduced_to_make_a_job_start():
    from household_job_budget import AdmissionDeferred
    with pytest.raises(AdmissionDeferred):admission(available_bytes=3*GiB+255*MiB)


@pytest.mark.parametrize('changes',[
    {'available_bytes':-1},{'available_bytes':True},{'pool_limit_bytes':'max'},
    {'pool_used_bytes':float('nan')},{'reserve_bytes':-1},
    {'minimum_bytes':0},{'minimum_bytes':3*GiB},
    {'jobs':{'a':{'used_bytes':0,'limit_bytes':'max'}}},
    {'jobs':{'a':{'used_bytes':2*GiB,'limit_bytes':GiB}}},
])
def test_unknown_or_contradictory_resource_metadata_refuses(changes):
    with pytest.raises(ValueError):admission(**changes)


def test_separately_sampled_sibling_usage_does_not_credit_host_admission():
    # The sibling used 2 GiB at the cgroup read, then freed it before the
    # MemAvailable read. It can regrow: all 2 GiB must still be reserved.
    from household_job_budget import AdmissionDeferred
    with pytest.raises(AdmissionDeferred):
        admission(available_bytes=5*GiB,pool_used_bytes=0,
            jobs={'training':{'used_bytes':2*GiB,'limit_bytes':2*GiB}})


@pytest.mark.parametrize("siblings", [0, 1, 2])
def test_learner_768_requires_full_child_and_host_margin(siblings):
    from household_job_budget import AdmissionDeferred

    worker = 768 * MiB
    child = 256 * MiB
    jobs = {str(i): dict(used_bytes=0, limit_bytes=worker) for i in range(siblings)}
    threshold = 3 * GiB + (siblings + 2) * worker + child
    options = dict(jobs=jobs, minimum_bytes=worker, preferred_bytes=worker,
                   child_minimum_bytes=child)
    with pytest.raises(AdmissionDeferred):
        admission(available_bytes=threshold - 1, **options)
    assert admission(available_bytes=threshold, **options) == worker

    jobs['learner'] = dict(used_bytes=worker, limit_bytes=worker)
    assert admission(available_bytes=threshold - worker, pool_used_bytes=worker,
                     jobs=jobs, minimum_bytes=child, preferred_bytes=child) == child


def test_learner_768_never_spends_child_pool_reservation():
    from household_job_budget import AdmissionDeferred

    options = dict(minimum_bytes=768*MiB, preferred_bytes=768*MiB, child_minimum_bytes=256*MiB)
    assert admission(pool_used_bytes=5*GiB, **options) == 768*MiB
    with pytest.raises(AdmissionDeferred):
        admission(pool_used_bytes=5*GiB + 1, **options)
