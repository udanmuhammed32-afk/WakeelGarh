"""Two clients try to book the same lawyer and time at the same moment."""

import threading

from django.db import connection
from django.test import TransactionTestCase

from . import services
from .factories import future_day, make_client, make_lawyer, t
from .models import Appointment


class SimultaneousBookingTests(TransactionTestCase):
    """Each thread opens its own database connection. Django's SQLite test database is a
    shared-cache in-memory database, so both threads see the same tables."""

    def test_only_one_of_two_simultaneous_requests_succeeds(self):
        _, lawyer = make_lawyer("Adv. Busy")
        clients = [make_client(f"Racer {i}") for i in range(2)]
        day = future_day(4)
        barrier = threading.Barrier(2)
        results = []

        def attempt(user, client, start, end):
            try:
                barrier.wait(timeout=5)
                services.request_appointment(
                    user=user,
                    client=client,
                    advocate=lawyer,
                    day=day,
                    start=start,
                    end=end,
                    meeting_mode="Lawyer Office",
                )
                results.append("ok")
            except services.BookingError:
                results.append("blocked")
            finally:
                connection.close()

        threads = [
            threading.Thread(target=attempt, args=(*clients[0], t(10), t(11))),
            threading.Thread(target=attempt, args=(*clients[1], t(10, 30), t(11, 30))),
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=30)
        self.assertEqual(sorted(results), ["blocked", "ok"])
        self.assertEqual(
            Appointment.objects.filter(status__in=Appointment.ACTIVE_STATUSES).count(), 1
        )
