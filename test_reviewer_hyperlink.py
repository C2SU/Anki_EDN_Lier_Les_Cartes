# -*- coding: utf-8 -*-
import importlib.util
import os
import sys
import types
from html.parser import HTMLParser
from unittest.mock import MagicMock

os.environ["QT_QPA_PLATFORM"] = "offscreen"

_HERE = os.path.dirname(__file__)
_ADDONS_ROOT = os.path.abspath(os.path.join(_HERE, ".."))
if _ADDONS_ROOT not in sys.path:
    sys.path.insert(0, _ADDONS_ROOT)

# Charger reviewer_hyperlink directement sans passer par __init__.py (vérifie l'absence de dépendance Anki/Qt)
_rh_spec = importlib.util.spec_from_file_location(
    "reviewer_hyperlink_standalone", os.path.join(_HERE, "reviewer_hyperlink.py")
)
rh = importlib.util.module_from_spec(_rh_spec)
_rh_spec.loader.exec_module(rh)


class _TagBalanceChecker(HTMLParser):
    VOID_TAGS = frozenset({"br", "hr", "img", "input", "meta", "link", "wbr"})

    def __init__(self):
        super().__init__()
        self.stack = []

    def handle_starttag(self, tag, attrs):
        if tag.lower() not in self.VOID_TAGS:
            self.stack.append(tag.lower())

    def handle_endtag(self, tag):
        t = tag.lower()
        assert self.stack and self.stack[-1] == t, (
            f"Unbalanced end tag </{t}> with stack {self.stack}"
        )
        self.stack.pop()


def _assert_balanced_html(fragment: str) -> None:
    parser = _TagBalanceChecker()
    parser.feed(fragment)
    parser.close()
    assert parser.stack == [], f"Unclosed tags remaining: {parser.stack}"


def _badge(nid: str, text: str) -> str:
    return (
        f'<kbd class="clickable_cards" contenteditable="false" tabindex="0" data-nid="{nid}">'
        f'<span class="edn-nid" style="display:none;font-size:0;line-height:0">{nid}</span>{text}</kbd>'
    )


def test_plain_text_match_field0_and_secondary_fields():
    fields = [
        "Diagnostic de l'embolie pulmonaire aiguë",
        "Signes cliniques : dyspnée brutale et douleur thoracique.",
        "",
    ]
    ok, fidx, err = rh.replace_text_with_hyperlink_in_fields(
        fields, "1700000000001", "embolie pulmonaire", _badge("1700000000001", "embolie pulmonaire")
    )
    assert ok is True
    assert err == ""
    assert fidx == 0
    assert fields[0] == f"Diagnostic de l'{_badge('1700000000001', 'embolie pulmonaire')} aiguë"

    ok2, fidx2, err2 = rh.replace_text_with_hyperlink_in_fields(
        fields, "1700000000002", "dyspnée brutale", _badge("1700000000002", "dyspnée brutale")
    )
    assert ok2 is True
    assert err2 == ""
    assert fidx2 == 1
    assert fields[1] == f"Signes cliniques : {_badge('1700000000002', 'dyspnée brutale')} et douleur thoracique."


def test_html_entities_matching_and_replacement():
    fields = [
        "Voir l&rsquo;insuffisance&nbsp;r&eacute;nale &amp; h&eacute;patique chronique."
    ]
    selected = "insuffisance rénale & hépatique"
    ok, fidx, err = rh.replace_text_with_hyperlink_in_fields(
        fields, "1700000000003", selected, _badge("1700000000003", selected)
    )
    assert ok is True
    assert fidx == 0
    assert err == ""
    assert fields[0] == f"Voir l&rsquo;{_badge('1700000000003', selected)} chronique."


def test_disambiguation_using_prefix_and_suffix():
    fields = [
        "La fièvre isolée nécessite un bilan. Plus tard, une fièvre prolongée oriente vers une endocardite.",
        "Une autre fièvre aiguë est évoquée ailleurs.",
    ]
    selected = "fièvre"
    ok, fidx, err = rh.replace_text_with_hyperlink_in_fields(
        fields,
        "1700000000004",
        selected,
        _badge("1700000000004", selected),
        prefix="Plus tard, une ",
        suffix=" prolongée oriente",
    )
    assert ok is True
    assert fidx == 0
    assert err == ""
    assert fields[0] == (
        "La fièvre isolée nécessite un bilan. Plus tard, une "
        f"{_badge('1700000000004', selected)} prolongée oriente vers une endocardite."
    )
    assert "Une autre fièvre aiguë" in fields[1]


