import os
import sys
import types
from unittest.mock import MagicMock

os.environ["QT_QPA_PLATFORM"] = "offscreen"

# Ensure addons21 root is on sys.path so relative imports work inside Anki_EDN_Lier_les_cartes
_ADDONS_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _ADDONS_ROOT not in sys.path:
    sys.path.insert(0, _ADDONS_ROOT)


def _install_anki_stubs():
    """Minimal stubs for aqt / anki when running pytest outside Anki."""
    if "aqt" in sys.modules and getattr(sys.modules["aqt"], "_edn_test_stub", False):
        return

    from PyQt6 import QtCore, QtGui, QtWidgets

    aqt_mod = types.ModuleType("aqt")
    aqt_mod._edn_test_stub = True
    aqt_mod.mw = MagicMock()
    aqt_mod.mw.addonManager = MagicMock()
    aqt_mod.mw.addonManager.getConfig.return_value = {}
    aqt_mod.dialogs = MagicMock()

    gui_hooks_mod = types.ModuleType("aqt.gui_hooks")
    for hook_name in (
        "editor_did_init",
        "webview_did_receive_js_message",
        "editor_did_init_buttons",
        "webview_will_set_content",
        "state_shortcuts_will_change",
        "webview_will_show_context_menu",
        "add_cards_did_add_note",
        "browser_menus_did_init",
        "browser_will_show_context_menu",
        "reviewer_did_show_answer",
        "reviewer_did_show_question",
        "reviewer_will_end",
        "previewer_will_show",
        "theme_did_change",
        "operation_did_execute",
        "editor_did_unfocus_field",
        "editor_did_fire_typing_timer",
        "editor_will_load_note",
        "editor_did_load_note",
        "main_window_did_init",
        "editor_did_init_shortcuts",
        "browser_did_change_row",
        "reviewer_did_show_question",
    ):
        setattr(gui_hooks_mod, hook_name, [])
    aqt_mod.gui_hooks = gui_hooks_mod

    qt_mod = types.ModuleType("aqt.qt")
    for mod in (QtCore, QtGui, QtWidgets):
        for attr in dir(mod):
            if not attr.startswith("_"):
                setattr(qt_mod, attr, getattr(mod, attr))
    qt_mod.QWebEngineSettings = MagicMock()
    qt_mod.QWebEngineProfile = MagicMock()

    editor_mod = types.ModuleType("aqt.editor")
    editor_mod.Editor = MagicMock

    utils_mod = types.ModuleType("aqt.utils")
    utils_mod.showInfo = MagicMock()
    utils_mod.tooltip = MagicMock()
    utils_mod.askUser = MagicMock(return_value=False)
    aqt_mod.utils = utils_mod

    webview_mod = types.ModuleType("aqt.webview")
    webview_mod.WebContent = MagicMock
    webview_mod.AnkiWebView = QtWidgets.QWidget
    aqt_mod.webview = webview_mod

    browser_mod = types.ModuleType("aqt.browser")
    browser_mod.Browser = MagicMock

    clayout_mod = types.ModuleType("aqt.clayout")
    clayout_mod.CardLayout = MagicMock

    ops_mod = types.ModuleType("aqt.operations")
    ops_mod.QueryOp = MagicMock

    anki_mod = types.ModuleType("anki")
    anki_hooks_mod = types.ModuleType("anki.hooks")
    anki_hooks_mod.card_did_render = []
    anki_mod.hooks = anki_hooks_mod

    sys.modules["aqt"] = aqt_mod
    sys.modules["aqt.gui_hooks"] = gui_hooks_mod
    sys.modules["aqt.qt"] = qt_mod
    sys.modules["aqt.editor"] = editor_mod
    sys.modules["aqt.utils"] = utils_mod
    sys.modules["aqt.webview"] = webview_mod
    sys.modules["aqt.browser"] = browser_mod
    sys.modules["aqt.clayout"] = clayout_mod
    sys.modules["aqt.operations"] = ops_mod
    sys.modules["anki"] = anki_mod
    sys.modules["anki.hooks"] = anki_hooks_mod


_install_anki_stubs()

import Anki_EDN_Lier_les_cartes.linked_cards as lc
import Anki_EDN_Lier_les_cartes.editor_assistant as ea


