# WakeelGarh — Notification System

Notifications are rows in `notifications.Notification`, so they survive logout
and server restarts. Only the recipient can see, open or mark them.

## Delivery: polling

The bell in the top bar (`templates/partials/notification_bell.html`) loads
`/notifications/feed/` when the page opens and then every 15 seconds while the
tab is visible (`static/js/main.js`). The feed returns the unread count and the
latest items as JSON with `Cache-Control: no-store`. No WebSockets, Channels or
Redis are used — the team chose polling to keep the fixed stack.

## Actions

| URL | Method | Effect |
|---|---|---|
| `/notifications/` | GET | full list (`?show=unread` filter) |
| `/notifications/<id>/open/` | GET | marks read and redirects to the linked page (only same-site URLs) |
| `/notifications/<id>/read/` | POST + CSRF | mark one read |
| `/notifications/read-all/` | POST + CSRF | mark all read (JSON when called from the bell) |
| `/notifications/feed/` | GET | JSON for the bell |

## Events and recipients

| Event | Recipient |
|---|---|
| New client registration | Super Admins |
| New lawyer registration / profile resubmitted | Super Admins |
| Lawyer verified or rejected | the lawyer |
| New legal requirement | Super Admins |
| New appointment request | the lawyer + Super Admins |
| Appointment accepted / rejected | the client (+ Super Admins) |
| Reschedule requested / answered | the other party (+ Super Admins) |
| Appointment cancelled / expired | the other party / the client (+ Super Admins) |
| Appointment completed | the client |
| New message | the other party in the conversation |
| Case opened, status changed, shared document added | the client |
| Account suspended / activated | — (logged in the activity log) |

Titles and messages are kept short and free of confidential details because they
appear in the bell; the linked page applies its own permission checks.
`notifications.services.notify()` skips missing or inactive users and duplicate
recipients.
