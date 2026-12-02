# -*- coding: utf-8 -*-

from types import SimpleNamespace
from unittest.mock import MagicMock

from guake.boxes import TabLabelEventBox
from guake.callbacks import TerminalContextMenuCallbacks
from guake.menus import mk_notebook_context_menu
from guake.menus import mk_tab_context_menu
from guake.menus import mk_terminal_context_menu


class FakeMenu:
    def __init__(self):
        self.items = []

    def add(self, item):
        self.items.append(item)

    def show_all(self):
        return None


class FakeMenuItem:
    def __init__(self, label=""):
        self.label = label
        self.connections = []
        self.sensitive = True

    def connect(self, signal, callback, *args):
        self.connections.append((signal, callback, *args))

    def set_label(self, label):
        self.label = label

    def set_sensitive(self, sensitive):
        self.sensitive = sensitive

    def set_submenu(self, submenu):
        self.submenu = submenu

    def set_use_stock(self, use_stock):
        self.use_stock = use_stock


class FakeSeparatorMenuItem:
    pass


class FakeClipboard:
    @classmethod
    def get_default(cls, display):
        return cls()

    def wait_is_text_available(self):
        return False


class FakeCallbacks:
    swap_pane_tabs = []

    def get_swap_pane_tabs(self):
        return self.swap_pane_tabs

    def __getattr__(self, name):
        def callback(*args):
            return None

        callback.__name__ = name
        setattr(self, name, callback)
        return callback


class FakeTerminal:
    found_link = None

    def get_has_selection(self):
        return False


class FakeCustomCommands:
    def __init__(self, settings, callback):
        return None

    def should_load(self):
        return False


def test_terminal_context_menu_contains_pane_move_items(monkeypatch):
    import guake.menus as menus

    fake_gtk = SimpleNamespace(
        Menu=FakeMenu,
        MenuItem=FakeMenuItem,
        ImageMenuItem=FakeMenuItem,
        SeparatorMenuItem=FakeSeparatorMenuItem,
        Clipboard=FakeClipboard,
    )
    monkeypatch.setattr(menus, "Gtk", fake_gtk)
    monkeypatch.setattr(menus, "CustomCommands", FakeCustomCommands)

    callbacks = FakeCallbacks()
    menu = mk_terminal_context_menu(
        FakeTerminal(),
        SimpleNamespace(get_display=lambda: object()),
        SimpleNamespace(general=SimpleNamespace(get_string=lambda key: None)),
        callbacks,
    )
    items_by_label = {
        item.label: item
        for item in menu.items
        if isinstance(item, FakeMenuItem)
    }

    assert items_by_label["Detach Pane"].connections == [("activate", callbacks.on_detach_pane)]
    assert items_by_label["Move pane up"].connections == [
        ("activate", callbacks.on_move_pane_up)
    ]
    assert items_by_label["Move pane down"].connections == [
        ("activate", callbacks.on_move_pane_down)
    ]
    assert items_by_label["Move pane left"].connections == [
        ("activate", callbacks.on_move_pane_left)
    ]
    assert items_by_label["Move pane right"].connections == [
        ("activate", callbacks.on_move_pane_right)
    ]


def test_tab_context_menu_contains_user_shell_new_tab(monkeypatch):
    import guake.menus as menus

    fake_gtk = SimpleNamespace(
        Menu=FakeMenu,
        MenuItem=FakeMenuItem,
    )
    monkeypatch.setattr(menus, "Gtk", fake_gtk)

    callbacks = FakeCallbacks()
    menu = mk_tab_context_menu(callbacks)
    items_by_label = {
        item.label: item
        for item in menu.items
        if isinstance(item, FakeMenuItem)
    }

    assert items_by_label["New Tab with User Shell"].connections == [
        ("activate", callbacks.on_new_tab_with_user_shell)
    ]


def test_notebook_context_menu_contains_user_shell_new_tab(monkeypatch):
    import guake.menus as menus

    fake_gtk = SimpleNamespace(
        Menu=FakeMenu,
        MenuItem=FakeMenuItem,
        ImageMenuItem=FakeMenuItem,
        SeparatorMenuItem=FakeSeparatorMenuItem,
    )
    monkeypatch.setattr(menus, "Gtk", fake_gtk)

    callbacks = FakeCallbacks()
    menu = mk_notebook_context_menu(callbacks)
    items_by_label = {
        item.label: item
        for item in menu.items
        if isinstance(item, FakeMenuItem)
    }

    assert items_by_label["New Tab with User Shell"].connections == [
        ("activate", callbacks.on_new_tab_with_user_shell)
    ]