def test_extract_badge_nids_supports_ankicollab_sanitized_badges():
    html = (
        '<span class="edn-desc">Card A</span>&nbsp;—&nbsp;'
        '<kbd class="clickable_cards"><span class="edn-nid">1669544461685</span></kbd><br>'
        'Voir <kbd class="clickable_cards">'
        '<span class="edn-nid" style="display:none;font-size:0;line-height:0">1666776050088</span>ici</kbd><br>'
        'Direct <kbd class="clickable_cards">1711111111111</kbd><br>'
        'Complet <kbd class="clickable_cards" contenteditable="false" tabindex="0" data-nid="1722222222222">'
        '<span class="edn-nid">1722222222222</span></kbd>'
    )
    nids = lc._extract_badge_nids(html)
    assert set(nids) == {
        "1669544461685",
        "1666776050088",
        "1711111111111",
        "1722222222222",
    }


def test_update_link_description_in_note_works_without_data_nid():
    class DummyNote:
        def __init__(self, fields):
            self.fields = fields

    nid1 = "1669544461685"
    nid2 = "1666776050088"
    original = (
        f'<span class="edn-desc">Autre</span>&nbsp;—&nbsp;'
        f'<kbd class="clickable_cards"><span class="edn-nid">{nid1}</span></kbd><br>'
        f'<span class="edn-desc">Ancien titre</span>&nbsp;—&nbsp;'
        f'<kbd class="clickable_cards"><span class="edn-nid">{nid2}</span></kbd>'
    )
    note = DummyNote([original])
    changed = lc.update_link_description_in_note(note, nid2, "Nouveau titre")
    assert changed is True
    assert '<span class="edn-desc">Autre</span>' in note.fields[0]
    assert f'<span class="edn-desc">Nouveau titre</span>&nbsp;—&nbsp;<kbd class="clickable_cards"><span class="edn-nid">{nid2}</span>' in note.fields[0]
    assert note.fields[0].count("</kbd>") == 2

    # Plain-text description before sanitized badge
    note2 = DummyNote([f'Ancien texte — <kbd class="clickable_cards"><span class="edn-nid">{nid2}</span></kbd>'])
    changed2 = lc.update_link_description_in_note(note2, nid2, "Titre mis à jour")
    assert changed2 is True
    assert note2.fields[0] == f'<span class="edn-desc">Titre mis à jour</span>&nbsp;—&nbsp;<kbd class="clickable_cards"><span class="edn-nid">{nid2}</span></kbd>'


def test_clean_kbd_html_flattens_nested_ankicollab_badge():
    nid = "1669544461685"
    nested = (
        f'<kbd class="clickable_cards">Texte externe '
        f'<kbd class="clickable_cards"><span class="edn-nid">{nid}</span></kbd>'
        f'</kbd>'
    )
    cleaned = lc._clean_kbd_html(nested)
    assert cleaned.count("<kbd") == 1
    assert f'data-nid="{nid}"' in cleaned
    assert "Texte externe" in cleaned


def test_extract_nids_from_fields_list_handles_sanitized_badges():
    fields = [
        '<span class="edn-desc">Test</span> — <kbd class="clickable_cards"><span class="edn-nid">1669544461685</span></kbd>',
        '<kbd class="clickable_cards"><span class="edn-nid">1234567890</span></kbd>',
    ]
    nids = ea.extract_nids_from_fields_list(fields)
    assert "1669544461685" in nids
    assert "1234567890" in nids


def test_link_inserter_preserves_and_replaces_sanitized_badges(monkeypatch):
    nid = "1669544461685"
    sanitized_badge = f'<kbd class="clickable_cards"><span class="edn-nid">{nid}</span></kbd>'

    class DummyNote:
        def __init__(self, flds):
            self.id = 999999
            self.fields = list(flds)

        def note_type(self):
            return {"flds": [{"name": "Recto"}, {"name": "Cartes liées"}]}

    col_note = DummyNote(["Question", f"Intro {sanitized_badge}:::EDN_MARKER:::"])
    mock_col = MagicMock()
    mock_col.get_note.return_value = col_note
    monkeypatch.setattr(lc.mw, "col", mock_col, raising=False)
    monkeypatch.setattr(lc, "editor_save_now", lambda editor, cb, keep_focus=True: cb())
    monkeypatch.setattr(lc, "editor_reload_note", lambda editor, *a, **kw: None)
    monkeypatch.setattr(lc, "_detect_link_insertion_mode", lambda *a, **kw: (1, ":::EDN_MARKER:::", False, False, False))

    editor = MagicMock()
    editor.note = col_note
    editor.web = MagicMock()

    inserter = lc.LinkInserter(editor)
    inserter.insert_link([(nid, "Titre")], target_fidx=1)

    updated = col_note.fields[1]
    assert updated.count(nid) >= 1
    assert updated.count("<kbd") == 1
    assert '<span class="edn-desc">Titre</span>' in updated
    assert ":::EDN_MARKER:::" not in updated


