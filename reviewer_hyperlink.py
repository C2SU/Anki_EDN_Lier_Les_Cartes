# -*- coding: utf-8 -*-
"""
Anki EDN - Création d'hyperliens directe depuis le Reviewer.

Ce module isole la logique pure-Python (et le script JS d'extraction de sélection)
permettant de localiser un texte sélectionné dans le Reviewer au sein des champs HTML
de la note Anki et de le remplacer de façon sûre par un badge hyperlien, sans ouvrir
l'éditeur. Aucun import Anki/Qt au niveau module afin de rester testable unitairement.
"""
from __future__ import annotations

import html as _html
import re
from typing import Dict, List, Optional, Tuple

_CLOZE_OPEN_RE = re.compile(r'\{\{c\d+::', re.IGNORECASE)
_ENTITY_RE = re.compile(r'&(?:#\d+|#x[0-9a-fA-F]+|[a-zA-Z][a-zA-Z0-9]{1,31});')
_TAG_RE = re.compile(
    r'<(\/?)([a-zA-Z][a-zA-Z0-9:-]*)((?:\s+(?:[^>"\']|"[^"]*"|\'[^\']*\')*)?)\s*(\/?)>'
)
_CLASS_EDN_NID_RE = re.compile(
    r'\bclass\s*=\s*(?:"[^"]*\bedn-nid\b[^"]*"|\'[^\']*\bedn-nid\b[^\']*\')',
    re.IGNORECASE,
)
_CLASS_CLICKABLE_CARDS_RE = re.compile(
    r'\bclass\s*=\s*(?:"[^"]*\bclickable_cards\b[^"]*"|\'[^\']*\bclickable_cards\b[^\']*\')',
    re.IGNORECASE,
)
_WS_RE = re.compile(r'[ \t\r\n\xa0]+')

_BLOCK_TAGS = frozenset({
    "br", "div", "p", "li", "ul", "ol",
    "table", "tr", "td", "th", "thead", "tbody", "tfoot",
    "h1", "h2", "h3", "h4", "h5", "h6",
    "blockquote", "pre", "hr",
})

_INLINE_TAGS = frozenset({
    "b", "strong", "i", "em", "u", "s", "strike",
    "span", "font", "mark", "sub", "sup", "small", "code", "a",
})

_ERROR_MESSAGES: Dict[str, str] = {
    "inside_badge": "Ce texte fait déjà partie d'un lien existant.",
    "cloze_boundary": "La sélection traverse la frontière d'un texte à trous ({{c...}}).",
    "block_boundary": "Sélectionnez du texte sur une seule ligne ou un seul paragraphe.",
    "not_found": "Impossible de localiser ce texte exact dans les champs de la carte.",
}


