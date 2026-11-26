"""
edn_editor_compat.py — Fonctions d'aide unifiées pour la compatibilité
entre l'ancien éditeur Anki (aqt.editor.Editor) et le nouvel éditeur Svelte (aqt.editor.NewEditor).
"""

from typing import Any, Callable, Optional
import time
import aqt
from aqt import mw

try:
    from aqt.qt import QTimer, sip
except Exception:
    QTimer = None
    sip = None


def _profiler_log(category: str, message: str, elapsed_ms: Optional[float] = None, caller: Optional[str] = None):
    try:
        import sys
        profiler = sys.modules.get("00_EDN_Debug_Profiler")
        if profiler and hasattr(profiler, "log"):
            profiler.log(category, message, elapsed_ms=elapsed_ms, caller=caller or "edn_editor_compat")
            return
    except Exception:
        pass
    try:
        from .logger import log
        ms_str = f" | took {elapsed_ms:.2f}ms" if elapsed_ms is not None else ""
        c_str = f" [{caller}]" if caller else ""
        log(f"[{category}]{c_str} {message}{ms_str}")
    except Exception:
        pass


def get_editor_note(editor: Any) -> Optional[Any]:
    """
    Extrait de manière sécurisée la note courante de l'éditeur.
    Compatible avec Editor (editor.note direct) et NewEditor (Svelte, via editor.nid).
    """
    if not editor:
        return None
    note = getattr(editor, "note", None)
    if note is not None:
        return note
    nid = getattr(editor, "nid", None)
    if nid:
        col = None
        if "mw" in globals() and hasattr(mw, "col") and mw.col:
            col = mw.col
        elif getattr(editor, "mw", None) and hasattr(editor.mw, "col") and editor.mw.col:
            col = editor.mw.col
        elif getattr(aqt, "mw", None) and hasattr(aqt.mw, "col") and aqt.mw.col:
            col = aqt.mw.col
        if col:
            try:
                return col.get_note(int(nid))
            except Exception:
                return None
    return None


def _is_webview_alive(wv: Any) -> bool:
    """Retourne True si le QWebEngineView existe et n'a pas été détruit côté C++."""
    if not wv:
        return False
    if sip:
        try:
            if sip.isdeleted(wv):
                return False
        except Exception:
            return False
    return True


def _drain_inflight_js_saves(wv: Any, on_drained: Callable[[], None], attempts_left: int = 20) -> None:
    """Attend la fin des requêtes fetch Svelte en vol (decodeIriPaths / updateNotes) avant de poursuivre."""
    if not _is_webview_alive(wv) or not hasattr(wv, "evalWithCallback"):
        on_drained()
        return

    def _on_count(res):
        in_flight = 0
        if isinstance(res, dict):
            in_flight = int(res.get("inFlight", 0) or 0)
        elif isinstance(res, (int, float)):
            in_flight = int(res)
        if in_flight > 0 and attempts_left > 0 and QTimer:
            QTimer.singleShot(15, lambda: _drain_inflight_js_saves(wv, on_drained, attempts_left - 1))
        else:
            on_drained()

    try:
        wv.evalWithCallback(
            "(function(){try{return {inFlight: (window._ednInFlightSavePromises ? window._ednInFlightSavePromises.size : 0)};}catch(e){return {inFlight:0};}})();",
            _on_count,
        )
    except Exception:
        on_drained()


def _lock_stale_update_notes_in_web(wv: Any, on_locked: Callable[[], None]) -> None:
    """Verrouille window._ednBlockUpdateNotes dans Blink avant une écriture SQLite Python."""
    if not _is_webview_alive(wv) or not hasattr(wv, "evalWithCallback"):
        on_locked()
        return
    js = (
        "(function(){"
        "try{"
        "window._ednBlockUpdateNotes=true;"
        "if(window._ednPreSaveLockTimer)clearTimeout(window._ednPreSaveLockTimer);"
        "window._ednPreSaveLockTimer=setTimeout(function(){window._ednBlockUpdateNotes=false;},2500);"
        "}catch(e){}"
        "return true;"
        "})();"
    )
    try:
        wv.evalWithCallback(js, lambda _res: on_locked())
    except Exception:
        on_locked()