def test_editor_js_repairs_ankicollab_badge_attributes():
    # Ensure the injected editor JS contains the Shadow DOM & light DOM badge repair routine
    with open(lc.__file__, "r", encoding="utf-8") as fh:
        src = fh.read()
    assert "function _repairEdnBadgesInRoot(root)" in src
    assert "kbd.setAttribute('contenteditable', 'false')" in src
    assert "kbd.setAttribute('tabindex', '0')" in src
    assert "kbd.setAttribute('data-nid', nid)" in src
    assert "ed.shadowRoot._ednBadgeObserver" in src


def test_editor_js_hover_paste_handler_syntax_regression():
    import re

    editor = MagicMock()
    editor.web = MagicMock()
    lc._do_editor_init(editor)

    eval_scripts = [call.args[0] for call in editor.web.eval.call_args_list if call.args]
    hover_scripts = [s for s in eval_scripts if "_ednEditorHoverInit" in s]
    assert len(hover_scripts) == 1
    js_hover = hover_scripts[0]

    assert "if (nid && nid.length > 9)" in js_hover
    assert "if nid && nid.length > 9" not in js_hover
    assert "pycmd('edn_paste_titles:'" in js_hover

    for lineno, line in enumerate(js_hover.splitlines(), 1):
        stripped = line.strip()
        if stripped.startswith("//"):
            continue
        assert not re.match(
            r"^(?:else\s+)?(if|while|for|catch)\s+[A-Za-z_$!]", stripped
        ), f"Malformed JS control statement at js_hover line {lineno}: {stripped}"


def test_link_inserter_with_text_removes_selected_word_before_marker(monkeypatch):
    nid = "1669544461685"
    marker = '<span id="edn-cursor-marker" class="edn-cursor-marker">:::EDN_MARKER:::</span>'

    class DummyNote:
        def __init__(self, flds):
            self.id = 999998
            self.fields = list(flds)

        def note_type(self):
            return {"flds": [{"name": "Recto"}, {"name": "Cartes liées"}]}

    monkeypatch.setattr(lc, "editor_save_now", lambda editor, cb, keep_focus=True: cb())
    monkeypatch.setattr(lc, "editor_reload_note", lambda editor, *a, **kw: None)
    monkeypatch.setattr(lc, "tooltip", lambda *a, **kw: None)

    def _run(field_html, selected_text):
        col_note = DummyNote(["Question", field_html])
        mock_col = MagicMock()
        mock_col.get_note.return_value = col_note
        monkeypatch.setattr(lc.mw, "col", mock_col, raising=False)
        editor = MagicMock()
        editor.note = col_note
        editor.web = MagicMock()
        lc.LinkInserter(editor).insert_link_with_text(nid, selected_text, target_fidx=1)
        return col_note.fields[1]

    # 1. Simple word in the middle of a sentence
    res1 = _run(f"Le patient présente une dyspnée{marker} aiguë", "dyspnée")
    assert res1.startswith("Le patient présente une <kbd ")
    assert res1.endswith("</kbd>&nbsp; aiguë")
    assert "dyspnée<kbd" not in res1
    assert ":::EDN_MARKER:::" not in res1

    # 2. Multi-word with &nbsp;, HTML entity, and trailing space before marker
    res2 = _run(f"Voir A&nbsp;&amp;&nbsp;B {marker}ici", "A & B")
    assert res2.startswith("Voir <kbd ")
    assert res2.endswith("</kbd>&nbsp;ici")
    assert "A&nbsp;&amp;&nbsp;B" not in res2

    # 3. Earlier occurrence of the same word must remain untouched
    res3 = _run(f"Hypertension : hypertension{marker} artérielle", "hypertension")
    assert res3.startswith("Hypertension : <kbd ")
    assert res3.endswith("</kbd>&nbsp; artérielle")
    assert res3.count("hypertension") == 1  # only inside the <kbd>


