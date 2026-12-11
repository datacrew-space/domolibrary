import os

import pytest
from dotenv import load_dotenv

import domolibrary.auth as dmda
import domolibrary.routes.user as user_routes
from domolibrary.auth import token as dmda_token
from domolibrary.routes.user import core as user_routes_core

load_dotenv()


# Setup authentication for tests
token_auth = dmda_token.DomoTokenAuth(
    domo_instance=os.environ.get("DOMO_INSTANCE", ""),
    domo_access_token=os.environ.get("DOMO_ACCESS_TOKEN", ""),
)


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_2(token_auth=token_auth):
    """Test case from cell 2 - Get all users."""
    import pandas as pd

    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    users_res = await user_routes_core.get_all_users(auth=token_auth)
    assert users_res.is_success
    users = users_res.response
    assert isinstance(users, list)

    if len(users) > 0:
        df = pd.DataFrame(users[0:5])
        assert len(df) >= 0


# async def test_cell_5(token_auth=token_auth):

#     img_path = "../test/2740856961.png"

#     with open(img_path, "rb") as f:
#         bytestr = f.read()

#     await user_routes.upload_avatar(
#         user_id=test_user["id"],
#         auth=auth,
#         debug_api=False,
#         img_bytestr=bytestr,
#         img_type="jpg",
#     )


if __name__ == "__main__":
    import asyncio

    asyncio.run(test_cell_2())