def test_case_insensitive_fallback_when_css_uppercases_text():
    fields = ["Infarctus du myocarde antérieur"]
    ok, fidx, err = rh.replace_text_with_hyperlink_in_fields(
        fields, "1700000000005", "INFARCTUS DU MYOCARDE", _badge("1700000000005", "INFARCTUS DU MYOCARDE")
    )
    assert ok is True
    assert fidx == 0
    assert err == ""
    assert fields[0] == f"{_badge('1700000000005', 'INFARCTUS DU MYOCARDE')} antérieur"


def test_inline_formatting_produces_balanced_html():
    # 1. Balise ouvrante juste avant le début de la sélection, fermée à l'intérieur
    fields1 = ["<b>infarctus</b> du myocarde"]
    ok1, _, err1 = rh.replace_text_with_hyperlink_in_fields(
        fields1, "171", "infarctus du myocarde", _badge("171", "infarctus du myocarde")
    )
    assert ok1 is True and err1 == ""
    _assert_balanced_html(fields1[0])
    assert fields1[0] == _badge("171", "infarctus du myocarde")

    # 2. Sélection commence au milieu d'une balise <b> et déborde après </b>
    fields2 = ["<b>grand infarctus</b> du myocarde"]
    ok2, _, err2 = rh.replace_text_with_hyperlink_in_fields(
        fields2, "172", "infarctus du myocarde", _badge("172", "infarctus du myocarde")
    )
    assert ok2 is True and err2 == ""
    _assert_balanced_html(fields2[0])
    assert fields2[0] == f"<b>grand </b>{_badge('172', 'infarctus du myocarde')}"

    # 3. Sélection commence avant <b> et s'arrête au milieu de <b>...</b>
    fields3 = ["grand <b>infarctus du</b> myocarde"]
    ok3, _, err3 = rh.replace_text_with_hyperlink_in_fields(
        fields3, "173", "grand infarctus", _badge("173", "grand infarctus")
    )
    assert ok3 is True and err3 == ""
    _assert_balanced_html(fields3[0])
    assert fields3[0] == f"{_badge('173', 'grand infarctus')}<b> du</b> myocarde"


def test_cloze_interior_and_full_cloze_preserve_syntax():
    # Intérieur partiel d'un cloze
    fields1 = ["Tableau typique d'{{c1::infarctus du myocarde}} aigu."]
    ok1, _, err1 = rh.replace_text_with_hyperlink_in_fields(
        fields1, "181", "infarctus", _badge("181", "infarctus")
    )
    assert ok1 is True and err1 == ""
    assert fields1[0] == f"Tableau typique d'{{{{c1::{_badge('181', 'infarctus')} du myocarde}}}} aigu."

    # Contenu exact complet d'un cloze avec indice ::hint
    fields2 = ["Traitement par {{c1::aspirine::antiagrégant}} en urgence."]
    ok2, _, err2 = rh.replace_text_with_hyperlink_in_fields(
        fields2, "182", "aspirine", _badge("182", "aspirine")
    )
    assert ok2 is True and err2 == ""
    assert fields2[0] == f"Traitement par {{{{c1::{_badge('182', 'aspirine')}::antiagrégant}}}} en urgence."


def test_rejections_cloze_block_badge_and_missing():
    # 1. Traversée de frontière cloze
    fields_clz = ["Un {{c1::infarctus}} massif"]
    ok_clz, _, err_clz = rh.replace_text_with_hyperlink_in_fields(
        fields_clz, "191", "Un infarctus", _badge("191", "Un infarctus")
    )
    assert ok_clz is False
    assert "trous" in err_clz or "cloze" in err_clz.lower()
    assert fields_clz[0] == "Un {{c1::infarctus}} massif"

    # 2. Traversée de frontière de bloc
    fields_blk = ["<div>Ligne A</div><div>Ligne B</div>"]
    ok_blk, _, err_blk = rh.replace_text_with_hyperlink_in_fields(
        fields_blk, "192", "Ligne A Ligne B", _badge("192", "Ligne A Ligne B")
    )
    assert ok_blk is False
    assert "ligne" in err_blk.lower() or "paragraphe" in err_blk.lower()
    assert fields_blk[0] == "<div>Ligne A</div><div>Ligne B</div>"

    # 3. Sélection à l'intérieur d'un badge existant
    fields_bdg = [f"Voir {_badge('1111111111111', 'lien existant')} pour détails"]
    ok_bdg, _, err_bdg = rh.replace_text_with_hyperlink_in_fields(
        fields_bdg, "193", "existant", _badge("193", "existant")
    )
    assert ok_bdg is False
    assert "lien existant" in err_bdg

    # 4. Texte introuvable
    fields_miss = ["Contenu médical sans rapport"]
    ok_miss, _, err_miss = rh.replace_text_with_hyperlink_in_fields(
        fields_miss, "194", "pneumothorax", _badge("194", "pneumothorax")
    )
    assert ok_miss is False
    assert "localiser" in err_miss.lower()


