import copy
import pytest
from tools.check_harness import inspect_manifest


def complete():
    return dict(schema_version=1, hardware_revision='sample-A', battery_datasheet='battery.pdf',
                power_budget_review='report-1', release_reviewer='engineer', cables=[
                    dict(id='H01', **{'from': 'FC', 'to': 'Pi'}, purpose='UART', length_mm=100,
                         wire_spec='sample', connector_spec='sample', pin_map_review='review-1',
                         continuity_evidence='test-1')])


def test_complete_manifest():
    assert inspect_manifest(complete()) == ([], [])


def test_open_fields_are_not_passed_as_complete():
    data = complete()
    data['cables'][0]['length_mm'] = None
    data['release_reviewer'] = None
    errors, pending = inspect_manifest(data)
    assert not errors
    assert pending == ['H01: length_mm', 'release_reviewer']


def test_duplicate_ids():
    data = complete()
    data['cables'].append(copy.deepcopy(data['cables'][0]))
    assert inspect_manifest(data)[0]


@pytest.mark.parametrize('length', [True, -1, 0, 1.2, '100'])
def test_invalid_lengths(length):
    data = complete()
    data['cables'][0]['length_mm'] = length
    assert inspect_manifest(data)[0]


@pytest.mark.parametrize('data', [None, [], {}, {'schema_version': 1, 'cables': []}])
def test_invalid_manifest(data):
    assert inspect_manifest(data)[0]
