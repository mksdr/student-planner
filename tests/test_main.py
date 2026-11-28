import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import main


class AppInitTests(unittest.TestCase):
    def test_init_does_not_withdraw_before_mainloop(self):
        events = []
        data_manager = SimpleNamespace(
            settings={"theme": "dark"},
            close=MagicMock(),
        )

        with (
            patch.object(main, "DataManager", return_value=data_manager),
            patch.object(
                main.ctk,
                "set_appearance_mode",
                side_effect=lambda theme: events.append(("theme", theme)),
            ),
            patch.object(
                main.ctk.CTk,
                "__init__",
                side_effect=lambda self: events.append(("tk_init",)),
                autospec=True,
            ),
            patch.object(
                main.App,
                "setup_ui",
                side_effect=lambda self: events.append(("setup_ui",)),
                autospec=True,
            ),
            patch.object(main.App, "withdraw") as withdraw,
            patch.object(main.App, "deiconify") as deiconify,
        ):
            main.App()

        withdraw.assert_not_called()
        deiconify.assert_not_called()
        self.assertEqual(events, [("theme", "dark"), ("tk_init",), ("setup_ui",)])


if __name__ == "__main__":
    unittest.main()
