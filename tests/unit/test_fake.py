"""The login of the test data, as used with ``--fake``."""

from anthology_source_streamrip.adapter.fake import FakeAdapter


async def test_login_confirms_itself_without_being_asked() -> None:
    adapter = FakeAdapter(confirm_after=0.0)

    assert (await adapter.start_login()).state == "pending"

    assert adapter.logged_in
    assert adapter.device_login().state == "done"


async def test_cancelled_login_does_not_confirm_itself() -> None:
    adapter = FakeAdapter(confirm_after=0.0)
    await adapter.start_login()

    await adapter.cancel_login()

    assert adapter.device_login().state == "none"
    assert not adapter.logged_in
