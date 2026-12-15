# -*- coding: utf-8 -*-

from types import SimpleNamespace

import gi
import pytest

gi.require_version("Gdk", "3.0")
from gi.repository import Gdk

import guake.terminal

from guake.terminal import GuakeTerminal
from guake.terminal import build_shell_argv


class FakeGeneralSettings:
    def __init__(self, default_shell, login_shell=False):
        self.default_shell = default_shell
        self.login_shell = login_shell

    def get_string(self, key):
        assert key == "default-shell"
        return self.default_shell

    def get_boolean(self, key):
        assert key == "use-login-shell"
        return self.login_shell


class FakeTerminal:
    def __init__(self):
        self.fed_child = []

    def feed_child(self, text):
        self.fed_child.append(text)


class FakeKeymap:
    def __init__(self, keyval):
        self.keyval = keyval

    def translate_keyboard_state(self, hardware_keycode, state, group):
        return True, self.keyval, group, 0, Gdk.ModifierType(0)


def make_key_event(keyval, state, hardware_keycode=None, group=0):
    return SimpleNamespace(
        keyval=keyval,
        state=state,
        hardware_keycode=hardware_keycode,
        group=group,
    )


def patch_hardware_keyval(monkeypatch, keyval):
    monkeypatch.setattr(guake.terminal.Gdk.Display, "get_default", lambda: object())
    monkeypatch.setattr(
        guake.terminal.Gdk.Keymap,
        "get_for_display",
        lambda display: FakeKeymap(keyval),
    )


def test_build_shell_argv_uses_configured_shell(monkeypatch, tmp_path):
    configured_shell = tmp_path / "tmux"
    configured_shell.write_text("")
    monkeypatch.setenv("SHELL", "/bin/zsh")

    argv = build_shell_argv(FakeGeneralSettings(str(configured_shell)))

    assert argv == [str(configured_shell)]


def test_build_shell_argv_can_force_user_shell(monkeypatch, tmp_path):
    configured_shell = tmp_path / "tmux"
    configured_shell.write_text("")
    monkeypatch.setenv("SHELL", "/bin/zsh")

    argv = build_shell_argv(
        FakeGeneralSettings(str(configured_shell), login_shell=True),
        use_user_shell=True,
    )

    assert argv == ["/bin/zsh", "--login"]


@pytest.mark.parametrize("foreground_pid", [123, 456])
def test_clear_screen_redraws_only_the_foreground_shell(mocker, foreground_pid):
    terminal = mocker.Mock(pid=123)
    terminal.get_pty.return_value.get_fd.return_value = 10
    get_foreground = mocker.patch("guake.terminal.os.tcgetpgrp", return_value=foreground_pid)

    GuakeTerminal.clear_screen(terminal)

    terminal.feed.assert_called_once_with(b"\x1b[H\x1b[2J\x1b[3J")
    get_foreground.assert_called_once_with(10)
    if foreground_pid == terminal.pid:
        terminal.feed_child.assert_called_once_with("\x0c")
    else:
        terminal.feed_child.assert_not_called()


def test_submit_text_pastes_then_presses_enter(mocker):
    terminal = mocker.Mock()
    terminal.get_foreground_pid.return_value = 123
    timeout_add = mocker.patch("guake.terminal.GLib.timeout_add")

    assert GuakeTerminal.submit_text(terminal, "first\nsecond", 123)

    terminal.paste_text.assert_called_once_with("first\nsecond")
    terminal.feed_child.assert_not_called()
    timeout_add.assert_called_once_with(guake.terminal.SUBMIT_DELAY_MS, terminal._press_enter, 123)
    assert GuakeTerminal._press_enter(terminal, 123) is False
    terminal.feed_child.assert_called_once_with("\r")


def test_submit_text_refuses_when_another_process_is_in_the_foreground(mocker):
    terminal = mocker.Mock()
    terminal.get_foreground_pid.return_value = 456
    timeout_add = mocker.patch("guake.terminal.GLib.timeout_add")

    assert not GuakeTerminal.submit_text(terminal, "rm -rf build", 123)
    assert GuakeTerminal._press_enter(terminal, 123) is False

    terminal.paste_text.assert_not_called()
    terminal.feed_child.assert_not_called()
    timeout_add.assert_not_called()


@pytest.mark.parametrize("foreground_pid, sent", [(123, True), (456, False)])
def test_send_keys_only_reaches_the_expected_process(mocker, foreground_pid, sent):
    terminal = mocker.Mock()
    terminal.get_foreground_pid.return_value = foreground_pid

    assert GuakeTerminal.send_keys(terminal, "\x1b[A", 123) is sent
    assert terminal.feed_child.call_args_list == ([mocker.call("\x1b[A")] if sent else [])


