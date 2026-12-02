import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gdk
from gi.repository import Gtk

from guake.dialogs import PromptQuitDialog
from guake.globals import PROMPT_ALWAYS
from guake.globals import PROMPT_PROCESSES
from guake.utils import get_foreground_processes


class DetachedTerminalWindow(Gtk.Window):
    """A desktop window hosting one live TerminalBox."""

    def __init__(self, pane):
        page = pane.get_root_box()
        self.guake = page.get_guake()
        self.use_user_shell = page.use_user_shell
        self.custom_title = None
        if getattr(page, "custom_label_set", False):
            self.custom_title = page.get_notebook().get_tab_text_page(page)
        super().__init__(title=self.custom_title or self.guake.compute_tab_title(pane.terminal))
        self.set_default_size(pane.get_allocated_width(), pane.get_allocated_height())
        self.connect("delete-event", self.on_delete)

    def get_notebook(self):
        return self.guake.get_notebook()

    def remove_dead_child(self, child):
        self.destroy()

    def attach_menu(self):
        notebook = self.guake.get_notebook()
        menu = Gtk.Menu()
        for index, page in enumerate(notebook.iter_pages(), start=1):
            item = Gtk.MenuItem(label=f"{index}. {notebook.get_tab_text_page(page)}")
            item.connect("activate", self.attach, page)
            menu.add(item)
        menu.add(Gtk.SeparatorMenuItem())
        item = Gtk.MenuItem(label=_("New Tab"))
        item.connect("activate", self.attach, None)
        menu.add(item)
        return menu

    def attach(self, item, page):
        self.guake.get_notebook().attach_pane(self, page)

    def on_delete(self, *args):
        pane = self.get_child()
        if pane is None:
            return False
        prompt = self.guake.settings.general.get_int("prompt-on-close-tab")
        procs = get_foreground_processes(pane.iter_terminals())
        if prompt == PROMPT_ALWAYS or (prompt == PROMPT_PROCESSES and procs):
            dialog = PromptQuitDialog(self, procs, -1, None, closing_pane=True)
            if not dialog.close_tab():
                return True
        if self.get_child() is pane:
            pane.terminal.kill()
        return False

    def toggle_fullscreen(self, *args):
        if self.get_window().get_state() & Gdk.WindowState.FULLSCREEN:
            self.unfullscreen()
        else:
            self.fullscreen()

    def activate_shortcut(self, binding):
        terminal = self.get_child().terminal
        actions = {
            "clipboard-copy": terminal.copy_clipboard,
            "clipboard-paste": terminal.paste_clipboard,
            "select-all": terminal.select_all,
            "clear-terminal": terminal.clear_screen,
            "reset-terminal": lambda: terminal.reset(True, True),
            "zoom-in": terminal.increase_font_size,
            "zoom-in-alt": terminal.increase_font_size,
            "zoom-out": terminal.decrease_font_size,
            "toggle-fullscreen": self.toggle_fullscreen,
            "close-terminal": self.close,
            "close-tab": self.close,
        }
        action = actions.get(binding)
        if action:
            action()
            return True
        return False
