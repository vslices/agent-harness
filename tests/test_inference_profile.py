import pytest

from agent_harness.inference_profile import InferenceProfile, context_observation


def test_default_keeps_existing_settings():
    assert InferenceProfile().settings(123) == {'temperature': 0.0, 'max_tokens': 123}


def test_explicit_provider_settings_do_not_claim_context_control():
    profile = InferenceProfile(seed=42, reasoning='off', keep_alive_seconds=1800, expected_context_tokens=8192)
    assert profile.settings(3072) == {'temperature': 0.0, 'max_tokens': 3072, 'seed': 42,
                                    'openai_reasoning_effort': 'none', 'extra_body': {'keep_alive': '1800s'}}
    assert profile.metadata()['settings_evidence'] == 'requested-not-attested'
    assert InferenceProfile(reasoning='on').settings(10)['openai_reasoning_effort'] == 'medium'


@pytest.mark.parametrize('kwargs', [{'seed': True}, {'seed': -1}, {'seed': 2**31},
                                    {'temperature': float('nan')}, {'temperature': 3}, {'reasoning': 'maybe'},
                                    {'keep_alive_seconds': 0}, {'expected_context_tokens': True}])
def test_invalid_profile(kwargs):
    with pytest.raises(ValueError):
        InferenceProfile(**kwargs)


def test_context_snapshot_distinguishes_unknown_and_mismatch():
    observation = context_observation(8192, [{'name': 'p', 'context_length': 4096},
                                              {'name': 'r', 'context_length': 8192},
                                              {'name': 'other', 'context_length': 8192}], ('p', 'r', 'e'))
    assert observation['matches_expected'] == {'p': False, 'r': True, 'e': None}
    assert 'other' not in observation['resident_context_tokens']