def test_get_screen_text_reads_around_the_cursor(mocker):
    terminal = mocker.Mock()
    terminal.get_cursor_position.return_value = (4, 100)
    terminal.get_row_count.return_value = 26
    terminal.get_column_count.return_value = 80
    terminal.get_text_range_format.return_value = ("screen", 6)

    assert GuakeTerminal.get_screen_text(terminal) == "screen"
    terminal.get_text_range_format.assert_called_once_with(
        guake.terminal.Vte.Format.TEXT, 75, 0, 126, 80
    )


def test_ctrl_backspace_sends_backward_word_delete():
    terminal = FakeTerminal()
    event = make_key_event(Gdk.KEY_BackSpace, Gdk.ModifierType.CONTROL_MASK)

    handled = GuakeTerminal.key_press(terminal, terminal, event)

    assert handled
    assert terminal.fed_child == ["\x17"]


def test_ctrl_delete_sends_forward_word_delete():
    terminal = FakeTerminal()
    event = make_key_event(Gdk.KEY_Delete, Gdk.ModifierType.CONTROL_MASK)

    handled = GuakeTerminal.key_press(terminal, terminal, event)

    assert handled
    assert terminal.fed_child == ["\x1bd"]


def test_ctrl_word_delete_ignores_lock_modifiers():
    terminal = FakeTerminal()
    event = make_key_event(
        Gdk.KEY_BackSpace,
        Gdk.ModifierType.CONTROL_MASK
        | Gdk.ModifierType.LOCK_MASK
        | Gdk.ModifierType.MOD2_MASK,
    )

    handled = GuakeTerminal.key_press(terminal, terminal, event)

    assert handled
    assert terminal.fed_child == ["\x17"]


def test_ctrl_word_delete_ignores_layout_modifiers():
    terminal = FakeTerminal()
    event = make_key_event(
        Gdk.KEY_BackSpace,
        Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.MOD5_MASK,
    )

    handled = GuakeTerminal.key_press(terminal, terminal, event)

    assert handled
    assert terminal.fed_child == ["\x17"]


def test_ctrl_word_delete_handles_backspace_control_keyvals(monkeypatch):
    patch_hardware_keyval(monkeypatch, Gdk.KEY_BackSpace)

    for keyval in (8, 127):
        terminal = FakeTerminal()
        event = make_key_event(keyval, Gdk.ModifierType.CONTROL_MASK, hardware_keycode=22)

        handled = GuakeTerminal.key_press(terminal, terminal, event)

        assert handled
        assert terminal.fed_child == ["\x17"]


def test_ctrl_word_delete_handles_backspace_control_keyvals_without_control_state(monkeypatch):
    patch_hardware_keyval(monkeypatch, Gdk.KEY_BackSpace)

    terminal = FakeTerminal()
    event = make_key_event(8, Gdk.ModifierType(0), hardware_keycode=22)

    handled = GuakeTerminal.key_press(terminal, terminal, event)

    assert handled
    assert terminal.fed_child == ["\x17"]


def test_ctrl_word_delete_does_not_treat_ctrl_h_as_backspace(monkeypatch):
    patch_hardware_keyval(monkeypatch, Gdk.KEY_h)

    terminal = FakeTerminal()
    event = make_key_event(8, Gdk.ModifierType.CONTROL_MASK, hardware_keycode=43)

    handled = GuakeTerminal.key_press(terminal, terminal, event)

    assert not handled
    assert terminal.fed_child == []


def test_ctrl_word_delete_handles_keypad_delete():
    terminal = FakeTerminal()
    event = make_key_event(Gdk.KEY_KP_Delete, Gdk.ModifierType.CONTROL_MASK)

    handled = GuakeTerminal.key_press(terminal, terminal, event)

    assert handled
    assert terminal.fed_child == ["\x1bd"]


def test_ctrl_word_delete_passes_through_plain_delete_keys():
    terminal = FakeTerminal()
    event = make_key_event(Gdk.KEY_BackSpace, Gdk.ModifierType(0))

    handled = GuakeTerminal.key_press(terminal, terminal, event)

    assert not handled
    assert terminal.fed_child == []


def test_ctrl_word_delete_passes_through_shift_modified_delete_keys():
    terminal = FakeTerminal()
    event = make_key_event(
        Gdk.KEY_Delete, Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.SHIFT_MASK
    )

    handled = GuakeTerminal.key_press(terminal, terminal, event)

    assert not handled
    assert terminal.fed_child == []