def extract_reviewer_selection_js() -> str:
    """Retourne le script JS auto-exécuté extrayant la sélection et son contexte dans le Reviewer."""
    return r"""
    (function() {
        try {
            var sel = window.getSelection ? window.getSelection() : null;
            if (!sel || sel.rangeCount === 0) {
                return JSON.stringify({
                    text: "", prefix: "", suffix: "", insideBadge: false,
                    inPreview: false, previewNid: "", crossBoundary: false
                });
            }
            var text = (sel.toString() || "").trim();
            if (!text) {
                return JSON.stringify({
                    text: "", prefix: "", suffix: "", insideBadge: false,
                    inPreview: false, previewNid: "", crossBoundary: false
                });
            }
            var range = sel.getRangeAt(0);

            var previewBox = document.getElementById('edn-preview-box');
            var startInPreview = !!(previewBox && previewBox.contains(range.startContainer));
            var endInPreview = !!(previewBox && previewBox.contains(range.endContainer));
            if (startInPreview !== endInPreview) {
                return JSON.stringify({
                    text: "", prefix: "", suffix: "", insideBadge: false,
                    inPreview: true, previewNid: "", crossBoundary: true
                });
            }

            var inPreview = startInPreview && endInPreview;
            var previewNid = "";
            var isolated = null;
            if (inPreview && previewBox) {
                isolated = previewBox.querySelector('.edn-preview-isolated[data-nid]');
                previewNid = isolated ? (isolated.getAttribute('data-nid') || '').trim() : "";
            }

            function _isInBadge(node) {
                if (!node) return false;
                var el = (node.nodeType === 3) ? node.parentElement : node;
                return !!(el && el.closest && el.closest('kbd.clickable_cards'));
            }

            var insideBadge = _isInBadge(range.startContainer)
                || _isInBadge(range.endContainer)
                || _isInBadge(range.commonAncestorContainer);

            if (!insideBadge) {
                try {
                    var selFrag = range.cloneContents();
                    if (selFrag && selFrag.querySelector && selFrag.querySelector('kbd.clickable_cards')) {
                        insideBadge = true;
                    }
                } catch (e) {}
            }

            function _fragmentVisibleText(frag, isPreview) {
                var tmp = document.createElement('div');
                tmp.appendChild(frag);
                var selStr = isPreview ? '.edn-nid, script, style' : '.edn-nid, #edn-preview-box, script, style';
                var hidden = tmp.querySelectorAll(selStr);
                for (var i = 0; i < hidden.length; i++) {
                    if (hidden[i] && hidden[i].parentNode) {
                        hidden[i].parentNode.removeChild(hidden[i]);
                    }
                }
                return tmp.textContent || "";
            }

            var root = inPreview ? (isolated || previewBox) : (document.getElementById('qa') || document.body);
            var prefix = "";
            var suffix = "";
            if (root && root.contains && root.contains(range.startContainer) && root.contains(range.endContainer)) {
                try {
                    var preRange = document.createRange();
                    preRange.setStart(root, 0);
                    preRange.setEnd(range.startContainer, range.startOffset);
                    var preText = _fragmentVisibleText(preRange.cloneContents(), inPreview);
                    prefix = preText.slice(-80);
                } catch (e) {}

                try {
                    var postRange = document.createRange();
                    postRange.setStart(range.endContainer, range.endOffset);
                    postRange.setEnd(root, root.childNodes.length);
                    var postText = _fragmentVisibleText(postRange.cloneContents(), inPreview);
                    suffix = postText.slice(0, 80);
                } catch (e) {}
            }

            return JSON.stringify({
                text: text,
                prefix: prefix,
                suffix: suffix,
                insideBadge: insideBadge,
                inPreview: inPreview,
                previewNid: previewNid,
                crossBoundary: false
            });
        } catch (err) {
            return JSON.stringify({
                text: "", prefix: "", suffix: "", insideBadge: false,
                inPreview: false, previewNid: "", crossBoundary: false
            });
        }
    })();
    """


def normalize_ws(text: str) -> str:
    """Normalise les espaces horizontaux/verticaux/insécables en espaces simples et supprime les bords."""
    if not text:
        return ""
    return _WS_RE.sub(" ", text).strip()