def editor_save_now(editor: Any, callback: Optional[Callable[[], None]] = None, keep_focus: bool = True) -> None:
    """
    Sauvegarde la note courante dans l'éditeur de manière asynchrone et appelle le callback.
    Supporte 'call_after_note_saved' (Svelte / Anki moderne) et 'saveNow' (Legacy),
    tout en empêchant un focusout tardif (decodeIriPaths -> updateNotes stale) d'écraser SQLite.
    """
    caller = "edn_editor_compat:editor_save_now"
    nid = getattr(editor, "nid", None) or getattr(getattr(editor, "note", None), "id", "none")
    if not editor:
        _profiler_log("EDITOR:SAVE_NOW", f"editor is None (nid={nid})", caller=caller)
        if callback:
            if QTimer:
                QTimer.singleShot(0, callback)
            else:
                callback()
        return

    should_lock_after_save = bool(getattr(editor, "_edn_lock_update_after_save", False))
    try:
        setattr(editor, "_edn_lock_update_after_save", False)
    except Exception:
        pass

    wv = getattr(editor, "web", None)
    if not _is_webview_alive(wv):
        _profiler_log("EDITOR:SAVE_NOW", f"webview missing/deleted (nid={nid}) -> executing callback directly", caller=caller)
        if callback:
            if QTimer:
                QTimer.singleShot(0, callback)
            else:
                callback()
        return

    def _run_callback():
        _profiler_log("EDITOR:SAVE_NOW", f"callback triggering for nid={nid}", caller=caller)
        if callback:
            try:
                callback()
            except Exception as e:
                _profiler_log("EDITOR:SAVE_NOW", f"callback error for nid={nid}: {e}", caller=caller)
                print(f"[edn_editor_compat] callback error: {e}")

    def _safe_cb():
        if should_lock_after_save and _is_webview_alive(wv):
            try:
                editor._edn_reloading_until = time.time() + 1.5
            except Exception:
                pass
            _drain_inflight_js_saves(
                wv,
                lambda: _lock_stale_update_notes_in_web(wv, _run_callback),
            )
            return
        _run_callback()

    def _dispatch_editor_save():
        # Préférer call_after_note_saved si présent
        if hasattr(editor, "call_after_note_saved") and callable(getattr(editor, "call_after_note_saved")):
            _profiler_log("EDITOR:SAVE_NOW", f"dispatching via editor.call_after_note_saved(keepFocus={keep_focus}, nid={nid})", caller=caller)
            try:
                editor.call_after_note_saved(_safe_cb, keep_focus)
                return
            except TypeError:
                try:
                    editor.call_after_note_saved(_safe_cb)
                    return
                except Exception as e:
                    _profiler_log("EDITOR:SAVE_NOW", f"call_after_note_saved exception: {e}", caller=caller)
            except Exception as e:
                _profiler_log("EDITOR:SAVE_NOW", f"call_after_note_saved exception: {e}", caller=caller)

        # Fallback saveNow
        if hasattr(editor, "saveNow") and callable(getattr(editor, "saveNow")):
            _profiler_log("EDITOR:SAVE_NOW", f"dispatching via editor.saveNow(keepFocus={keep_focus}, nid={nid})", caller=caller)
            try:
                editor.saveNow(_safe_cb, keep_focus)
                return
            except TypeError:
                try:
                    editor.saveNow(_safe_cb)
                    return
                except Exception as e:
                    _profiler_log("EDITOR:SAVE_NOW", f"saveNow exception: {e}", caller=caller)
            except Exception as e:
                _profiler_log("EDITOR:SAVE_NOW", f"saveNow exception: {e}", caller=caller)

        # Si aucun mécanisme n'est disponible
        _profiler_log("EDITOR:SAVE_NOW", f"no save mechanism found on editor (nid={nid}) -> singleShot callback", caller=caller)
        if callback:
            if QTimer:
                QTimer.singleShot(0, _safe_cb)
            else:
                _safe_cb()

    def _on_preflight(preflight_res):
        if isinstance(preflight_res, dict) and int(preflight_res.get("inFlightCount", 0) or 0) > 0:
            _profiler_log(
                "EDITOR:SAVE_NOW",
                f"draining in-flight Svelte save requests (recentTyping={preflight_res.get('recentTyping')}, inFlight={preflight_res.get('inFlightCount')}, sinceFocusout={preflight_res.get('sinceFocusout')})",
                caller=caller,
            )
            _drain_inflight_js_saves(wv, _dispatch_editor_save)
        else:
            _dispatch_editor_save()

    if hasattr(wv, "evalWithCallback"):
        try:
            wv.evalWithCallback(
                "(function(){try{if(typeof window._ednPrepareForPythonSave==='function')return window._ednPrepareForPythonSave();return {unsupported:true};}catch(e){return {error:String(e)};}})();",
                _on_preflight,
            )
            return
        except Exception as e:
            _profiler_log("EDITOR:SAVE_NOW", f"preflight evalWithCallback error: {e}", caller=caller)

    _dispatch_editor_save()


