import os

import pytest

from bank_research_ai.config import get_settings
from bank_research_ai.generation.bedrock_chat import check_connectivity


@pytest.mark.live_aws
@pytest.mark.skipif(os.getenv("RUN_LIVE_AWS") != "1", reason="Set RUN_LIVE_AWS=1")
def test_real_bedrock_connectivity():
    assert check_connectivity(get_settings())["ok"]
