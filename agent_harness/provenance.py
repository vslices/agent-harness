"""Small, local content-addressed hypothesis/evidence register.

Hashes establish artifact identity, not truth, completeness or causal support.
The author declares each interpretation; this module never judges it.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
from pathlib import Path, PurePosixPath

from .lab import strict_json

FORMAT = 'agent-harness-provenance-v1'
RELATIONS = {'supports', 'challenges', 'mixed', 'inconclusive', 'context'}
KINDS = {'manifest', 'results', 'trace', 'intervention-plan', 'adjudication', 'analysis', 'other'}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def validate_spec(spec):
    require(isinstance(spec, dict) and set(spec) == {'hypothesis_id', 'statement', 'protocol', 'evidence'},
            'Expected hypothesis_id, statement, protocol, evidence')
    require(isinstance(spec['hypothesis_id'], str) and bool(re.fullmatch(r'[A-Za-z0-9._-]{1,100}', spec['hypothesis_id'])),
            'Invalid hypothesis ID')
    require(isinstance(spec['statement'], str) and bool(spec['statement'].strip()), 'Missing hypothesis statement')
    require(isinstance(spec['protocol'], str), 'Protocol must be a relative file path')
    require(isinstance(spec['evidence'], list), 'Evidence must be a list')
    seen = set()
    for item in spec['evidence']:
        require(isinstance(item, dict) and set(item) == {'path', 'kind', 'relation', 'locator', 'notes'},
                'Invalid evidence entry')
        require(isinstance(item['kind'], str) and item['kind'] in KINDS
                and isinstance(item['relation'], str) and item['relation'] in RELATIONS, 'Unknown evidence classification')
        require(isinstance(item['path'], str) and isinstance(item['notes'], str)
                and (item['locator'] is None or isinstance(item['locator'], str)), 'Invalid evidence description')
        require(bool(item['notes'].strip()), 'Declare why this artifact is linked')
        key = (item['path'], item['locator'])
        require(key not in seen, 'Duplicate artifact locator')
        seen.add(key)


def resolve_artifact(root, name):
    require(isinstance(name, str) and bool(name) and '\\' not in name and ':' not in name
            and not name.startswith('/'), 'Use a root-relative POSIX artifact path')
    parts = PurePosixPath(name).parts
    require(bool(parts) and name == '/'.join(parts) and all(p not in ('.', '..') for p in parts),
            'Noncanonical artifact path')
    root = root.resolve(strict=True)
    require(root.is_dir(), 'Root must be a directory')
    path = root
    for part in parts:
        path = path / part
        require(not path.is_symlink(), 'Symlink artifacts are not allowed')
    path = path.resolve(strict=True)
    require(path.is_relative_to(root) and path.is_file(), 'Artifact must be a file inside the root')
    return path


def artifact(root, name):
    path = resolve_artifact(root, name)
    h, size = hashlib.sha256(), 0
    with path.open('rb') as stream:
        while block := stream.read(1024 * 1024):
            h.update(block)
            size += len(block)
    return {'path': name, 'sha256': h.hexdigest(), 'bytes': size}


def build(root, spec):
    validate_spec(spec)
    return {'format': FORMAT, 'hypothesis_id': spec['hypothesis_id'], 'statement': spec['statement'],
            'protocol': artifact(root, spec['protocol']),
            'evidence': [{**entry, 'artifact': artifact(root, entry['path'])} for entry in spec['evidence']],
            'limitations': ['Relations and locators are author annotations, not validated semantic judgments.',
                            'Hash verification establishes file identity only. Missing adverse evidence is not detectable.']}


def verify(root, dossier):
    require(isinstance(dossier, dict) and dossier.get('format') == FORMAT, 'Unsupported provenance format')
    try:
        spec = {'hypothesis_id': dossier['hypothesis_id'], 'statement': dossier['statement'],
                'protocol': dossier['protocol']['path'],
                'evidence': [{k: entry[k] for k in ('path', 'kind', 'relation', 'locator', 'notes')}
                             for entry in dossier['evidence']]}
        validate_spec(spec)
        entries = [('protocol', dossier['protocol'])]
        entries += [('evidence', entry['artifact']) for entry in dossier['evidence']]
        for entry in dossier['evidence']:
            require(entry['path'] == entry['artifact']['path'], 'Evidence path mismatch')
        statuses = []
        for role, expected in entries:
            require(set(expected) == {'path', 'sha256', 'bytes'} and isinstance(expected['sha256'], str)
                    and bool(re.fullmatch(r'[0-9a-f]{64}', expected['sha256']))
                    and type(expected['bytes']) is int and expected['bytes'] >= 0, 'Invalid artifact identity')
            try:
                actual = artifact(root, expected['path'])
                status = 'verified' if actual == expected else 'changed'
            except FileNotFoundError:
                status = 'missing'
            except (ValueError, OSError):
                status = 'invalid_or_unreadable'
            statuses.append({'role': role, 'path': expected['path'], 'status': status})
    except (KeyError, TypeError) as exc:
        raise ValueError('Malformed provenance dossier') from exc
    return {'hypothesis_id': dossier['hypothesis_id'], 'all_verified': all(s['status'] == 'verified' for s in statuses),
            'artifacts': statuses, 'semantic_claims_verified': False}


def write_new(path, value):
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'w', encoding='utf-8',
                   newline='\n') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write('\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='action', required=True)
    create = commands.add_parser('create')
    create.add_argument('--root', type=Path, required=True)
    create.add_argument('--spec', type=Path, required=True)
    create.add_argument('--output', type=Path, required=True)
    check = commands.add_parser('verify')
    check.add_argument('--root', type=Path, required=True)
    check.add_argument('--dossier', type=Path, required=True)
    args = parser.parse_args()
    if args.action == 'create':
        write_new(args.output, build(args.root, strict_json(args.spec.read_text(encoding='utf-8'))))
        return 0
    report = verify(args.root, strict_json(args.dossier.read_text(encoding='utf-8')))
    print(json.dumps(report, indent=2))
    return 0 if report['all_verified'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
