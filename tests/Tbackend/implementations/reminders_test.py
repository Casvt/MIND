import tempfile
import unittest
from datetime import datetime, timezone
from os.path import join
from unittest.mock import MagicMock, patch

from flask import Flask

from backend.base.definitions import GeneralReminderData
from backend.base.helpers import search_filter
from backend.features.reminder_handler import ReminderHandler
from backend.implementations.reminders import Reminders
from backend.internals.db import (DB_SCHEMA, DBConnection, DBConnectionManager,
                                  close_db, get_db,
                                  setup_db_adapters_and_converters)


class Test_Reminder_Handler(unittest.TestCase):
    def test_filter_function(self):
        p = GeneralReminderData(
            id=1,
            title='TITLE',
            text='TEXT',
            color=None,
            notification_services=[]
        )
        for test_case in ('', 'TITLE', 'ex', 'ti tle'):
            self.assertTrue(search_filter(test_case, p))
        for test_case in ('TEXTTITLE', 'Hello'):
            self.assertFalse(search_filter(test_case, p))


class Test_Reminder_Timer_Lifecycle(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self._original_db_file = DBConnection.default_file
        DBConnection.default_file = join(self._tmpdir.name, "test_mind.db")

        self.app = Flask(__name__)
        self.app.teardown_appcontext(close_db)
        self.ctx = self.app.app_context()
        self.ctx.push()

        setup_db_adapters_and_converters()
        cursor = get_db()
        cursor.executescript(DB_SCHEMA)
        cursor.execute(
            """
            INSERT INTO users(id, username, salt, hash, admin)
            VALUES (1, 'testuser', 'salt', 'hash', 0);
            """
        )
        cursor.execute(
            """
            INSERT INTO notification_services(id, user_id, title, url)
            VALUES (1, 1, 'Test Service', 'json://localhost');
            """
        )
        cursor.connection.commit()

        self.reminders = Reminders(user_id=1)
        ReminderHandler.reminder_timer = None
        ReminderHandler.next_trigger_time = None

        self._timers = []
        self._server_patcher = patch(
            "backend.features.reminder_handler.Server"
        )
        self._server_mock = self._server_patcher.start()
        self._server_mock.return_value.get_db_timer_thread.side_effect = (
            self._create_fake_timer
        )
        return

    def tearDown(self) -> None:
        self._server_patcher.stop()
        ReminderHandler.reminder_timer = None
        ReminderHandler.next_trigger_time = None
        self.ctx.pop()
        DBConnectionManager.close_connection_of_thread()
        DBConnection.default_file = self._original_db_file
        self._tmpdir.cleanup()
        return

    def _create_fake_timer(self, *args, **kwargs) -> MagicMock:
        timer = MagicMock()
        timer.timer_args = args
        timer.timer_kwargs = kwargs
        self._timers.append(timer)
        return timer

    @staticmethod
    def _future_timestamp(offset_seconds: int) -> int:
        return int(datetime.now(timezone.utc).timestamp()) + offset_seconds

    def test_add_disabled_reminder_does_not_schedule_timer(self) -> None:
        t1 = self._future_timestamp(3600)
        t2 = self._future_timestamp(7200)

        self.reminders.add(
            title="Disabled First",
            time=t1,
            notification_services=[1],
            enabled=False
        )
        self.assertIsNone(ReminderHandler.reminder_timer)
        self.assertIsNone(ReminderHandler.next_trigger_time)
        self.assertEqual(len(self._timers), 0)

        self.reminders.add(
            title="Enabled Later",
            time=t2,
            notification_services=[1],
            enabled=True
        )
        self.assertEqual(len(self._timers), 1)
        active_timer = self._timers[0]
        self.assertIs(ReminderHandler.reminder_timer, active_timer)
        self.assertEqual(ReminderHandler.next_trigger_time, t2)

        # Adding an earlier disabled reminder must not disturb the active timer
        self.reminders.add(
            title="Disabled Earlier",
            time=t1 - 600,
            notification_services=[1],
            enabled=False
        )
        active_timer.cancel.assert_not_called()
        self.assertIs(ReminderHandler.reminder_timer, active_timer)
        self.assertEqual(ReminderHandler.next_trigger_time, t2)
        self.assertEqual(len(self._timers), 1)
        return

    def test_disable_only_enabled_reminder_stops_timer(self) -> None:
        t1 = self._future_timestamp(3600)
        reminder = self.reminders.add(
            title="Only Reminder",
            time=t1,
            notification_services=[1],
            enabled=True
        )
        first_timer = self._timers[0]
        self.assertEqual(ReminderHandler.next_trigger_time, t1)

        reminder.update(enabled=False)

        first_timer.cancel.assert_called_once()
        self.assertIsNone(ReminderHandler.reminder_timer)
        self.assertIsNone(ReminderHandler.next_trigger_time)
        return

    def test_disable_and_reenable_soonest_reminder_shifts_timer(self) -> None:
        t1 = self._future_timestamp(3600)
        t2 = self._future_timestamp(7200)
        r1 = self.reminders.add(
            title="First",
            time=t1,
            notification_services=[1],
            enabled=True
        )
        self.reminders.add(
            title="Second",
            time=t2,
            notification_services=[1],
            enabled=True
        )
        timer_t1 = self._timers[0]
        self.assertEqual(ReminderHandler.next_trigger_time, t1)

        # Disabling soonest shifts active timer to T2
        r1.update(enabled=False)
        timer_t1.cancel.assert_called_once()
        self.assertEqual(len(self._timers), 2)
        timer_t2 = self._timers[1]
        self.assertIs(ReminderHandler.reminder_timer, timer_t2)
        self.assertEqual(ReminderHandler.next_trigger_time, t2)

        # Re-enabling T1 shifts active timer back to T1
        r1.update(enabled=True)
        timer_t2.cancel.assert_called_once()
        self.assertEqual(len(self._timers), 3)
        self.assertIs(ReminderHandler.reminder_timer, self._timers[2])
        self.assertEqual(ReminderHandler.next_trigger_time, t1)
        return

    def test_reschedule_soonest_reminder_later_updates_timer(self) -> None:
        t1 = self._future_timestamp(3600)
        t2 = self._future_timestamp(7200)
        t3 = self._future_timestamp(10800)
        r1 = self.reminders.add(
            title="First",
            time=t1,
            notification_services=[1],
            enabled=True
        )
        self.reminders.add(
            title="Second",
            time=t2,
            notification_services=[1],
            enabled=True
        )
        timer_t1 = self._timers[0]
        self.assertEqual(ReminderHandler.next_trigger_time, t1)

        r1.update(time=t3)

        timer_t1.cancel.assert_called_once()
        self.assertEqual(len(self._timers), 2)
        self.assertIs(ReminderHandler.reminder_timer, self._timers[1])
        self.assertEqual(ReminderHandler.next_trigger_time, t2)
        return

    def test_reschedule_only_reminder_later_updates_timer(self) -> None:
        t1 = self._future_timestamp(3600)
        t2 = self._future_timestamp(7200)
        reminder = self.reminders.add(
            title="Only Reminder",
            time=t1,
            notification_services=[1],
            enabled=True
        )
        timer_t1 = self._timers[0]
        self.assertEqual(ReminderHandler.next_trigger_time, t1)

        reminder.update(time=t2)

        timer_t1.cancel.assert_called_once()
        self.assertEqual(len(self._timers), 2)
        self.assertIs(ReminderHandler.reminder_timer, self._timers[1])
        self.assertEqual(ReminderHandler.next_trigger_time, t2)
        return

    def test_update_disabled_reminder_does_not_schedule_timer(self) -> None:
        t1 = self._future_timestamp(3600)
        t2 = self._future_timestamp(7200)
        reminder = self.reminders.add(
            title="Disabled Reminder",
            time=t1,
            notification_services=[1],
            enabled=False
        )
        self.assertIsNone(ReminderHandler.reminder_timer)

        reminder.update(title="Still Disabled", time=t2, enabled=False)

        self.assertIsNone(ReminderHandler.reminder_timer)
        self.assertIsNone(ReminderHandler.next_trigger_time)
        self.assertEqual(len(self._timers), 0)
        return

    def test_delete_soonest_reminder_shifts_then_stops_timer(self) -> None:
        t1 = self._future_timestamp(3600)
        t2 = self._future_timestamp(7200)
        r1 = self.reminders.add(
            title="First",
            time=t1,
            notification_services=[1],
            enabled=True
        )
        r2 = self.reminders.add(
            title="Second",
            time=t2,
            notification_services=[1],
            enabled=True
        )
        timer_t1 = self._timers[0]

        r1.delete()
        timer_t1.cancel.assert_called_once()
        self.assertEqual(len(self._timers), 2)
        timer_t2 = self._timers[1]
        self.assertIs(ReminderHandler.reminder_timer, timer_t2)
        self.assertEqual(ReminderHandler.next_trigger_time, t2)

        r2.delete()
        timer_t2.cancel.assert_called_once()
        self.assertIsNone(ReminderHandler.reminder_timer)
        self.assertIsNone(ReminderHandler.next_trigger_time)
        return

    @patch("backend.implementations.reminders.send_apprise_notification")
    def test_trigger_reminders_skips_disabled_reminder(
        self,
        send_mock: MagicMock
    ) -> None:
        t1 = self._future_timestamp(3600)
        reminder = self.reminders.add(
            title="Disabled Before Trigger",
            time=t1,
            notification_services=[1],
            enabled=True
        )
        reminder.update(enabled=False)

        ReminderHandler._trigger_reminders(t1)

        send_mock.assert_not_called()
        self.assertIsNone(ReminderHandler.reminder_timer)
        self.assertIsNone(ReminderHandler.next_trigger_time)
        return