def test_surrounding_text_next_to_existing_hyperlink_badge():
    existing = _badge("1666776050088", "cardio")
    fields = [
        f"Voir {existing} et consulter aussi pneumologie aiguë rapidement."
    ]
    # Le prefix côté Reviewer a strippé .edn-nid, donc ne contient que "Voir cardio et consulter aussi "
    ok, fidx, err = rh.replace_text_with_hyperlink_in_fields(
        fields,
        "1777777777777",
        "pneumologie aiguë",
        _badge("1777777777777", "pneumologie aiguë"),
        prefix="Voir cardio et consulter aussi ",
        suffix=" rapidement.",
    )
    assert ok is True
    assert fidx == 0
    assert err == ""
    assert existing in fields[0]
    assert _badge("1777777777777", "pneumologie aiguë") in fields[0]
    _assert_balanced_html(fields[0])


def test_extract_reviewer_selection_js_structure():
    js = rh.extract_reviewer_selection_js()
    assert "window.getSelection" in js
    assert "kbd.clickable_cards" in js
    assert ".edn-nid" in js
    assert "#edn-preview-box" in js
    assert ".edn-preview-isolated[data-nid]" in js
    assert "inPreview" in js
    assert "previewNid" in js
    assert "crossBoundary" in js
    assert "JSON.stringify" in js


def _ensure_anki_stubs():
    if "aqt" in sys.modules and getattr(sys.modules["aqt"], "_edn_test_stub", False):
        return sys.modules["aqt"]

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
    return aqt_mod


def test_open_search_dialog_from_menu_routes_to_reviewer(monkeypatch):
    _ensure_anki_stubs()
    import Anki_EDN_Lier_les_cartes.linked_cards as lc

    called = []
    monkeypatch.setattr(lc, "_open_search_dialog_from_reviewer", lambda: called.append("reviewer"))
    monkeypatch.setattr(lc, "handle_editor_button", lambda ed: called.append(("editor", ed)))

    monkeypatch.setattr(lc.mw, "state", "review", raising=False)
    monkeypatch.setattr(lc.mw.app, "activeWindow", lambda: lc.mw, raising=False)
    monkeypatch.setattr(lc.mw.reviewer, "card", MagicMock(), raising=False)
    monkeypatch.setattr(lc.mw.reviewer, "web", MagicMock(), raising=False)

    lc.open_search_dialog_from_menu()
    assert called == ["reviewer"]


_QT_APP = None


def _ensure_qt_app():
    global _QT_APP
    from PyQt6.QtWidgets import QApplication
    _QT_APP = QApplication.instance() or QApplication([])
    return _QT_APP


def test_insert_reviewer_hyperlink_updates_note_and_refreshes_reviewer(monkeypatch):
    _ensure_anki_stubs()
    import Anki_EDN_Lier_les_cartes.linked_cards as lc

    _ensure_qt_app()

    class DummyNote:
        def __init__(self, nid, fields):
            self.id = nid
            self.fields = list(fields)
            self.tags = []

    src_note = DummyNote(1700000000100, ["Présentation d'une dyspnée aiguë fébrile.", ""])
    mock_col = MagicMock()
    mock_col.get_note.return_value = src_note
    monkeypatch.setattr(lc.mw, "col", mock_col, raising=False)
    monkeypatch.setattr(lc.mw, "state", "review", raising=False)

    card_mock = MagicMock()
    card_mock.nid = 1700000000100
    rev_mock = MagicMock()
    rev_mock.card = card_mock
    rev_mock.state = "answer"
    rev_mock.web.evalWithCallback.side_effect = lambda js, cb: cb(120)
    monkeypatch.setattr(lc.mw, "reviewer", rev_mock, raising=False)

    tooltips = []
    monkeypatch.setattr(lc, "tooltip", lambda msg, *a, **kw: tooltips.append(msg))
    mirror_enqueued = []
    monkeypatch.setattr(lc._proposal_queue, "add", lambda fn: mirror_enqueued.append(fn))

    ctx = {
        "note": src_note,
        "card": card_mock,
        "selected_text": "dyspnée aiguë",
        "prefix": "Présentation d'une ",
        "suffix": " fébrile.",
    }
    lc._insert_reviewer_hyperlink(ctx, "1700000000200", mirror_requested=True)

    assert mock_col.update_note.called
    assert 'data-nid="1700000000200"' in src_note.fields[0]
    assert "dyspnée aiguë" in src_note.fields[0]
    assert rev_mock.card.load.called
    assert rev_mock._redraw_current_card.called
    assert len(mirror_enqueued) == 1
    assert any("Hyperlien 'dyspnée aiguë' -> carte 1700000000200" in t for t in tooltips)