def test_replace_existing_badge_title_in_html_variants():
    nid = "1586885623516"
    badge = f'<kbd class="clickable_cards" contenteditable="false" tabindex="0" data-nid="{nid}"><span class="edn-nid">{nid}</span></kbd>'
    other_badge = '<kbd class="clickable_cards" contenteditable="false" tabindex="0" data-nid="1111111111111"><span class="edn-nid">1111111111111</span></kbd>'
    full_title = "Causes d'hypercholestérolémie pure isolée primitive"
    full_title_escaped = "Causes d&#39;hypercholestérolémie pure isolée primitive"
    new_link = lc.make_card_link(nid, full_title) + "&nbsp;"

    # 1. Standard <span class="edn-desc"> short title + marker + trailing line
    src1 = (
        f'<span class="edn-desc">Causes</span>&nbsp;—&nbsp;{badge}'
        f'<span id="edn-cursor-marker">:::EDN_MARKER:::</span>&nbsp;<br>'
        f'<span class="edn-desc">Autre</span>&nbsp;—&nbsp;{other_badge}'
    )
    out1, replaced1 = lc.replace_existing_badge_title_in_html(src1, nid, new_link)
    assert replaced1 is True
    assert f'<span class="edn-desc">{full_title_escaped}</span>' in out1
    assert '<span class="edn-desc">Causes</span>' not in out1
    assert '<span class="edn-desc">Autre</span>' in out1
    assert out1.count("<kbd") == 2
    assert ":::EDN_MARKER:::" not in out1

    # 2. Plain-text manual title with triple-hyphen dash on second line
    src2 = f'<span class="edn-desc">Autre</span>&nbsp;—&nbsp;{other_badge}<br>Titre court --- {badge}'
    out2, replaced2 = lc.replace_existing_badge_title_in_html(src2, nid, new_link)
    assert replaced2 is True
    assert out2.startswith(f'<span class="edn-desc">Autre</span>&nbsp;—&nbsp;{other_badge}<br>')
    assert f'<span class="edn-desc">{full_title_escaped}</span>&nbsp;—&nbsp;{badge}' in out2
    assert "Titre court" not in out2

    # 3. Naked badge without any preceding title
    src3 = f"Intro<br>{badge}"
    out3, replaced3 = lc.replace_existing_badge_title_in_html(src3, nid, new_link)
    assert replaced3 is True
    assert out3 == f"Intro<br>{new_link}"
    assert out3.count("<kbd") == 1


def test_create_link_for_nid_replaces_existing_badge_with_full_recto(monkeypatch):
    src_nid = 1700000000001
    tgt_nid = 1586885623516
    tgt_nid_str = str(tgt_nid)
    full_recto = "Quelles sont les causes d'hypercholestérolémie pure isolée primitive ?"
    full_recto_escaped = "Quelles sont les causes d&#39;hypercholestérolémie pure isolée primitive ?"

    class DummyNote:
        def __init__(self, note_id, fields):
            self.id = note_id
            self.fields = list(fields)

        def note_type(self):
            return {"name": "Basique", "type": 0, "flds": [{"name": "Recto"}, {"name": "Infos"}, {"name": "Cartes liées"}]}

    badge = f'<kbd class="clickable_cards" contenteditable="false" tabindex="0" data-nid="{tgt_nid_str}"><span class="edn-nid">{tgt_nid_str}</span></kbd>'
    source_note = DummyNote(
        src_nid,
        [
            "Hypercholestérolémie pure",
            f'<span class="edn-desc">Causes</span>&nbsp;—&nbsp;{badge}',
            "",
        ],
    )
    target_note = DummyNote(tgt_nid, [full_recto, "Réponse détaillée", ""])

    mock_col = MagicMock()
    mock_col.get_note.side_effect = lambda nid_arg: target_note if int(nid_arg) == tgt_nid else source_note
    monkeypatch.setattr(lc.mw, "col", mock_col, raising=False)
    monkeypatch.setattr(lc, "editor_save_now", lambda editor, cb, keep_focus=True: cb())
    monkeypatch.setattr(lc, "editor_reload_note", lambda editor, *a, **kw: None)
    tooltips = []
    monkeypatch.setattr(lc, "tooltip", lambda msg, *a, **kw: tooltips.append(msg))
    mirror_calls = []
    monkeypatch.setattr(lc._proposal_queue, "add", lambda fn: mirror_calls.append(fn))

    editor = MagicMock()
    editor.note = source_note
    editor.currentField = None
    editor.last_field_index = None
    editor.web = MagicMock()

    # Even if cursor focus wasn't reported (target_fidx=None), replace_existing_title locates field 1
    lc.create_link_for_nid(
        editor,
        tgt_nid_str,
        with_recto=True,
        force_full_recto=True,
        replace_existing_title=True,
        target_fidx=None,
    )

    updated = source_note.fields[1]
    assert f'<span class="edn-desc">{full_recto_escaped}</span>' in updated
    assert '<span class="edn-desc">Causes</span>' not in updated
    assert updated.count("<kbd") == 1
    assert source_note.fields[2] == ""
    assert mirror_calls == []
    assert any("Titre mis à jour" in t for t in tooltips)