def editor_reload_note(editor: Any, keep_focus: bool = True, note: Any = None, target_fidx: Any = None) -> None:
    """
    Recharge la note courante dans l'editeur.
    Compatible Svelte (reload_note / reloadNote JS / setFields) et Legacy (loadNoteKeepingFocus / loadNote).
    """
    caller = "edn_editor_compat:editor_reload_note"
    if not editor:
        _profiler_log("EDITOR:RELOAD", "editor is None -> aborted", caller=caller)
        return

    nid = getattr(editor, "nid", None)
    if not nid and hasattr(editor, "note") and getattr(editor.note, "id", None):
        nid = editor.note.id
    if not nid and note and getattr(note, "id", None):
        nid = note.id

    cur_fld = getattr(editor, "currentField", None)
    last_fld = getattr(editor, "last_field_index", None)
    _profiler_log("EDITOR:RELOAD", f"START reload_note: nid={nid}, currentField={cur_fld}, last_field={last_fld}, target_fidx={target_fidx}, keep_focus={keep_focus}", caller=caller)

    # Recuperer la note fraiche
    fresh_note = note
    try:
        col = None
        if getattr(editor, "mw", None) and getattr(editor.mw, "col", None):
            col = editor.mw.col
        elif "mw" in globals() and hasattr(mw, "col") and mw.col:
            col = mw.col
        if not fresh_note and nid and col:
            fresh_note = col.get_note(int(nid))
        elif fresh_note and col and getattr(fresh_note, "id", 0) != 0:
            try:
                db_note = col.get_note(int(fresh_note.id))
                if db_note:
                    fresh_note = db_note
            except Exception:
                pass

        if fresh_note:
            f_preview = [f[:30] for f in fresh_note.fields]
            _profiler_log("EDITOR:RELOAD", f"fresh_note loaded: id={fresh_note.id}, num_fields={len(fresh_note.fields)}, previews={f_preview}", caller=caller)
            if hasattr(editor, "_note_compat_cache"):
                editor._note_compat_cache = fresh_note
            note_prop = getattr(type(editor), "note", None)
            is_property = isinstance(note_prop, property)
            if hasattr(editor, "note") and not is_property:
                editor.note = fresh_note
            elif hasattr(editor, "note"):
                try:
                    editor.note = fresh_note
                except Exception as e:
                    _profiler_log("EDITOR:RELOAD", f"could not assign editor.note property: {e}", caller=caller)
            # Invalidation immediate du cache memoire card._note
            ed_card = getattr(editor, "card", None)
            if ed_card:
                try:
                    ed_card._note = None
                except Exception:
                    pass
            rev_card = getattr(getattr(mw, "reviewer", None), "card", None)
            if rev_card and getattr(rev_card, "nid", None) == getattr(fresh_note, "id", None):
                try:
                    rev_card._note = None
                except Exception:
                    pass
    except Exception as e:
        _profiler_log("EDITOR:RELOAD", f"Error updating fresh note in memory: {e}", caller=caller)

    # Rechargement Svelte (NewEditor) via Webview avec synchronisation des stores et protection anti-ecrasement
    if hasattr(editor, "web") and editor.web:
        _profiler_log("EDITOR:RELOAD", "evaluating reload in webview with store sync and guard bypass", caller=caller)

        field_names = []
        escaped_vals = []
        pairs = []
        if fresh_note and hasattr(fresh_note, "fields"):
            field_vals = list(fresh_note.fields)
            try:
                nt = fresh_note.note_type() if callable(getattr(fresh_note, "note_type", None)) else None
                if nt and 'flds' in nt:
                    field_names = [f['name'] for f in nt['flds']]
            except Exception:
                pass

            col_media = getattr(getattr(editor, "mw", mw), "col", None)
            media = getattr(col_media, "media", None) if col_media else None
            norm_names = []
            for idx, val in enumerate(field_vals):
                name = field_names[idx] if idx < len(field_names) else f"Field {idx}"
                escaped_val = media.escape_media_filenames(val) if (media and hasattr(media, "escape_media_filenames")) else val
                norm_names.append(name)
                escaped_vals.append(escaped_val)
                pairs.append([name, escaped_val])
            field_names = norm_names

        target_idx = -1
        if target_fidx is not None and isinstance(target_fidx, int) and target_fidx >= 0:
            target_idx = target_fidx
        elif cur_fld is not None and isinstance(cur_fld, int) and cur_fld >= 0:
            target_idx = cur_fld
        elif last_fld is not None and isinstance(last_fld, int) and last_fld >= 0:
            target_idx = last_fld

        is_existing_note = bool(fresh_note and getattr(fresh_note, "id", None) and int(fresh_note.id) != 0)

        import json
        names_js = json.dumps(field_names)
        vals_js = json.dumps(escaped_vals)
        pairs_js = json.dumps(pairs)
        target_idx_js = str(target_idx)
        keep_focus_js = "true" if keep_focus else "false"
        is_existing_js = "true" if is_existing_note else "false"

        def _after_js_reload(res):
            _profiler_log("EDITOR:RELOAD", f"JS reload callback response: {res!r}", caller=caller)
            if isinstance(res, dict) and (res.get("ran") or res.get("setFields")):
                _profiler_log("EDITOR:RELOAD", f"SUCCESS via JS (setFields={res.get('setFields')}, ran={res.get('ran')})", caller=caller)
                return
            _profiler_log("EDITOR:RELOAD", f"JS reload incomplete -> falling back to Python reload: {res!r}", caller=caller)
            _do_python_reload(editor, keep_focus, cur_fld, last_fld, caller)

        try:
            editor._edn_reloading_until = max(float(getattr(editor, "_edn_reloading_until", 0.0) or 0.0), time.time() + 1.2)
        except Exception:
            pass

        js_code = f"""(function() {{
            var result = {{ ran: false, setFields: false, error: null }};
            try {{
                if (window._ednPreSaveLockTimer) {{
                    clearTimeout(window._ednPreSaveLockTimer);
                    window._ednPreSaveLockTimer = null;
                }}
                window._ednBlockUpdateNotes = true;
                window._ednForceReload = true;
                window._ednProgrammaticReloadActive = true;
                window._ednReloadInProgress = true;

                var fldNames = {names_js};
                var fldVals = {vals_js};
                var fldPairs = {pairs_js};
                var targetIdx = {target_idx_js};
                var keepFocus = {keep_focus_js};
                var isExisting = {is_existing_js};
                window._ednProgrammaticReloadTargetIdx = (keepFocus && targetIdx >= 0) ? targetIdx : -1;

                // 0. S'assurer qu'aucun <anki-editable> n'est désabonné de son store Svelte avant setFields
                try {{
                    var _editablesToBlur = (typeof window._ednQueryAllRoots === 'function')
                        ? window._ednQueryAllRoots('anki-editable, [contenteditable="true"]')
                        : Array.from(document.querySelectorAll('anki-editable, [contenteditable="true"]'));
                    for (var _bi = 0; _bi < _editablesToBlur.length; _bi++) {{
                        try {{
                            var _el = _editablesToBlur[_bi];
                            if (_el && typeof _el.blur === 'function') {{
                                _el.blur();
                            }}
                        }} catch(_be) {{}}
                    }}
                    if (document.activeElement && (document.activeElement.tagName === 'ANKI-EDITABLE' || document.activeElement.isContentEditable)) {{
                        document.activeElement.blur();
                    }}
                }} catch(_eBlur) {{}}

                // 1. Mise a jour immediate des stores Svelte et ProseMirror
                // Anki 25.09+ attend (fldNames, fldVals) [arity 2], Anki 24.x attend (fldPairs) [arity 1].
                if (typeof globalThis.setFields === 'function' && Array.isArray(fldVals) && fldVals.length > 0) {{
                    try {{
                        var sfArity = (typeof globalThis._ednSetFieldsArity === 'number')
                            ? globalThis._ednSetFieldsArity
                            : globalThis.setFields.length;
                        if (sfArity === 1) {{
                            globalThis.setFields(fldPairs);
                        }} else {{
                            globalThis.setFields(fldNames, fldVals);
                        }}
                        if (typeof globalThis.triggerChanges === 'function') {{
                            try {{ globalThis.triggerChanges(); }} catch(_eTc) {{}}
                        }}
                        result.setFields = true;
                    }} catch(e) {{
                        result.error = 'setFields error: ' + String(e);
                    }}
                }}

                // 2. Pour les notes existantes (dans SQLite), declencher le rechargement Svelte natif s'il existe.
                var reloadPromise = null;
                if (isExisting) {{
                    var hasRealReload = (typeof globalThis._ednHasRealReloadNote === 'boolean')
                        ? globalThis._ednHasRealReloadNote
                        : (typeof globalThis.reloadNote === 'function' || typeof window.reloadNote === 'function');
                    var reloadFn = hasRealReload
                        ? ((typeof globalThis._ednRealReloadNote === 'function')
                            ? globalThis._ednRealReloadNote
                            : ((typeof globalThis.reloadNote === 'function') ? globalThis.reloadNote : window.reloadNote))
                        : null;
                    if (reloadFn) {{
                        try {{
                            reloadPromise = reloadFn();
                            result.ran = true;
                        }} catch(eRel) {{
                            result.error = 'reloadNote error: ' + String(eRel);
                        }}
                    }} else if (result.setFields) {{
                        result.ran = true;
                    }}
                }} else {{
                    // Note AddCards (non encore enregistree dans SQLite) : setFields suffit
                    result.ran = true;
                }}

                var guardSafetyTimeout = setTimeout(function() {{
                    window._ednReloadInProgress = false;
                    window._ednProgrammaticReloadActive = false;
                    window._ednProgrammaticReloadTargetIdx = -1;
                    window._ednForceReload = false;
                    if (!window._ednBlockUpdateNotesLocked) {{
                        window._ednBlockUpdateNotes = false;
                    }}
                }}, 3000);

                function _finishGuards() {{
                    window._ednReloadInProgress = false;
                    clearTimeout(guardSafetyTimeout);
                    // 850ms > 600ms debounce timer bi(Wt, $r) déclenché par setFields dans editor.js
                    setTimeout(function() {{
                        window._ednProgrammaticReloadActive = false;
                        window._ednProgrammaticReloadTargetIdx = -1;
                        window._ednForceReload = false;
                        if (!window._ednBlockUpdateNotesLocked) {{
                            window._ednBlockUpdateNotes = false;
                        }}
                    }}, 850);
                }}

                if (reloadPromise && typeof reloadPromise.then === 'function') {{
                    reloadPromise.then(function() {{
                        if (keepFocus && targetIdx >= 0 && typeof globalThis.focusField === 'function') {{
                            try {{ globalThis.focusField(targetIdx); }} catch(e) {{}}
                        }}
                        _finishGuards();
                    }}).catch(function(e) {{
                        console.warn('[EDN] reloadPromise warning/aborted:', e);
                        // Si la requete a ete avortee (ex: DOMException), tenter un rechargement de secours
                        if (isExisting && String(e).includes('DOMException') && !window._ednReloadRetry) {{
                            window._ednReloadRetry = true;
                            setTimeout(function() {{
                                try {{
                                    var retryFn = (typeof globalThis._ednRealReloadNote === 'function')
                                        ? globalThis._ednRealReloadNote
                                        : ((typeof globalThis.reloadNote === 'function') ? globalThis.reloadNote : null);
                                    if (retryFn) {{
                                        var p2 = retryFn();
                                        if (p2 && typeof p2.then === 'function') {{
                                            p2.then(function() {{
                                                window._ednReloadRetry = false;
                                                _finishGuards();
                                            }}).catch(function() {{
                                                window._ednReloadRetry = false;
                                                _finishGuards();
                                            }});
                                            return;
                                        }}
                                    }}
                                }} catch(e2) {{}}
                                window._ednReloadRetry = false;
                                _finishGuards();
                            }}, 50);
                            return;
                        }}
                        _finishGuards();
                    }});
                }} else {{
                    setTimeout(function() {{
                        if (keepFocus && targetIdx >= 0 && typeof globalThis.focusField === 'function') {{
                            try {{ globalThis.focusField(targetIdx); }} catch(e) {{}}
                        }}
                        _finishGuards();
                    }}, 25);
                }}
            }} catch(e) {{
                result.error = String(e);
                window._ednReloadInProgress = false;
                window._ednProgrammaticReloadActive = false;
                window._ednProgrammaticReloadTargetIdx = -1;
                window._ednForceReload = false;
                if (!window._ednBlockUpdateNotesLocked) {{
                    window._ednBlockUpdateNotes = false;
                }}
            }}
            return result;
        }})();"""

        try:
            editor.web.evalWithCallback(js_code, _after_js_reload)
            return
        except Exception as e:
            _profiler_log("EDITOR:RELOAD", f"web.evalWithCallback reload failed: {e}", caller=caller)

    _do_python_reload(editor, keep_focus, cur_fld, last_fld, caller)


