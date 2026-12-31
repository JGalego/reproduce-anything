"""The Vault's Hashtopolis button opens the Hashtopolis launch modal."""
from textual.app import App, ComposeResult

from tests.ui.wait_until import wait_until
from wifit3.persist.vault import Vault
from wifit3.ui.screens.vault.item import VaultItemView

_BSSID = "aa:bb:cc:dd:ee:ff"
_PMKID_LINE = "WPA*01*" + "0" * 32 + "*aabbccddeeff*112233445566*5465737431***\n"


class _VaultApp(App):
    """Hosts the Vault's item pane (no USB, no splash)."""

    def __init__(self) -> None:
        super().__init__()
        self.vault = Vault()
        self.array = None

    def compose(self) -> ComposeResult:
        yield VaultItemView()


async def test_pressing_hashtopolis_opens_its_launch_modal(tmp_path):
    (tmp_path / "Test1_aa-bb-cc-dd-ee-ff.hc22000").write_text(_PMKID_LINE, encoding="utf-8")
    app = _VaultApp()
    async with app.run_test() as pilot:
        app.query_one(VaultItemView).load(_BSSID, "Test1")

        def hashtopolis_buttons():
            return [b for b in app.query("Button.tool-btn") if str(b.label) == "Hashtopolis" and b.display]

        await wait_until(pilot, lambda: bool(hashtopolis_buttons()))
        hashtopolis_buttons()[0].press()
        await wait_until(pilot, lambda: bool(app.screen.query("#hashtopolis-dialog")))