def test_mirror_dialog_ctrl_enter_accepts(monkeypatch):
    from PyQt6.QtCore import QEvent, Qt
    from PyQt6.QtGui import QKeyEvent
    from PyQt6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])

    class DummyNote:
        def __init__(self, note_id, fields):
            self.id = note_id
            self.fields = list(fields)

        def note_type(self):
            return {"name": "Basique", "type": 0, "flds": [{"name": "Recto"}, {"name": "Cartes liées"}]}

    monkeypatch.setattr(lc, "_is_night_mode", lambda: False)
    src_note = DummyNote(1700000000010, ["Source recto", ""])
    tgt_note = DummyNote(1700000000011, ["Spectre utile du cotrimoxazole", ""])

    dialog = lc.MirrorSelectionDialog(None, [("1700000000011", tgt_note, 1)], source_note=src_note)
    accepted_calls = []
    monkeypatch.setattr(dialog, "accept", lambda: accepted_calls.append(True))

    # 1. Main Enter (Key_Return) + Ctrl
    ev_ret = QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Return, Qt.KeyboardModifier.ControlModifier)
    dialog.keyPressEvent(ev_ret)
    assert len(accepted_calls) == 1

    # 2. Numpad Enter (Key_Enter) + Ctrl
    ev_ent = QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Enter, Qt.KeyboardModifier.ControlModifier)
    dialog.keyPressEvent(ev_ent)
    assert len(accepted_calls) == 2

    # 3. Plain Enter without Ctrl must NOT trigger accept
    ev_plain = QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Return, Qt.KeyboardModifier.NoModifier)
    dialog.keyPressEvent(ev_plain)
    assert len(accepted_calls) == 2

    assert len(getattr(dialog, "_ctrl_enter_shortcuts", [])) == 2
    dialog.close()
    assert app is not None


def test_editor_assistant_preview_popup_has_isolated_class(monkeypatch):
    card_mock = MagicMock()
    card_mock.lapses = 0
    card_mock.reps = 0
    card_mock.answer.return_value = (
        '<div class="section"><div class="items cartesLiees">'
        '<kbd class="clickable_cards" data-nid="1643730292449">'
        '<span class="edn-nid" style="display:none;font-size:0;line-height:0">1643730292449</span>'
        'Néphroprotection</kbd></div></div>'
    )
    note_mock = MagicMock()
    note_mock.mod = 123456
    note_mock.cards.return_value = [card_mock]
    note_mock.note_type.return_value = {"mod": 1, "css": ""}

    monkeypatch.setattr(ea.mw.col, "get_note", lambda _nid: note_mock)
    monkeypatch.setattr(ea.mw.addonManager, "addonFromModule", lambda _m: "Anki_EDN_Lier_les_cartes")
    monkeypatch.setattr(ea, "_ASSISTANT_NOTE_DATA_CACHE", {})
    monkeypatch.setattr(ea.QTimer, "singleShot", lambda *a, **kw: None)
    monkeypatch.setattr(ea, "EdnPreviewEventFilter", MagicMock())

    fake_popup = MagicMock()
    fake_web = MagicMock()
    fake_popup._edn_web = fake_web
    monkeypatch.setattr(ea, "_preview_popup", fake_popup)
    monkeypatch.setattr(ea, "_is_preview_popup_alive", lambda: True)
    monkeypatch.setattr(ea, "get_active_editor", lambda *a, **kw: None)

    ea._show_card_preview_popup("1642429620453")

    assert fake_web.stdHtml.called
    html = fake_web.stdHtml.call_args.args[0]
    assert 'class="card edn-preview-isolated" data-nid="1642429620453"' in html