def _do_python_reload(editor: Any, keep_focus: bool, cur_fld: Any, last_fld: Any, caller: str) -> None:
    """Tentative de rechargement Python direct (load_note / reload_note / legacy)."""
    if hasattr(editor, "reload_note") and callable(getattr(editor, "reload_note")):
        try:
            _profiler_log("EDITOR:RELOAD", "calling editor.reload_note()", caller=caller)
            editor.reload_note()
            _profiler_log("EDITOR:RELOAD", "SUCCESS via editor.reload_note()", caller=caller)
            return
        except Exception as e:
            _profiler_log("EDITOR:RELOAD", f"editor.reload_note() failed: {e}", caller=caller)

    if hasattr(editor, "load_note") and callable(getattr(editor, "load_note")):
        target_f = cur_fld if cur_fld is not None else last_fld
        try:
            _profiler_log("EDITOR:RELOAD", f"calling editor.load_note(focus_to={target_f})", caller=caller)
            editor.load_note(focus_to=target_f)
            _profiler_log("EDITOR:RELOAD", f"SUCCESS via editor.load_note(focus_to={target_f})", caller=caller)
            return
        except Exception as e:
            _profiler_log("EDITOR:RELOAD", f"load_note failed: {e}", caller=caller)

    _do_legacy_reload(editor, keep_focus, cur_fld, last_fld, caller)