def test_linked_cards_dialog_reviewer_mode_single_selection_and_source_note(monkeypatch):
    _ensure_anki_stubs()
    from PyQt6.QtCore import Qt
    from PyQt6.QtWidgets import QTableWidget, QTableWidgetItem
    import Anki_EDN_Lier_les_cartes.linked_cards as lc

    app = _ensure_qt_app()
    assert app is not None
    monkeypatch.setattr(lc, "_is_night_mode", lambda: False)
    monkeypatch.setattr(lc.LinkedCardsDialog, "do_search", lambda self, q="": None)
    monkeypatch.setattr(lc.LinkedCardsDialog, "_init_preview_dlg", lambda self: None)

    note_mock = MagicMock()
    note_mock.id = 1700000000300
    ctx = {"note": note_mock, "card": MagicMock(), "selected_text": "dyspnée", "prefix": "", "suffix": ""}

    called = []
    monkeypatch.setattr(
        lc,
        "_insert_reviewer_hyperlink",
        lambda c, target_nid, mirror_requested=False: called.append((c, target_nid, mirror_requested)),
    )

    import aqt.qt as aqt_qt
    monkeypatch.setattr(aqt_qt.QTimer, "singleShot", lambda _ms, fn: fn())

    dlg = lc.LinkedCardsDialog(None, selected_text="dyspnée", reviewer_context=ctx)
    try:
        assert dlg.editor is None
        assert dlg.inserter is None
        assert dlg._get_source_note() is note_mock
        assert dlg.results_table.selectionMode() == QTableWidget.SelectionMode.SingleSelection

        dlg.results_table.setRowCount(1)
        item_recto = QTableWidgetItem("Asthme aigu grave")
        item_recto.setData(Qt.ItemDataRole.UserRole, {"nid": "1700000000400", "recto": "Asthme aigu grave"})
        dlg.results_table.setItem(0, dlg.COL_RECTO, item_recto)
        dlg.results_table.selectRow(0)
        dlg.mirror_cb.setChecked(False)
        dlg.insert_selected()

        assert called == [(ctx, "1700000000400", False)]
    finally:
        dlg.close()


def test_open_search_dialog_from_reviewer_in_preview_routes_to_previewed_note(monkeypatch):
    _ensure_anki_stubs()
    import json
    import Anki_EDN_Lier_les_cartes.linked_cards as lc

    class DummyNote:
        def __init__(self, nid, fields):
            self.id = nid
            self.fields = list(fields)
            self.tags = []

    main_note = DummyNote(1641570394187, ["Traitement préventif de la lithiase urinaire", ""])
    preview_note = DummyNote(1641569914601, ["Traitement préventif cystinique", "Méthionine et hydratation 3-4 L/j"])

    mock_col = MagicMock()
    mock_col.get_note.side_effect = lambda nid: preview_note if int(nid) == 1641569914601 else main_note
    monkeypatch.setattr(lc.mw, "col", mock_col, raising=False)
    monkeypatch.setattr(lc.mw, "state", "review", raising=False)

    card_mock = MagicMock()
    card_mock.nid = 1641570394187
    rev_mock = MagicMock()
    rev_mock.card = card_mock
    payload = {
        "text": "Méthionine",
        "prefix": "",
        "suffix": " et hydratation",
        "insideBadge": False,
        "inPreview": True,
        "previewNid": "1641569914601",
        "crossBoundary": False,
    }
    rev_mock.web.evalWithCallback.side_effect = lambda js, cb: cb(json.dumps(payload))
    monkeypatch.setattr(lc.mw, "reviewer", rev_mock, raising=False)

    opened = []
    monkeypatch.setattr(
        lc,
        "open_search_dialog_for_reviewer",
        lambda note, card, text, prefix="", suffix="", in_preview=False, preview_nid="": opened.append(
            (note, card, text, prefix, suffix, in_preview, preview_nid)
        ),
    )

    lc._open_search_dialog_from_reviewer()
    assert len(opened) == 1
    assert opened[0][0] is preview_note
    assert opened[0][1] is None
    assert opened[0][2] == "Méthionine"
    assert opened[0][5] is True
    assert opened[0][6] == "1641569914601"


