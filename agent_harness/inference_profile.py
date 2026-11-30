"""Explicit requested settings for the Ollama OpenAI-compatible path.

Not an attestation of sampling, context, cache or hardware behavior.
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class InferenceProfile:
    temperature: float = 0.0
    seed: int | None = None
    reasoning: str = 'default'
    keep_alive_seconds: int | None = None
    expected_context_tokens: int | None = None

    def __post_init__(self):
        if type(self.temperature) not in (int, float) or not math.isfinite(self.temperature) or not 0 <= self.temperature <= 2:
            raise ValueError('Temperature must be between 0 and 2')
        if self.seed is not None and (type(self.seed) is not int or not 0 <= self.seed <= 2**31 - 1):
            raise ValueError('Seed must be a nonnegative 32-bit signed integer')
        if self.reasoning not in ('default', 'off', 'on'):
            raise ValueError('Unknown reasoning request')
        for field in ('keep_alive_seconds', 'expected_context_tokens'):
            value = getattr(self, field)
            if value is not None and (type(value) is not int or value < 1):
                raise ValueError(field + ' must be positive')

    def settings(self, max_tokens):
        """Explicit provider-specific translation; do not send unsupported num_ctx."""
        if type(max_tokens) is not int or max_tokens < 1:
            raise ValueError('Invalid output token cap')
        settings = {'temperature': self.temperature, 'max_tokens': max_tokens}
        if self.seed is not None:
            settings['seed'] = self.seed
        if self.reasoning != 'default':
            # Ollama maps none to false; medium to true on boolean-only models.
            settings['openai_reasoning_effort'] = 'none' if self.reasoning == 'off' else 'medium'
        if self.keep_alive_seconds is not None:
            settings['extra_body'] = {'keep_alive': f'{self.keep_alive_seconds}s'}
        return settings

    def metadata(self):
        return {**asdict(self), 'context_control': 'server-configured-not-requested',
                'settings_evidence': 'requested-not-attested'}


def add_profile_arguments(parser):
    parser.add_argument('--temperature', type=float, default=0.0)
    parser.add_argument('--seed', type=int)
    parser.add_argument('--reasoning', choices=('default', 'off', 'on'), default='default')
    parser.add_argument('--keep-alive-seconds', type=int)
    parser.add_argument('--expected-context-tokens', type=int)
    parser.add_argument('--principal-max-tokens', type=int, default=2048)
    parser.add_argument('--worker-max-tokens', type=int, default=1024)
    parser.add_argument('--capture-wire', action='store_true',
                        help='With full capture, retain local chat request JSON; sensitive research data')


def profile_from_args(args):
    return InferenceProfile(**{key: getattr(args, key, default) for key, default in
                              (('temperature', 0.0), ('seed', None), ('reasoning', 'default'),
                               ('keep_alive_seconds', None), ('expected_context_tokens', None))})


def context_observation(expected, rows, model_names):
    """Observe currently resident runners. Absent metadata is unknown, not matching."""
    seen = {}
    for row in rows:
        if isinstance(row, dict) and row.get('name') in model_names:
            context = row.get('context_length')
            seen[row['name']] = context if type(context) is int and context > 0 else None
    matched = {name: None if expected is None or seen.get(name) is None else seen[name] == expected
               for name in model_names}
    return {'expected_context_tokens': expected, 'resident_context_tokens': seen, 'matches_expected': matched,
            'scope': 'post-request-resident-model-snapshot-not-per-request-attestation'}


async def observe_context(client, origin, profile, model_names):
    try:
        response = await client.get(f'{origin}/api/ps', timeout=2.0)
        response.raise_for_status()
        rows = response.json()['models']
        if not isinstance(rows, list):
            raise ValueError('Invalid resident metadata')
    except Exception:
        rows = []
    return context_observation(profile.expected_context_tokens, rows, model_names)
