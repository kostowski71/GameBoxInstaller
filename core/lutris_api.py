"""Initialize the GTK 3 introspection API required by native Lutris 0.5.x.

Keep this lazy: unrelated workers and the Qt UI do not need to load GTK.
"""
def prepare_lutris_api():
    import gi
    gi.require_version('Gtk', '3.0')
    gi.require_version('Gdk', '3.0')


def probe_lutris_api():
    prepare_lutris_api()
    from lutris.game import Game
    from lutris.config import LutrisConfig
    return Game, LutrisConfig
