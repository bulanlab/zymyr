"""Validate a harness review manifest; never certify electrical correctness."""
import argparse
import json
from pathlib import Path


def inspect_manifest(data):
    errors, pending = [], []
    if not isinstance(data, dict) or data.get('schema_version') != 1:
        return ['Unsupported harness schema'], []
    cables = data.get('cables')
    if not isinstance(cables, list) or not cables:
        return ['No cables specified'], []
    seen = set()
    for cable in cables:
        if not isinstance(cable, dict):
            errors.append('Invalid cable record')
            continue
        identity = cable.get('id')
        if not isinstance(identity, str) or not identity or identity in seen:
            errors.append('Invalid or duplicate cable identifier')
            continue
        seen.add(identity)
        for field in ('from', 'to', 'purpose'):
            if not isinstance(cable.get(field), str) or not cable[field].strip():
                errors.append(f'{identity}: missing {field}')
        length = cable.get('length_mm')
        if length is None:
            pending.append(f'{identity}: length_mm')
        elif type(length) is not int or length <= 0:
            errors.append(f'{identity}: length must be a positive integer')
        for field in ('wire_spec', 'connector_spec', 'pin_map_review', 'continuity_evidence'):
            value = cable.get(field)
            if not isinstance(value, str) or not value.strip():
                pending.append(f'{identity}: {field}')
    for field in ('hardware_revision', 'battery_datasheet', 'power_budget_review', 'release_reviewer'):
        if not isinstance(data.get(field), str) or not data[field].strip():
            pending.append(field)
    return errors, pending


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest', type=Path)
    parser.add_argument('--release', action='store_true', help='Reject unresolved manufacturing fields')
    args = parser.parse_args()
    try:
        data = json.loads(args.manifest.read_text())
    except (OSError, ValueError) as exc:
        parser.exit(1, f'Invalid manifest: {exc}\n')
    errors, pending = inspect_manifest(data)
    print(json.dumps(dict(errors=errors, unresolved=pending,
                         scope='Completeness only; not electrical or flight acceptance'), indent=2))
    return 1 if errors or (args.release and pending) else 0


if __name__ == '__main__':
    raise SystemExit(main())
