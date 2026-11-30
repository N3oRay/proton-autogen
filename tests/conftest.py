
"""Helpers communs aux tests GTK."""

import uuid

from gi.repository import Gtk, Gio


def create_test_application(name):
    """Crée une application GTK avec un identifiant D-Bus unique."""
    app = Gtk.Application(
        application_id=f"io.github.test.{name}.t{uuid.uuid4().hex}",
        flags=Gio.ApplicationFlags.NON_UNIQUE,
    )
    app.register(None)
    return app
