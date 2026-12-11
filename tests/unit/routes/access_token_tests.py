import os

import pytest
from dotenv import load_dotenv

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.utils.logging.colored_logger import get_colored_logger

# import domolibrary.routes.access_token as access_token_routes

load_dotenv()

logger = get_colored_logger()


@pytest.mark.integration
@pytest.mark.asyncio
async def test_logger():
    """Test logger functionality."""
    domo_instance = os.getenv("DOMO_INSTANCE")
    domo_access_token = os.getenv("DOMO_ACCESS_TOKEN")

    if not domo_instance or not domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    logger.info("Starting test_logger function.")

    dmda_token.DomoTokenAuth(
        domo_access_token=domo_access_token,
        domo_instance=domo_instance,
    )

    # res = await access_token_routes.get_access_tokens(auth=domo_auth)
    # logger.info(f"Completed get_access_tokens request: {res.response}")
    # return res.is_success


def main():
    """Main function to run the test."""
    import asyncio

    asyncio.run(test_logger())


if __name__ == "__main__":
    main()