def test_linked_cards_dialog_preview_html_has_isolated_class(monkeypatch):
    monkeypatch.setattr(lc.mw.addonManager, "addonFromModule", lambda _m: "Anki_EDN_Lier_les_cartes")
    dummy_dlg = types.SimpleNamespace(_get_cached_preview_css=lambda: "")
    html = lc.LinkedCardsDialog._build_full_preview_html(
        dummy_dlg,
        data={"isolated": "<span>Hyperlien</span>", "model_css": ""},
        is_night=False,
    )
    assert '<div class="card edn-preview-isolated" id="edn_card_container"><span>Hyperlien</span></div>' in html


def test_editor_js_hover_supports_nested_cursor_navigation():
    import re

    editor = MagicMock()
    editor.web = MagicMock()
    lc._do_editor_init(editor)

    eval_scripts = [call.args[0] for call in editor.web.eval.call_args_list if call.args]
    hover_scripts = [s for s in eval_scripts if "_ednEditorHoverInit" in s]
    assert len(hover_scripts) == 1
    js_hover = hover_scripts[0]

    for token in (
        "_triggerEdnNestedPreview",
        "_isNodeInPreviewBox",
        "_navigateEdnPreviewBack",
        "window._ednPreviewUpdating",
        "window._ednEdPreviewHistory",
        "anchor.isConnected",
        "stopImmediatePropagation()",
    ):
        assert token in js_hover, f"Missing {token} in js_hover"

    # Verify balanced braces/parens/brackets outside string/template/regex/comment tokens
    stack = []
    pairs = {"{": "}", "(": ")", "[": "]"}
    closing = {v: k for k, v in pairs.items()}
    regex_prefixes = set("(,=:[!&|?{};~+-*%^<>")
    regex_kw = {"return", "typeof", "void", "delete", "in", "instanceof", "new", "case", "else", "throw"}
    i = 0
    n = len(js_hover)
    state = "code"
    in_char_class = False
    last_non_ws_idx = -1
    while i < n:
        ch = js_hover[i]
        nxt = js_hover[i + 1] if i + 1 < n else ""
        if state == "code":
            if ch == "/" and nxt == "/":
                state = "line_comment"
                i += 2
                continue
            if ch == "/" and nxt == "*":
                state = "block_comment"
                i += 2
                continue
            if ch == "/":
                prev_ch = js_hover[last_non_ws_idx] if last_non_ws_idx >= 0 else ""
                is_regex = last_non_ws_idx < 0 or prev_ch in regex_prefixes
                if not is_regex and prev_ch.isalnum():
                    m_kw = re.search(r"([A-Za-z_$][\w$]*)$", js_hover[: last_non_ws_idx + 1])
                    if m_kw and m_kw.group(1) in regex_kw:
                        is_regex = True
                if is_regex:
                    state = "regex"
                    in_char_class = False
                    i += 1
                    continue
            if ch in ("'", '"', "`"):
                state = ch
                i += 1
                continue
            if ch in pairs:
                stack.append(ch)
            elif ch in closing:
                assert stack and stack[-1] == closing[ch], f"Unmatched {ch} at index {i}"
                stack.pop()
            if not ch.isspace():
                last_non_ws_idx = i
        elif state == "line_comment":
            if ch == "\n":
                state = "code"
        elif state == "block_comment":
            if ch == "*" and nxt == "/":
                state = "code"
                i += 2
                continue
        elif state == "regex":
            if ch == "\\":
                i += 2
                continue
            if ch == "[":
                in_char_class = True
            elif ch == "]":
                in_char_class = False
            elif ch == "/" and not in_char_class:
                state = "code"
                last_non_ws_idx = i
        else:
            if ch == "\\":
                i += 2
                continue
            if ch == state:
                state = "code"
                last_non_ws_idx = i
        i += 1
    assert state == "code", f"Unterminated token state {state}"
    assert not stack, f"Unclosed delimiters in js_hover: {stack}"