def test_tab_context_user_shell_new_tab_callback():
    general_settings = SimpleNamespace(get_boolean=lambda key: False)
    guake = SimpleNamespace(settings=SimpleNamespace(general=general_settings))
    notebook = SimpleNamespace(guake=guake, new_page_with_focus=MagicMock())
    tab_label = SimpleNamespace(notebook=notebook)

    TabLabelEventBox.on_new_tab_with_user_shell(tab_label, None)

    notebook.new_page_with_focus.assert_called_once_with(use_user_shell=True)


def test_terminal_context_callbacks_move_pane(monkeypatch):
    from guake import split_utils

    calls = []
    terminal = object()
    window = object()

    class FakePaneMover:
        def __init__(self, mover_window):
            calls.append(("init", mover_window))

        def move_up(self, mover_terminal):
            calls.append(("up", mover_terminal))

        def move_down(self, mover_terminal):
            calls.append(("down", mover_terminal))

        def move_left(self, mover_terminal):
            calls.append(("left", mover_terminal))

        def move_right(self, mover_terminal):
            calls.append(("right", mover_terminal))

    monkeypatch.setattr(split_utils, "PaneMover", FakePaneMover)

    callbacks = TerminalContextMenuCallbacks(terminal, window, object(), object())
    callbacks.on_move_pane_up()
    callbacks.on_move_pane_down()
    callbacks.on_move_pane_left()
    callbacks.on_move_pane_right()

    assert calls == [
        ("init", window),
        ("up", terminal),
        ("init", window),
        ("down", terminal),
        ("init", window),
        ("left", terminal),
        ("init", window),
        ("right", terminal),
    ]


def make_terminal_menu(monkeypatch, callbacks):
    import guake.menus as menus

    fake_gtk = SimpleNamespace(
        Menu=FakeMenu,
        MenuItem=FakeMenuItem,
        ImageMenuItem=FakeMenuItem,
        SeparatorMenuItem=FakeSeparatorMenuItem,
        Clipboard=FakeClipboard,
    )
    monkeypatch.setattr(menus, "Gtk", fake_gtk)
    monkeypatch.setattr(menus, "CustomCommands", FakeCustomCommands)
    menu = mk_terminal_context_menu(
        FakeTerminal(),
        SimpleNamespace(get_display=lambda: object()),
        SimpleNamespace(general=SimpleNamespace(get_string=lambda key: None)),
        callbacks,
    )
    return {item.label: item for item in menu.items if isinstance(item, FakeMenuItem)}


def test_terminal_context_menu_lists_other_tabs_for_pane_swap(monkeypatch):
    callbacks = FakeCallbacks()
    callbacks.swap_pane_tabs = [(0, "first"), (2, "third")]

    items_by_label = make_terminal_menu(monkeypatch, callbacks)

    submenu_items = items_by_label["Swap pane with tab"].submenu.items
    assert [item.label for item in submenu_items] == ["1. first", "3. third"]
    assert submenu_items[1].connections == [("activate", callbacks.on_swap_pane_with_tab, 2)]


def test_terminal_context_menu_hides_pane_swap_without_other_tabs(monkeypatch):
    items_by_label = make_terminal_menu(monkeypatch, FakeCallbacks())

    assert "Swap pane with tab" not in items_by_label


def test_terminal_context_callbacks_swap_pane_with_tab(monkeypatch):
    from guake import split_utils

    calls = []
    terminal = object()
    pages = [object(), object(), object()]
    notebook = SimpleNamespace(
        find_page_index_by_terminal=lambda term: 1,
        iter_pages=lambda: iter(pages),
        get_tab_text_page=lambda page: f"tab{pages.index(page)}",
    )

    class FakeTabPaneMover:
        def __init__(self, mover_notebook):
            calls.append(("init", mover_notebook))

        def move_to_tab(self, mover_terminal, page_num):
            calls.append(("move", mover_terminal, page_num))

    monkeypatch.setattr(split_utils, "TabPaneMover", FakeTabPaneMover)

    callbacks = TerminalContextMenuCallbacks(terminal, object(), object(), notebook)

    assert callbacks.get_swap_pane_tabs() == [(0, "tab0"), (2, "tab2")]
    callbacks.on_swap_pane_with_tab(None, 2)
    assert calls == [("init", notebook), ("move", terminal, 2)]
