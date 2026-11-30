
"""Helpers communs aux tests GTK."""


import uuid
import pytest
import gi

gi.require_version("Gtk", "4.0")

from gi.repository import Gtk, Gio

@pytest.fixture
def gtk_app_factory():

    apps = []

    def create(name):
        app = Gtk.Application(
            application_id=f"io.github.test.{name}.{uuid.uuid4().hex}",
            flags=Gio.ApplicationFlags.NON_UNIQUE,
        )
        app.register(None)
        apps.append(app)
        return app

    yield create

    for app in reversed(apps):
        if app.get_is_registered():
            app.unregister()



def create_test_application(name):
    """Crée une application GTK avec un identifiant D-Bus unique."""
    app = Gtk.Application(
        application_id=f"io.github.test.{name}.t{uuid.uuid4().hex}",
        flags=Gio.ApplicationFlags.NON_UNIQUE,
    )
    app.register(None)
    return app
