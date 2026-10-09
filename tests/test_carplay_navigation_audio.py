import pytest
from tools.audit_carplay_navigation_audio import run_navigation_audio


@pytest.mark.parametrize('mode,enabled,expected', [
    (0, 1, 'nav voice play not aux mode!\r\n'),
    (0, 0, 'nav voice end not aux mode!\r\n'),
    (1, 1, 'nav voice play on in aux mode!\r\n'),
    (1, 0, 'nav voice play off in aux mode!\r\n'),
])
def test_type14_controls_navigation_audio_not_position(mode, enabled, expected):
    assert run_navigation_audio(mode, enabled) == [expected]