def test_open_search_dialog_from_reviewer_rejects_cross_boundary_and_missing_preview_nid(monkeypatch):
    _ensure_anki_stubs()
    import json
    import Anki_EDN_Lier_les_cartes.linked_cards as lc

    monkeypatch.setattr(lc.mw, "state", "review", raising=False)
    rev_mock = MagicMock()
    rev_mock.card = MagicMock()
    monkeypatch.setattr(lc.mw, "reviewer", rev_mock, raising=False)

    opened = []
    monkeypatch.setattr(lc, "open_search_dialog_for_reviewer", lambda *a, **kw: opened.append(a))

    tooltips = []
    monkeypatch.setattr(lc, "tooltip", lambda msg, *a, **kw: tooltips.append(msg))

    # 1. Cross-boundary selection
    rev_mock.web.evalWithCallback.side_effect = lambda js, cb: cb(
        json.dumps({"text": "", "prefix": "", "suffix": "", "insideBadge": False, "inPreview": True, "previewNid": "", "crossBoundary": True})
    )
    lc._open_search_dialog_from_reviewer()
    assert opened == []
    assert any("frontière" in t.lower() for t in tooltips)

    # 2. Preview selection with empty previewNid
    tooltips.clear()
    rev_mock.web.evalWithCallback.side_effect = lambda js, cb: cb(
        json.dumps({"text": "Méthionine", "prefix": "", "suffix": "", "insideBadge": False, "inPreview": True, "previewNid": "", "crossBoundary": False})
    )
    lc._open_search_dialog_from_reviewer()
    assert opened == []
    assert any("identifier" in t.lower() for t in tooltips)


def test_insert_reviewer_hyperlink_in_preview_updates_preview_note_and_clears_cache(monkeypatch):
    _ensure_anki_stubs()
    import Anki_EDN_Lier_les_cartes.linked_cards as lc

    _ensure_qt_app()

    class DummyNote:
        def __init__(self, nid, fields):
            self.id = nid
            self.fields = list(fields)
            self.tags = []

    preview_note = DummyNote(1641569914601, ["Traitement préventif cystinique", "Méthionine et hydratation 3-4 L/j"])
    mock_col = MagicMock()
    mock_col.get_note.return_value = preview_note
    monkeypatch.setattr(lc.mw, "col", mock_col, raising=False)
    monkeypatch.setattr(lc.mw, "state", "review", raising=False)

    main_card_mock = MagicMock()
    main_card_mock.nid = 1641570394187
    rev_mock = MagicMock()
    rev_mock.card = main_card_mock
    rev_mock.state = "answer"
    rev_mock.web.evalWithCallback.side_effect = lambda js, cb: cb(120)
    monkeypatch.setattr(lc.mw, "reviewer", rev_mock, raising=False)

    lc._HOVER_PREVIEW_CACHE["1641569914601"] = ((1, 1), "<div>cached</div>", "")

    tooltips = []
    monkeypatch.setattr(lc, "tooltip", lambda msg, *a, **kw: tooltips.append(msg))
    mirror_enqueued = []
    monkeypatch.setattr(lc._proposal_queue, "add", lambda fn: mirror_enqueued.append(fn))

    ctx = {
        "note": preview_note,
        "card": None,
        "selected_text": "Méthionine",
        "prefix": "",
        "suffix": " et hydratation",
        "in_preview": True,
        "preview_nid": "1641569914601",
    }
    lc._insert_reviewer_hyperlink(ctx, "1700000000999", mirror_requested=True)

    assert mock_col.update_note.called
    assert 'data-nid="1700000000999"' in preview_note.fields[1]
    assert "Méthionine" in preview_note.fields[1]
    assert "1641569914601" not in lc._HOVER_PREVIEW_CACHE
    assert not main_card_mock.load.called
    assert not rev_mock._redraw_current_card.called
    assert len(mirror_enqueued) == 1
    assert any("carte en aperçu 1641569914601" in t for t in tooltips)