def _make_recording_menu():
    from PyQt6 import QtCore

    class _FakeMenu(QtCore.QObject):
        def __init__(self, *args, **kwargs):
            super().__init__()
            self.actions = []
            self.submenus = []
            self.aboutToHide = MagicMock()
            self.exec = MagicMock()

        def addAction(self, label):
            act = MagicMock()
            act.text.return_value = label
            self.actions.append(label)
            return act

        def addMenu(self, label):
            sub = _make_recording_menu()
            self.submenus.append((label, sub))
            self.actions.append(label)
            return sub

        def addSeparator(self):
            pass

        def clear(self):
            self.actions.clear()
            self.submenus.clear()

    return _FakeMenu()


def test_on_js_message_parses_right_click_source():
    lc.on_js_message([False], "edn_right_click_nid:1700000000123|||HTA|||editor_preview", None)
    assert lc._last_right_clicked_nid == "1700000000123"
    assert lc._last_right_clicked_default_text == "HTA"
    assert lc._last_right_clicked_source == "editor_preview"
    assert lc._right_clicked_on_preview_page is False

    lc.on_js_message([False], "edn_right_click_nid:1700000000456|||Diabète", None)
    assert lc._last_right_clicked_nid == "1700000000456"
    assert lc._last_right_clicked_default_text == "Diabète"
    assert lc._last_right_clicked_source is None

    lc.on_js_message([False], "edn_right_click_nid:none", None)
    assert lc._last_right_clicked_nid is None
    assert lc._last_right_clicked_default_text == ""
    assert lc._last_right_clicked_source is None


def test_on_webview_will_show_context_menu_editor_preview_vs_editor(monkeypatch):
    class EditorWebView:
        def window(self):
            return None

        def eval(self, _js):
            pass

    webview = EditorWebView()
    monkeypatch.setattr(lc, "_can_link_from_preview", lambda *a, **kw: True)
    monkeypatch.setattr(lc, "_is_active_dialog_alive", lambda: False)

    # 1. Right-click inside #edn-preview-box in editor
    lc.on_js_message([False], "edn_right_click_nid:1700000000123||||||editor_preview", None)
    menu_preview = _make_recording_menu()
    lc.on_webview_will_show_context_menu(webview, menu_preview)

    assert "Ouvrir dans l'explorateur" in menu_preview.actions
    assert "Lier cette carte" in menu_preview.actions
    assert "Apprendre maintenant" in menu_preview.actions
    assert "Noter" in menu_preview.actions
    assert "Hyperliens" not in menu_preview.actions

    # 2. Regular right-click on an editor badge (not in preview box)
    lc.on_js_message([False], "edn_right_click_nid:1700000000123|||HTA", None)
    menu_editor = _make_recording_menu()
    lc.on_webview_will_show_context_menu(webview, menu_editor)

    assert "Ouvrir dans l'explorateur" in menu_editor.actions
    assert "Hyperliens" in menu_editor.actions
    assert "Apprendre maintenant" in menu_editor.actions
    assert "Noter" in menu_editor.actions
    assert "Lier cette carte" not in menu_editor.actions


def test_show_card_context_menu_editor_preview_adds_link_omits_hyperlinks(monkeypatch):
    eval_calls = []

    class EditorWebView:
        def window(self):
            return None

        def eval(self, js):
            eval_calls.append(js)

        def mapToGlobal(self, pt):
            return pt

    webview = EditorWebView()
    created_menus = []

    def _menu_factory(*args, **kwargs):
        m = _make_recording_menu()
        created_menus.append(m)
        return m

    monkeypatch.setattr(sys.modules["aqt.qt"], "QMenu", _menu_factory)
    monkeypatch.setattr(lc, "_can_link_from_preview", lambda *a, **kw: True)
    monkeypatch.setattr(lc, "_is_active_dialog_alive", lambda: False)

    lc.show_card_context_menu("1700000000123", pos=(10, 20), webview=webview, source="editor_preview")

    assert created_menus
    main_menu = created_menus[0]
    assert "Ouvrir dans l'explorateur" in main_menu.actions
    assert "Lier cette carte" in main_menu.actions
    assert "Apprendre maintenant" in main_menu.actions
    assert "Noter" in main_menu.actions
    assert "Hyperliens" not in main_menu.actions
    assert "window._ednContextMenuActive = true;" in eval_calls
    assert main_menu.exec.called


