import unittest
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

from backend.features.reminder_handler import ReminderHandler


class Test_ReminderHandler(unittest.TestCase):
    def setUp(self) -> None:
        ReminderHandler.reminder_timer = None
        ReminderHandler.next_trigger_time = None
        return

    def tearDown(self) -> None:
        ReminderHandler.reminder_timer = None
        ReminderHandler.next_trigger_time = None
        return

    @staticmethod
    def _future_timestamp(offset_seconds: int) -> int:
        return int(datetime.now(timezone.utc).timestamp()) + offset_seconds

    @patch("backend.features.reminder_handler.Server")
    def test_set_timer_starts_when_none_running(
        self,
        server_mock: MagicMock
    ) -> None:
        t1 = self._future_timestamp(3600)
        fake_timer = MagicMock()
        server_mock.return_value.get_db_timer_thread.return_value = fake_timer

        with patch.object(
            ReminderHandler.reminder_db,
            "get_soonest_time",
            return_value=t1
        ):
            ReminderHandler.set_reminder_timer()

        self.assertIs(ReminderHandler.reminder_timer, fake_timer)
        self.assertEqual(ReminderHandler.next_trigger_time, t1)
        fake_timer.start.assert_called_once()
        server_mock.return_value.get_db_timer_thread.assert_called_once()
        call_kwargs = (
            server_mock.return_value.get_db_timer_thread.call_args.kwargs
        )
        self.assertEqual(call_kwargs["args"], (t1,))
        return

    @patch("backend.features.reminder_handler.Server")
    def test_set_timer_stops_existing_when_no_enabled_reminders(
        self,
        server_mock: MagicMock
    ) -> None:
        existing_timer = MagicMock()
        ReminderHandler.reminder_timer = existing_timer
        ReminderHandler.next_trigger_time = self._future_timestamp(3600)

        with patch.object(
            ReminderHandler.reminder_db,
            "get_soonest_time",
            return_value=None
        ):
            ReminderHandler.set_reminder_timer()

        existing_timer.cancel.assert_called_once()
        self.assertIsNone(ReminderHandler.reminder_timer)
        self.assertIsNone(ReminderHandler.next_trigger_time)
        server_mock.return_value.get_db_timer_thread.assert_not_called()
        return

    @patch("backend.features.reminder_handler.Server")
    def test_set_timer_replaces_when_soonest_moves_later(
        self,
        server_mock: MagicMock
    ) -> None:
        t1 = self._future_timestamp(3600)
        t2 = self._future_timestamp(7200)
        old_timer = MagicMock()
        new_timer = MagicMock()
        ReminderHandler.reminder_timer = old_timer
        ReminderHandler.next_trigger_time = t1
        server_mock.return_value.get_db_timer_thread.return_value = new_timer

        with patch.object(
            ReminderHandler.reminder_db,
            "get_soonest_time",
            return_value=t2
        ):
            ReminderHandler.set_reminder_timer()

        old_timer.cancel.assert_called_once()
        new_timer.start.assert_called_once()
        self.assertIs(ReminderHandler.reminder_timer, new_timer)
        self.assertEqual(ReminderHandler.next_trigger_time, t2)
        return

    @patch("backend.features.reminder_handler.Server")
    def test_set_timer_replaces_when_soonest_moves_earlier(
        self,
        server_mock: MagicMock
    ) -> None:
        t1 = self._future_timestamp(3600)
        t2 = self._future_timestamp(7200)
        old_timer = MagicMock()
        new_timer = MagicMock()
        ReminderHandler.reminder_timer = old_timer
        ReminderHandler.next_trigger_time = t2
        server_mock.return_value.get_db_timer_thread.return_value = new_timer

        with patch.object(
            ReminderHandler.reminder_db,
            "get_soonest_time",
            return_value=t1
        ):
            ReminderHandler.set_reminder_timer()

        old_timer.cancel.assert_called_once()
        new_timer.start.assert_called_once()
        self.assertIs(ReminderHandler.reminder_timer, new_timer)
        self.assertEqual(ReminderHandler.next_trigger_time, t1)
        return

    @patch("backend.features.reminder_handler.Server")
    def test_set_timer_keeps_existing_when_soonest_unchanged(
        self,
        server_mock: MagicMock
    ) -> None:
        t1 = self._future_timestamp(3600)
        existing_timer = MagicMock()
        ReminderHandler.reminder_timer = existing_timer
        ReminderHandler.next_trigger_time = t1

        with patch.object(
            ReminderHandler.reminder_db,
            "get_soonest_time",
            return_value=t1
        ):
            ReminderHandler.set_reminder_timer()

        existing_timer.cancel.assert_not_called()
        server_mock.return_value.get_db_timer_thread.assert_not_called()
        self.assertIs(ReminderHandler.reminder_timer, existing_timer)
        self.assertEqual(ReminderHandler.next_trigger_time, t1)
        return

    @patch("backend.features.reminder_handler.Server")
    def test_set_timer_fast_path_replaces_only_when_earlier(
        self,
        server_mock: MagicMock
    ) -> None:
        t1 = self._future_timestamp(1800)
        t2 = self._future_timestamp(3600)
        t3 = self._future_timestamp(7200)
        first_timer = MagicMock()
        second_timer = MagicMock()
        server_mock.return_value.get_db_timer_thread.side_effect = [
            first_timer,
            second_timer
        ]

        ReminderHandler.set_reminder_timer(t2)
        self.assertIs(ReminderHandler.reminder_timer, first_timer)
        self.assertEqual(ReminderHandler.next_trigger_time, t2)
        first_timer.start.assert_called_once()

        # Later or equal timestamp should not replace active timer
        ReminderHandler.set_reminder_timer(t3)
        ReminderHandler.set_reminder_timer(t2)
        first_timer.cancel.assert_not_called()
        self.assertIs(ReminderHandler.reminder_timer, first_timer)
        self.assertEqual(ReminderHandler.next_trigger_time, t2)

        # Earlier timestamp should replace active timer
        ReminderHandler.set_reminder_timer(t1)
        first_timer.cancel.assert_called_once()
        second_timer.start.assert_called_once()
        self.assertIs(ReminderHandler.reminder_timer, second_timer)
        self.assertEqual(ReminderHandler.next_trigger_time, t1)
        return

    def test_stop_reminder_timer_cancels_and_resets_state(self) -> None:
        active_timer = MagicMock()
        ReminderHandler.reminder_timer = active_timer
        ReminderHandler.next_trigger_time = self._future_timestamp(3600)

        ReminderHandler.stop_reminder_timer()

        active_timer.cancel.assert_called_once()
        self.assertIsNone(ReminderHandler.reminder_timer)
        self.assertIsNone(ReminderHandler.next_trigger_time)

        # Calling again when no timer is active should remain a safe no-op
        ReminderHandler.stop_reminder_timer()
        self.assertIsNone(ReminderHandler.reminder_timer)
        self.assertIsNone(ReminderHandler.next_trigger_time)
        return