def _project_html_field(html_str: str) -> dict:
    """Projette un champ HTML Anki en caractères visibles avec correspondance brute."""
    vis_chars: List[str] = []
    raw_spans: List[Tuple[int, int]] = []
    vis_in_badge: List[bool] = []
    cloze_spans: List[Tuple[int, int, int, int]] = []

    n = len(html_str)
    i = 0
    active_cloze_end: Optional[int] = None
    active_cloze_outer_end: Optional[int] = None

    edn_nid_span_depth = 0
    kbd_badge_stack: List[bool] = []

    def _emit_char(ch: str, start: int, end: int) -> None:
        if edn_nid_span_depth > 0:
            return
        vis_chars.append(ch)
        raw_spans.append((start, end))
        vis_in_badge.append(any(kbd_badge_stack))

    while i < n:
        if active_cloze_end is not None and i >= active_cloze_end:
            i = active_cloze_outer_end if active_cloze_outer_end is not None else i
            active_cloze_end = None
            active_cloze_outer_end = None
            continue

        # Commentaire HTML
        if html_str.startswith("<!--", i):
            end_c = html_str.find("-->", i + 4)
            i = n if end_c == -1 else end_c + 3
            continue

        # Ouverture de texte à trous {{cN::...}}
        if html_str.startswith("{{", i) and active_cloze_end is None:
            m_clz = _CLOZE_OPEN_RE.match(html_str, i)
            if m_clz:
                end_close = html_str.find("}}", m_clz.end())
                if end_close != -1:
                    outer_start = i
                    content_start = m_clz.end()
                    outer_end = end_close + 2
                    hint_pos = html_str.find("::", content_start, end_close)
                    content_end = hint_pos if hint_pos != -1 else end_close
                    cloze_spans.append((outer_start, content_start, content_end, outer_end))
                    active_cloze_end = content_end
                    active_cloze_outer_end = outer_end
                    i = content_start
                    continue

        # Balise HTML
        if html_str[i] == "<":
            m_tag = _TAG_RE.match(html_str, i)
            if m_tag:
                is_close = bool(m_tag.group(1))
                tag_name = m_tag.group(2).lower()
                attrs = m_tag.group(3) or ""
                is_self_close = bool(m_tag.group(4))
                tag_end = m_tag.end()
                if active_cloze_end is not None and tag_end > active_cloze_end:
                    # Ne pas déborder hors du contenu du cloze
                    _emit_char(html_str[i], i, i + 1)
                    i += 1
                    continue

                if not is_close and tag_name in ("script", "style") and not is_self_close:
                    end_tag_re = re.compile(rf'</{tag_name}\s*>', re.IGNORECASE)
                    m_end = end_tag_re.search(html_str, tag_end)
                    i = n if m_end is None else m_end.end()
                    continue

                if tag_name == "span":
                    if not is_close and not is_self_close:
                        if edn_nid_span_depth > 0:
                            edn_nid_span_depth += 1
                        elif _CLASS_EDN_NID_RE.search(attrs):
                            edn_nid_span_depth = 1
                    elif is_close and edn_nid_span_depth > 0:
                        edn_nid_span_depth -= 1

                if tag_name == "kbd":
                    if not is_close and not is_self_close:
                        kbd_badge_stack.append(bool(_CLASS_CLICKABLE_CARDS_RE.search(attrs)))
                    elif is_close and kbd_badge_stack:
                        kbd_badge_stack.pop()

                if tag_name in _BLOCK_TAGS:
                    _emit_char(" ", i, tag_end)

                i = tag_end
                continue

        # Entité HTML
        if html_str[i] == "&":
            m_ent = _ENTITY_RE.match(html_str, i)
            if m_ent:
                ent_end = m_ent.end()
                if active_cloze_end is None or ent_end <= active_cloze_end:
                    decoded = _html.unescape(m_ent.group(0))
                    for ch in decoded:
                        _emit_char(ch, i, ent_end)
                    i = ent_end
                    continue

        _emit_char(html_str[i], i, i + 1)
        i += 1

    # Construction de la chaîne normalisée et de son mapping vers vis_chars
    norm_chars: List[str] = []
    norm_to_vis: List[int] = []
    for v_idx, ch in enumerate(vis_chars):
        if ch in (" ", "\t", "\r", "\n", "\xa0"):
            if norm_chars and norm_chars[-1] != " ":
                norm_chars.append(" ")
                norm_to_vis.append(v_idx)
        else:
            norm_chars.append(ch)
            norm_to_vis.append(v_idx)

    return {
        "vis_chars": vis_chars,
        "raw_spans": raw_spans,
        "vis_in_badge": vis_in_badge,
        "cloze_spans": cloze_spans,
        "norm_vis": "".join(norm_chars),
        "norm_to_vis": norm_to_vis,
    }


def _common_suffix_len(a: str, b: str) -> int:
    limit = min(len(a), len(b))
    count = 0
    while count < limit and a[len(a) - 1 - count] == b[len(b) - 1 - count]:
        count += 1
    return count


def _common_prefix_len(a: str, b: str) -> int:
    limit = min(len(a), len(b))
    count = 0
    while count < limit and a[count] == b[count]:
        count += 1
    return count


def _score_context(
    norm_vis: str, m_start: int, m_end: int, norm_prefix: str, norm_suffix: str
) -> int:
    score = 0
    if norm_prefix:
        left_ctx = norm_vis[:m_start].lower()
        np = norm_prefix.lower()
        score += max(
            _common_suffix_len(left_ctx, np),
            _common_suffix_len(left_ctx.rstrip(), np.rstrip()),
        )
    if norm_suffix:
        right_ctx = norm_vis[m_end:].lower()
        ns = norm_suffix.lower()
        score += max(
            _common_prefix_len(right_ctx, ns),
            _common_prefix_len(right_ctx.lstrip(), ns.lstrip()),
        )
    return score