def test_linked_cards_dialog_preview_mode_title_and_source_note(monkeypatch):
    _ensure_anki_stubs()
    import Anki_EDN_Lier_les_cartes.linked_cards as lc

    _ensure_qt_app()
    monkeypatch.setattr(lc, "_is_night_mode", lambda: False)
    monkeypatch.setattr(lc.LinkedCardsDialog, "do_search", lambda self, q="": None)
    monkeypatch.setattr(lc.LinkedCardsDialog, "_init_preview_dlg", lambda self: None)

    preview_note = MagicMock()
    preview_note.id = 1641569914601
    ctx = {
        "note": preview_note,
        "card": None,
        "selected_text": "Méthionine",
        "prefix": "",
        "suffix": "",
        "in_preview": True,
        "preview_nid": "1641569914601",
    }
    dlg = lc.LinkedCardsDialog(None, selected_text="Méthionine", reviewer_context=ctx)
    try:
        assert dlg.windowTitle() == "Lier les cartes (Aperçu)"
        assert dlg._get_source_note() is preview_note
    finally:
        dlg.close()


def test_link_card_from_gui_preview_uses_editor_hyperlink_mode(monkeypatch):
    _ensure_anki_stubs()
    import Anki_EDN_Lier_les_cartes.linked_cards as lc
    import aqt.qt as aqt_qt

    _ensure_qt_app()
    monkeypatch.setattr(lc, "_is_night_mode", lambda: False)
    monkeypatch.setattr(lc.LinkedCardsDialog, "do_search", lambda self, q="": None)
    monkeypatch.setattr(lc.LinkedCardsDialog, "_init_preview_dlg", lambda self: None)
    monkeypatch.setattr(lc, "_get_recto_for_nid", lambda nid: "Facteurs de risque cardiovasculaire")
    monkeypatch.setattr(aqt_qt.QTimer, "singleShot", lambda _ms, fn: fn())

    note_mock = MagicMock()
    note_mock.id = 1641650442587
    editor_mock = MagicMock()
    editor_mock.parentWindow = None
    editor_mock.note = note_mock
    editor_mock.currentField = 1
    editor_mock.web = MagicMock()

    dlg = lc.LinkedCardsDialog(editor_mock, selected_text="FdRCV")
    dlg.target_fidx = 1
    dlg._preview_web = object()
    monkeypatch.setattr(lc, "_active_dialog", dlg)

    hl_calls = []
    link_calls = []
    monkeypatch.setattr(
        dlg.inserter,
        "insert_link_with_text",
        lambda nid, text, mirror_requested=False, target_fidx=None, is_first_line=False: hl_calls.append(
            (nid, text, mirror_requested, target_fidx)
        ),
    )
    monkeypatch.setattr(
        dlg.inserter,
        "insert_link",
        lambda *args, **kwargs: link_calls.append((args, kwargs)),
    )

    try:
        lc.link_card_to_active_editor("1624711331029", webview=dlg._preview_web)
        expected_mirror = bool(dlg.mirror_cb.isChecked())
        assert hl_calls == [("1624711331029", "FdRCV", expected_mirror, 1)]
        assert link_calls == []
        assert not editor_mock.web.evalWithCallback.called
    finally:
        dlg.close()


def test_link_card_from_gui_preview_uses_reviewer_hyperlink_mode(monkeypatch):
    _ensure_anki_stubs()
    import Anki_EDN_Lier_les_cartes.linked_cards as lc
    import Anki_EDN_Lier_les_cartes.editor_assistant as ea
    import aqt.qt as aqt_qt

    _ensure_qt_app()
    monkeypatch.setattr(lc, "_is_night_mode", lambda: False)
    monkeypatch.setattr(lc.LinkedCardsDialog, "do_search", lambda self, q="": None)
    monkeypatch.setattr(lc.LinkedCardsDialog, "_init_preview_dlg", lambda self: None)
    monkeypatch.setattr(lc, "_get_recto_for_nid", lambda nid: "Cystinurie")
    monkeypatch.setattr(ea, "get_active_editor", lambda wv=None: None)
    monkeypatch.setattr(aqt_qt.QTimer, "singleShot", lambda _ms, fn: fn())

    preview_note = MagicMock()
    preview_note.id = 1641569914601
    ctx = {
        "note": preview_note,
        "card": None,
        "selected_text": "Méthionine",
        "prefix": "",
        "suffix": "",
        "in_preview": True,
        "preview_nid": "1641569914601",
    }

    called = []
    monkeypatch.setattr(
        lc,
        "_insert_reviewer_hyperlink",
        lambda c, target_nid, mirror_requested=False: called.append((c, target_nid, mirror_requested)),
    )

    dlg = lc.LinkedCardsDialog(None, selected_text="Méthionine", reviewer_context=ctx)
    dlg._preview_web = object()
    monkeypatch.setattr(lc, "_active_dialog", dlg)

    try:
        assert lc._can_link_from_preview(dlg._preview_web) is True
        lc.link_card_to_active_editor("1700000000999", webview=dlg._preview_web)
        expected_mirror = bool(dlg.mirror_cb.isChecked())
        assert called == [(ctx, "1700000000999", expected_mirror)]
    finally:
        dlg.close()