def _do_legacy_reload(editor: Any, keep_focus: bool, cur_fld: Any, last_fld: Any, caller: str) -> None:
    """Fallback reload pour l'éditeur legacy (loadNoteKeepingFocus / loadNote)."""
    if keep_focus:
        if hasattr(editor, "loadNoteKeepingFocus") and callable(getattr(editor, "loadNoteKeepingFocus")):
            try:
                _profiler_log("EDITOR:RELOAD", f"calling editor.loadNoteKeepingFocus() [currentField={cur_fld}, last_field={last_fld}]", caller=caller)
                editor.loadNoteKeepingFocus()
                _profiler_log("EDITOR:RELOAD", "SUCCESS via editor.loadNoteKeepingFocus()", caller=caller)
                return
            except Exception as e:
                _profiler_log("EDITOR:RELOAD", f"loadNoteKeepingFocus failed: {e}", caller=caller)

        if hasattr(editor, "load_note_keeping_focus") and callable(getattr(editor, "load_note_keeping_focus")):
            try:
                _profiler_log("EDITOR:RELOAD", "calling editor.load_note_keeping_focus()", caller=caller)
                editor.load_note_keeping_focus()
                _profiler_log("EDITOR:RELOAD", "SUCCESS via editor.load_note_keeping_focus()", caller=caller)
                return
            except Exception as e:
                _profiler_log("EDITOR:RELOAD", f"load_note_keeping_focus failed: {e}", caller=caller)

        if hasattr(editor, "load_note") and callable(getattr(editor, "load_note")):
            target_f = cur_fld if cur_fld is not None else last_fld
            if target_f is not None:
                try:
                    _profiler_log("EDITOR:RELOAD", f"calling editor.load_note(focus_to={target_f})", caller=caller)
                    editor.load_note(focus_to=target_f)
                    _profiler_log("EDITOR:RELOAD", f"SUCCESS via editor.load_note(focus_to={target_f})", caller=caller)
                    return
                except Exception as e:
                    _profiler_log("EDITOR:RELOAD", f"load_note(focus_to={target_f}) failed: {e}", caller=caller)

    if hasattr(editor, "loadNote") and callable(getattr(editor, "loadNote")):
        try:
            target_f = cur_fld if cur_fld is not None else last_fld
            _profiler_log("EDITOR:RELOAD", f"calling editor.loadNote(focusTo={target_f})", caller=caller)
            editor.loadNote(focusTo=target_f)
            _profiler_log("EDITOR:RELOAD", "SUCCESS via editor.loadNote()", caller=caller)
            return
        except Exception as e:
            _profiler_log("EDITOR:RELOAD", f"loadNote failed: {e}", caller=caller)

    if hasattr(editor, "load_note") and callable(getattr(editor, "load_note")):
        try:
            _profiler_log("EDITOR:RELOAD", "calling fallback editor.load_note()", caller=caller)
            editor.load_note()
            _profiler_log("EDITOR:RELOAD", "SUCCESS via fallback editor.load_note()", caller=caller)
            return
        except Exception as e:
            _profiler_log("EDITOR:RELOAD", f"fallback load_note failed: {e}", caller=caller)

    _profiler_log("EDITOR:RELOAD", "WARNING: No reload method succeeded on editor", caller=caller)