def _validate_and_balance_span(
    html_str: str,
    raw_start: int,
    raw_end: int,
    cloze_spans: List[Tuple[int, int, int, int]],
) -> Tuple[Optional[dict], Optional[str]]:
    """Valide les frontières de clozes/blocs et équilibre les balises inline."""
    min_bound = 0
    max_bound = len(html_str)

    for o_s, c_s, c_e, o_e in cloze_spans:
        if raw_end <= o_s or raw_start >= o_e:
            continue
        if o_s <= raw_start <= c_s and c_e <= raw_end <= o_e:
            raw_start = c_s
            raw_end = c_e
            min_bound = max(min_bound, c_s)
            max_bound = min(max_bound, c_e)
        elif c_s <= raw_start and raw_end <= c_e:
            min_bound = max(min_bound, c_s)
            max_bound = min(max_bound, c_e)
        else:
            return None, "cloze_boundary"

    snippet = html_str[raw_start:raw_end]
    unmatched_closes: List[str] = []
    open_stack: List[Tuple[str, str]] = []

    pos = 0
    while pos < len(snippet):
        if snippet.startswith("<!--", pos):
            end_c = snippet.find("-->", pos + 4)
            pos = len(snippet) if end_c == -1 else end_c + 3
            continue
        if snippet[pos] == "<":
            m_tag = _TAG_RE.match(snippet, pos)
            if m_tag:
                is_close = bool(m_tag.group(1))
                tag_name = m_tag.group(2).lower()
                is_self_close = bool(m_tag.group(4))
                exact_tag = m_tag.group(0)
                pos = m_tag.end()

                if tag_name in _BLOCK_TAGS or tag_name == "kbd":
                    return None, "block_boundary"

                if tag_name in _INLINE_TAGS:
                    if is_self_close:
                        continue
                    if not is_close:
                        open_stack.append((tag_name, exact_tag))
                    else:
                        matched_idx = -1
                        for idx in range(len(open_stack) - 1, -1, -1):
                            if open_stack[idx][0] == tag_name:
                                matched_idx = idx
                                break
                        if matched_idx != -1:
                            del open_stack[matched_idx:]
                        else:
                            unmatched_closes.append(tag_name)
                continue
        pos += 1

    # Si la balise ouvrante correspondante précède immédiatement raw_start, l'absorber
    while unmatched_closes:
        target_tag = unmatched_closes[0]
        preceding = html_str[min_bound:raw_start]
        m_prev = re.search(
            rf'<{re.escape(target_tag)}(?:\s+(?:[^>"\']|"[^"]*"|\'[^\']*\')*)?>$',
            preceding,
            re.IGNORECASE,
        )
        if m_prev:
            raw_start = min_bound + m_prev.start()
            unmatched_closes.pop(0)
        else:
            break

    # Si la balise fermante correspondante suit immédiatement raw_end, l'absorber
    while open_stack:
        target_tag = open_stack[-1][0]
        following = html_str[raw_end:max_bound]
        m_next = re.match(rf'^</{re.escape(target_tag)}\s*>', following, re.IGNORECASE)
        if m_next:
            raw_end = raw_end + m_next.end()
            open_stack.pop()
        else:
            break

    leading_html = "".join(f"</{t}>" for t in unmatched_closes)
    trailing_html = "".join(tag_str for _, tag_str in open_stack)

    return {
        "raw_start": raw_start,
        "raw_end": raw_end,
        "leading_html": leading_html,
        "trailing_html": trailing_html,
    }, None


def _find_occurrences(haystack: str, needle: str, case_insensitive: bool) -> List[Tuple[int, int]]:
    if not needle:
        return []
    h = haystack.lower() if case_insensitive else haystack
    n = needle.lower() if case_insensitive else needle
    matches: List[Tuple[int, int]] = []
    start = 0
    step = len(n)
    while True:
        idx = h.find(n, start)
        if idx == -1:
            break
        matches.append((idx, idx + step))
        start = idx + 1
    return matches