def test_link_card_from_gui_preview_blocks_self_link(monkeypatch):
    _ensure_anki_stubs()
    import Anki_EDN_Lier_les_cartes.linked_cards as lc

    _ensure_qt_app()
    monkeypatch.setattr(lc, "_is_night_mode", lambda: False)
    monkeypatch.setattr(lc.LinkedCardsDialog, "do_search", lambda self, q="": None)
    monkeypatch.setattr(lc.LinkedCardsDialog, "_init_preview_dlg", lambda self: None)

    tooltips = []
    monkeypatch.setattr(lc, "tooltip", lambda msg, *args, **kwargs: tooltips.append(msg))

    note_mock = MagicMock()
    note_mock.id = 1641650442587
    editor_mock = MagicMock()
    editor_mock.parentWindow = None
    editor_mock.note = note_mock
    editor_mock.currentField = 1

    dlg = lc.LinkedCardsDialog(editor_mock, selected_text="FdRCV")
    dlg._preview_web = object()
    monkeypatch.setattr(lc, "_active_dialog", dlg)

    hl_calls = []
    monkeypatch.setattr(
        dlg.inserter,
        "insert_link_with_text",
        lambda *args, **kwargs: hl_calls.append(args),
    )

    try:
        lc.link_card_to_active_editor("1641650442587", webview=dlg._preview_web)
        assert hl_calls == []
        assert any("elle-même" in t for t in tooltips)
    finally:
        dlg.close()


def test_is_gui_preview_webview_ignores_other_webviews(monkeypatch):
    _ensure_anki_stubs()
    import Anki_EDN_Lier_les_cartes.linked_cards as lc

    _ensure_qt_app()
    monkeypatch.setattr(lc, "_is_night_mode", lambda: False)
    monkeypatch.setattr(lc.LinkedCardsDialog, "do_search", lambda self, q="": None)
    monkeypatch.setattr(lc.LinkedCardsDialog, "_init_preview_dlg", lambda self: None)

    editor_mock = MagicMock()
    editor_mock.parentWindow = None
    dlg = lc.LinkedCardsDialog(editor_mock, selected_text="FdRCV")
    dlg._preview_web = object()
    monkeypatch.setattr(lc, "_active_dialog", dlg)

    try:
        assert lc._is_gui_preview_webview(object()) is False
        assert lc._is_gui_preview_webview(dlg._preview_web) is True
        assert lc._is_gui_preview_webview(None, source="gui_preview") is True
    finally:
        dlg.close()


def test_reviewer_context_menu_with_selection_proposes_hyperlink(monkeypatch):
    _ensure_anki_stubs()
    _ensure_qt_app()
    from PyQt6 import QtWidgets
    import Anki_EDN_Lier_les_cartes.linked_cards as lc

    webview = MagicMock()
    webview.selectedText.return_value = "Insuffisance cardiaque"
    webview.window.return_value = MagicMock()

    monkeypatch.setattr(lc, "_last_right_clicked_nid", None)
    monkeypatch.setattr(lc, "_last_right_clicked_default_text", "")
    monkeypatch.setattr(lc, "_last_right_clicked_source", None)
    monkeypatch.setattr(lc, "_right_clicked_on_preview_page", False)

    monkeypatch.setattr(lc.mw, "state", "review", raising=False)
    monkeypatch.setattr(lc.mw.reviewer, "card", MagicMock(), raising=False)
    monkeypatch.setattr(lc.mw.reviewer, "web", webview, raising=False)

    hyperlink_calls = []
    tag_calls = []
    monkeypatch.setattr(lc, "_open_search_dialog_from_reviewer", lambda: hyperlink_calls.append(True))
    monkeypatch.setattr(lc, "_open_quick_tag_from_reviewer", lambda: tag_calls.append(True))

    menu = QtWidgets.QMenu()
    lc.on_webview_will_show_context_menu(webview, menu)

    labels = [a.text() for a in menu.actions() if not a.isSeparator()]
    assert "Lier une carte en hyperlien" in labels
    assert "Ajouter un tag" not in labels

    target_action = next(a for a in menu.actions() if a.text() == "Lier une carte en hyperlien")
    target_action.trigger()
    assert hyperlink_calls == [True]
    assert tag_calls == []