def test_editor_js_includes_editor_preview_context_menu_source():
    editor = MagicMock()
    editor.web = MagicMock()
    lc._do_editor_init(editor)

    eval_scripts = [call.args[0] for call in editor.web.eval.call_args_list if call.args]
    hover_scripts = [s for s in eval_scripts if "_ednEditorHoverInit" in s]
    assert len(hover_scripts) == 1
    js_hover = hover_scripts[0]

    assert "_sendEditorRightClickState" in js_hover
    assert "editor_preview" in js_hover
    assert "edn_show_context_menu:" in js_hover


def test_append_card_link_to_field_html_avoids_extra_line_breaks():
    link_b = '<span class="edn-desc">Carte A</span>&nbsp;—&nbsp;<kbd class="clickable_cards" data-nid="111"><span class="edn-nid">111</span></kbd>'
    link_c = '<span class="edn-desc">Carte C</span>&nbsp;—&nbsp;<kbd class="clickable_cards" data-nid="333"><span class="edn-nid">333</span></kbd>'

    # 1. Exact 15:08 scenario (1643984719229): field ends with </div>
    existing_div = '<div>Syndrome néphrotique —&nbsp;<kbd class="clickable_cards" data-nid="222"><span class="edn-nid">222</span></kbd></div>'
    assert lc.append_card_link_to_field_html(existing_div, link_b) == existing_div + link_b

    # 2. Trailing empty block or <br> after </div> must be stripped
    assert lc.append_card_link_to_field_html(existing_div + '<div><br></div>', link_b) == existing_div + link_b
    assert lc.append_card_link_to_field_html(existing_div + '<br>', link_b) == existing_div + link_b

    # 3. Trailing <br> / <br/> / <br><br> after inline text -> single <br> separator
    inline_1 = 'Main —&nbsp;<kbd class="clickable_cards" data-nid="222"><span class="edn-nid">222</span></kbd>'
    assert lc.append_card_link_to_field_html(inline_1 + '<br>', link_b) == inline_1 + '<br>' + link_b
    assert lc.append_card_link_to_field_html(inline_1 + '<br/><br>', link_b) == inline_1 + '<br>' + link_b

    # 4. Inline field without trailing <br> -> single <br> separator
    assert lc.append_card_link_to_field_html(inline_1, link_b) == inline_1 + '<br>' + link_b

    # 5. Visually empty fields -> returns link_html directly
    for empty_val in ('', '<br>', '<div><br></div>', '<p></p>', '&nbsp;'):
        assert lc.append_card_link_to_field_html(empty_val, link_b) == link_b

    # 6. Other closing block tags and trailing &nbsp; after </div>
    assert lc.append_card_link_to_field_html('<p>Texte</p>', link_b) == '<p>Texte</p>' + link_b
    assert lc.append_card_link_to_field_html('<ul><li>Item</li></ul>', link_b) == '<ul><li>Item</li></ul>' + link_b
    assert lc.append_card_link_to_field_html('<div>Lien 1</div>&nbsp; ', link_b) == '<div>Lien 1</div>' + link_b

    # 7. Consecutive appends: 2nd link after </div>, then 3rd link after inline 2nd link
    step2 = lc.append_card_link_to_field_html('<div>L1</div>', link_b)
    step3 = lc.append_card_link_to_field_html(step2, link_c)
    assert step3 == f'<div>L1</div>{link_b}<br>{link_c}'


def test_add_badge_to_note_does_not_insert_br_after_closing_div(monkeypatch):
    source_note = MagicMock()
    source_note.id = 1643985442733
    source_note.fields = ["Zones préférentielles des œdèmes", ""]

    target_note = MagicMock()
    target_note.id = 1643984719229
    initial_field_3 = (
        '<div>Syndrome néphrotique —&nbsp;'
        '<kbd class="clickable_cards" contenteditable="false" tabindex="0" data-nid="1643985787973">'
        '<span class="edn-nid">1643985787973</span></kbd></div>'
    )
    target_note.fields = [
        "Mécanismes de formation des œdèmes généralisés",
        "",
        "",
        initial_field_3,
    ]

    mock_col = MagicMock()
    mock_col.get_note.side_effect = lambda nid: source_note if int(nid) == source_note.id else target_note
    monkeypatch.setattr(lc.mw, "col", mock_col)

    lc._add_badge_to_note(target_note.id, 3, str(source_note.id), "Zones")

    updated = target_note.fields[3]
    assert updated.startswith(initial_field_3)
    assert "</div><br>" not in updated
    assert str(source_note.id) in updated
    mock_col.update_note.assert_called_once_with(target_note)