def find_text_span_in_note_fields(
    fields: List[str],
    selected_text: str,
    prefix: str = "",
    suffix: str = "",
) -> dict:
    """
    Localise `selected_text` dans les champs HTML de la note en utilisant `prefix`/`suffix`
    pour lever toute ambiguïté. Retourne un dict descriptif ou `{"error": reason}`.
    """
    norm_selected = normalize_ws(selected_text)
    if not fields or not norm_selected:
        return {"error": "not_found"}

    norm_prefix = normalize_ws(prefix)
    norm_suffix = normalize_ws(suffix)

    projected_fields = [_project_html_field(fld or "") for fld in fields]

    def _scan_pass(case_insensitive: bool) -> Tuple[Optional[dict], Optional[str], bool]:
        best_candidate: Optional[dict] = None
        best_rejection: Optional[str] = None
        any_raw_match = False

        rejection_priority = {
            "inside_badge": 3,
            "cloze_boundary": 2,
            "block_boundary": 1,
        }

        for fidx, proj in enumerate(projected_fields):
            html_str = fields[fidx] or ""
            norm_vis = proj["norm_vis"]
            norm_to_vis = proj["norm_to_vis"]
            raw_spans = proj["raw_spans"]
            vis_in_badge = proj["vis_in_badge"]
            cloze_spans = proj["cloze_spans"]

            occs = _find_occurrences(norm_vis, norm_selected, case_insensitive)
            if occs:
                any_raw_match = True

            for m_start, m_end in occs:
                vis_start = norm_to_vis[m_start]
                vis_end = norm_to_vis[m_end - 1] + 1

                if any(vis_in_badge[vis_start:vis_end]):
                    if rejection_priority.get("inside_badge", 0) > rejection_priority.get(best_rejection or "", 0):
                        best_rejection = "inside_badge"
                    continue

                raw_start = raw_spans[vis_start][0]
                raw_end = raw_spans[vis_end - 1][1]

                balanced, reject_reason = _validate_and_balance_span(
                    html_str, raw_start, raw_end, cloze_spans
                )
                if reject_reason is not None or balanced is None:
                    if rejection_priority.get(reject_reason or "", 0) > rejection_priority.get(best_rejection or "", 0):
                        best_rejection = reject_reason
                    continue

                score = _score_context(norm_vis, m_start, m_end, norm_prefix, norm_suffix)
                candidate = {
                    "field_idx": fidx,
                    "raw_start": balanced["raw_start"],
                    "raw_end": balanced["raw_end"],
                    "leading_html": balanced["leading_html"],
                    "trailing_html": balanced["trailing_html"],
                    "score": score,
                }
                if best_candidate is None or score > best_candidate["score"]:
                    best_candidate = candidate

        return best_candidate, best_rejection, any_raw_match

    # Passe exacte d'abord ; passe insensible à la casse uniquement si aucune occurrence exacte
    candidate, rejection, had_match = _scan_pass(case_insensitive=False)
    if candidate is not None:
        return candidate
    if not had_match:
        ci_candidate, ci_rejection, _ = _scan_pass(case_insensitive=True)
        if ci_candidate is not None:
            return ci_candidate
        if ci_rejection is not None:
            rejection = ci_rejection

    return {"error": rejection or "not_found"}


def format_reviewer_hyperlink_error(reason: str) -> str:
    """Retourne un message utilisateur en français correspondant au code d'erreur."""
    return _ERROR_MESSAGES.get(reason, _ERROR_MESSAGES["not_found"])


def replace_text_with_hyperlink_in_fields(
    fields: List[str],
    target_nid: str,
    selected_text: str,
    badge_html: str,
    prefix: str = "",
    suffix: str = "",
) -> Tuple[bool, Optional[int], str]:
    """
    Remplace l'occurrence la plus pertinente de `selected_text` dans `fields` par `badge_html`
    en préservant l'équilibre des balises inline et les clozes.
    Retourne `(succès, field_idx, message_erreur)`.
    """
    del target_nid  # badge_html contient déjà le NID cible formaté
    match = find_text_span_in_note_fields(
        fields, selected_text, prefix=prefix, suffix=suffix
    )
    if not match or "error" in match:
        reason = (match or {}).get("error", "not_found")
        return False, None, format_reviewer_hyperlink_error(reason)

    fidx = match["field_idx"]
    raw_start = match["raw_start"]
    raw_end = match["raw_end"]
    leading = match["leading_html"]
    trailing = match["trailing_html"]

    src = fields[fidx] or ""
    fields[fidx] = src[:raw_start] + f"{leading}{badge_html}{trailing}" + src[raw_end:]
    return True, fidx, ""