def test_reviewer_context_menu_without_selection_proposes_add_tag(monkeypatch):
    _ensure_anki_stubs()
    _ensure_qt_app()
    from PyQt6 import QtWidgets
    import Anki_EDN_Lier_les_cartes.linked_cards as lc

    webview = MagicMock()
    webview.selectedText.return_value = "   "
    webview.window.return_value = MagicMock()

    monkeypatch.setattr(lc, "_last_right_clicked_nid", None)
    monkeypatch.setattr(lc, "_last_right_clicked_default_text", "")
    monkeypatch.setattr(lc, "_last_right_clicked_source", None)
    monkeypatch.setattr(lc, "_right_clicked_on_preview_page", False)

    monkeypatch.setattr(lc.mw, "state", "review", raising=False)
    monkeypatch.setattr(lc.mw.reviewer, "card", MagicMock(), raising=False)
    monkeypatch.setattr(lc.mw.reviewer, "web", webview, raising=False)

    hyperlink_calls = []
    tag_calls = []
    monkeypatch.setattr(lc, "_open_search_dialog_from_reviewer", lambda: hyperlink_calls.append(True))
    monkeypatch.setattr(lc, "_open_quick_tag_from_reviewer", lambda: tag_calls.append(True))

    menu = QtWidgets.QMenu()
    lc.on_webview_will_show_context_menu(webview, menu)

    labels = [a.text() for a in menu.actions() if not a.isSeparator()]
    assert "Ajouter un tag" in labels
    assert "Lier une carte en hyperlien" not in labels

    target_action = next(a for a in menu.actions() if a.text() == "Ajouter un tag")
    target_action.trigger()
    assert tag_calls == [True]
    assert hyperlink_calls == []


def test_reviewer_context_menu_ignores_non_reviewer_webview(monkeypatch):
    _ensure_anki_stubs()
    _ensure_qt_app()
    from PyQt6 import QtWidgets
    import Anki_EDN_Lier_les_cartes.linked_cards as lc

    other_webview = MagicMock()
    other_webview.selectedText.return_value = "Texte"
    other_webview.window.return_value = MagicMock()

    monkeypatch.setattr(lc, "_last_right_clicked_nid", None)
    monkeypatch.setattr(lc, "_last_right_clicked_default_text", "")
    monkeypatch.setattr(lc, "_last_right_clicked_source", None)
    monkeypatch.setattr(lc, "_right_clicked_on_preview_page", False)

    monkeypatch.setattr(lc.mw, "state", "review", raising=False)
    monkeypatch.setattr(lc.mw.reviewer, "card", MagicMock(), raising=False)
    monkeypatch.setattr(lc.mw.reviewer, "web", MagicMock(), raising=False)

    menu = QtWidgets.QMenu()
    lc.on_webview_will_show_context_menu(other_webview, menu)
    assert menu.actions() == []


def test_reviewer_context_menu_on_badge_keeps_badge_actions_without_add_tag(monkeypatch):
    _ensure_anki_stubs()
    _ensure_qt_app()
    from PyQt6 import QtWidgets
    import Anki_EDN_Lier_les_cartes.linked_cards as lc

    webview = MagicMock()
    webview.selectedText.return_value = ""
    webview.window.return_value = MagicMock()

    monkeypatch.setattr(lc, "_last_right_clicked_nid", "1700000000123")
    monkeypatch.setattr(lc, "_last_right_clicked_default_text", "")
    monkeypatch.setattr(lc, "_last_right_clicked_source", None)
    monkeypatch.setattr(lc, "_right_clicked_on_preview_page", False)

    monkeypatch.setattr(lc.mw, "state", "review", raising=False)
    monkeypatch.setattr(lc.mw.reviewer, "card", MagicMock(), raising=False)
    monkeypatch.setattr(lc.mw.reviewer, "web", webview, raising=False)

    menu = QtWidgets.QMenu()
    lc.on_webview_will_show_context_menu(webview, menu)

    labels = [a.text() for a in menu.actions() if not a.isSeparator()]
    assert "Ouvrir dans l'explorateur" in labels
    assert "Ajouter un tag" not in labels
    assert "Lier une carte en hyperlien" not in labels
