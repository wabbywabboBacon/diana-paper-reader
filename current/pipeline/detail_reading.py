"""Derive safe Stage 05 defaults, then apply reviewed exceptions to the display."""
from copy import deepcopy
import re

from . import grammar
from .common import digest
from .reading_polish import units


def _check(ok, message):
    if not ok:
        raise ValueError(message)


def _refs(values, where):
    _check(isinstance(values, list) and all(isinstance(r, (list, tuple)) and len(r) == 2
           and all(isinstance(x, str) and x for x in r) for r in values), f"{where}: invalid frame references")
    refs = {tuple(r) for r in values}
    _check(len(refs) == len(values), f"{where}: duplicate frame reference")
    return refs


def assertion_purpose(assertion):
    """Context that the statement type alone does not convey."""
    if assertion in {"prior_evidence", "prior_method", "prior_interpretation"}:
        return "Earlier work"
    if assertion in {"research_gap", "research_goal"}:
        return {"research_gap": "Research gap", "research_goal": "Research goal"}[assertion]


def _purpose(row):
    """Use explicit assertions first. A finding alone has no fixed reading role."""
    assertion = row.get("assertion")
    purpose = assertion_purpose(assertion)
    if purpose:
        return purpose
    statement = row.get("v2", {})
    if statement.get("type") == "method" and assertion not in (None, "procedure"):
        return None
    return {"definition": "Definition", "method": "Method", "assumption": "Assumption",
            "interpretation": "Interpretation", "prediction": "Prediction"}.get(statement.get("type"))


def _group_purpose(group, retained):
    rows = group.get("rows", [])
    children = group.get("children", [])
    label = group.get("label", "")
    if group.get("calculation") and label == "Calculation operands":
        return "Calculation"
    if label == "Value or extent" and not children and not group.get("shared_settings"):
        # Recognize a test result only among the same frame's value modifiers.
        values = [r.get("expression", "").strip() for r in rows]
        if (all(r.get("semantic_modifier", {}).get("role") == "ARGM-EXT" for r in rows)
                and len({r["semantic_modifier"]["source"] for r in rows}) == 1
                and all(re.match(r"^(?:p|n|(?:Pearson |Spearman )?(?:r|ρ|t|F|χ²|K))\s*(?:[<=>≤≥]+|\()\s*[-+.]?\d", v)
                        for v in values)
                and sum(v.startswith("p") for v in values) == 1
                and sum(not v.startswith(("p", "n")) for v in values) == 1):
            return "Statistics"
    # Never replace an informative source label. A frame wrapper uses the
    # statement itself as its label, so the statement survives as the body.
    if len(rows) == 1 and rows[0].get("v2") and label == rows[0].get("expression") and not children:
        row = rows[0]
        if not any(tuple(ref) in retained for ref in row["semantic_refs"]):
            return _purpose(row)
    return None


def inherited_headings(reading, plans, headings):
    """Supply missing roles on raw groups. Keep author choices and nested order."""
    _check(isinstance(plans, dict) and isinstance(headings, dict), "Expected detail plans and headings by card")
    result = {}
    for card in reading["cards"]:
        cid = card["id"]
        if cid in plans:
            continue
        overrides = headings.get(cid, {})
        _check(isinstance(overrides, dict), f"{cid}: invalid detail heading")
        retained = {tuple(ref) for ref in card.get("retained_front_refs", [])}
        index = units(card)
        roles = {gid: _group_purpose(group, retained)
                 for gid, (group, _, kind) in index.items() if kind == "group" and gid not in overrides}
        # Hoist one common purpose onto an existing group. Never create a new
        # group, move rows or treat a mixed set of siblings as one kind of fact.
        for gid, (group, _, kind) in index.items():
            if (kind != "group" or not group.get("semantic_group") or group.get("rows")
                    or group.get("shared_settings") or gid in overrides):
                continue
            children = [child["id"] for child in group.get("children", [])]
            if len(children) < 2:
                continue
            shared = roles.get(children[0])
            if shared and all(roles.get(child) == shared for child in children):
                label = group.get("label", "").strip()
                # A label can be the only place identifying a plot or condition.
                # Preserve it when assigning a shared purpose to the siblings.
                roles[gid] = (shared if not label or shared.casefold() == label.casefold()
                              else label if label.casefold().startswith(shared.casefold() + " · ")
                              else f"{shared} · {label}")
                for child in children:
                    roles[child] = None
        for gid, purpose in roles.items():
            if purpose:
                parent = index[gid][1]
                if parent != "front" and overrides.get(parent, index[parent][0].get("label")) == purpose:
                    continue
                result.setdefault(cid, {})[gid] = purpose
    return result


def _source_ranks(index):
    """Map the exact block/frame pairs under each ordered sibling to its position."""
    frames = {}
    for item, parent, kind in index.values():
        if kind != 'row' or not item.get('v2'):
            continue
        refs = {tuple(ref) for ref in item.get('semantic_refs', [])}
        child = item['id']
        while child and child != 'front':
            frames.setdefault(child, set()).update(refs)
            child = index[child][1]
    for group, _, kind in index.values():
        if kind != 'group' or group.get('arrangement') not in ('sequence', 'either', 'simultaneous', 'both'):
            continue
        order = group.get('order')
        members = ([x.get('row', x.get('group')) for x in order] if order is not None else
                   [x['id'] for x in group.get('rows', []) + group.get('children', [])])
        if len(members) < 2:
            continue
        ranks = {}
        for position, member in enumerate(members):
            for ref in frames.get(member, ()):
                ranks.setdefault(ref, set()).add(position)
        mode = group['arrangement']
        yield ('both' if mode == 'simultaneous' else mode), ranks


def _inherit_arrangements(plan, index, cid):
    """Project only unambiguous sibling relationships within one visible group."""
    sources = list(_source_ranks(index))
    for group in plan['groups']:
        rows = group['rows']
        if len(rows) < 2 or group.get('parallel') or group.get('supported'):
            continue
        matches = set()
        for mode, ranks in sources:
            positions = [{p for ref in row['refs'] for p in ranks.get(tuple(ref), ())} for row in rows]
            if any(not ps for ps in positions):
                continue
            order = tuple(sorted(range(len(rows)), key=lambda i: min(positions[i])))
            # A merged step may occupy several positions. Shared or interleaved
            # positions do not give distinct steps, alternatives or simultaneous acts.
            if any(max(positions[a]) >= min(positions[b]) for a, b in zip(order, order[1:])):
                continue
            if mode != 'sequence' and any(len(ps) != 1 for ps in positions):
                continue
            matches.add((mode, order))
        if not matches:
            continue
        where = f"{cid} {group.get('title', '')}"
        _check(len(matches) == 1, f"{where}: conflicting source orders")
        mode, order = matches.pop()
        _check(group.get('arrangement', mode) == mode, f"{where}: arrangement conflicts with source")
        group['arrangement'] = mode
        group['rows'] = [rows[i] for i in order]


def apply_detail_reading(reading, plans, headings):
    """Call after equations and ownership are settled. Validate before attaching."""
    _check(isinstance(plans, dict) and isinstance(headings, dict), "Expected detail plans and headings by card")
    cards = {c['id']: c for c in reading['cards']}
    _check(not ((plans.keys() | headings.keys()) - cards.keys()), "Unknown detail reading card")
    _check(not plans.keys() & headings.keys(), "Use either local headings or a reviewed plan per card")
    _check(reading.get('statement_grammar') == 2, "Detail reading requires statement grammar 2")
    grounds = {g['ground_id'] for g in reading['grounds']}
    evidence = {}
    for cid in plans.keys() | headings.keys():
        card = cards[cid]
        index = units(card)
        # Bind the review to this card only. A change elsewhere cannot invalidate it.
        evidence[cid] = digest([card['v2'], card['details'], card.get('display_coverage', [])])
        if cid in headings:
            titles = headings[cid]
            _check(isinstance(titles, dict) and all(k in index and index[k][2] == 'group'
                   and isinstance(v, str) and v.strip() for k, v in titles.items()), f"{cid}: invalid detail heading")
            continue
        plan = plans[cid]
        _check(isinstance(plan, dict) and set(plan) == {'groups', 'onFront'}
               and isinstance(plan['groups'], list), f"{cid}: invalid detail plan")
        _check(not card.get('display_coverage'),
               f"{cid}: choose one source of display ownership")
        expected = _refs(card['detail_semantic_refs'], cid)
        front = {tuple(r) for row in card['v2']['rows'] for r in row['refs']}
        covered = _refs(plan['onFront'], cid)
        _check(_refs(card.get('retained_front_refs', []), cid) <= covered,
               f"{cid}: missing prior front retention")
        _check(covered <= front, f"{cid}: unreferenced front retention")
        for i, group in enumerate(plan['groups']):
            where = f"{cid} detail group {i + 1}"
            _check(isinstance(group, dict) and set(group) <= {'title', 'rows', 'supported', 'parallel', 'arrangement', 'scope'}
                   and isinstance(group.get('rows'), list) and group['rows'], f"{where}: empty group")
            if 'scope' in group:
                _check(isinstance(group['scope'], str) and group['scope'].strip() and
                       isinstance(group.get('title'), str) and group['title'].strip(),
                       f"{where}: a shared scope needs a purpose and nonempty text")
            if 'arrangement' in group:
                _check(group['arrangement'] in ('sequence', 'either', 'both') and len(group['rows']) > 1
                       and not group.get('parallel') and not group.get('supported'), f"{where}: invalid arrangement")
            title = group.get('title', '')
            _check(isinstance(title, str) and (title.strip() or (title == "" and len(group['rows']) == 1)),
                   f"{where}: give the group a purpose")
            _check(type(group.get('supported', False)) is bool and
                   (not group.get('supported') or len(group['rows']) > 1), f"{where}: missing support")
            for row in group['rows']:
                _check(isinstance(row, dict), f"{where}: expected a statement")
                refs = _refs(row.get('refs'), where)
                _check(refs and refs <= expected, f"{where}: unowned or missing detail references")
                covered.update(refs)
                statement = {k: v for k, v in row.items() if k not in ('links', 'refs')}
                _check(all(isinstance(row.get(k, ''), str) for k in ('a','b')),
                       f"{where}: keep nested operands in the original groups")
                grammar.validate_statement(statement, where, reading['verbs'])
                links = row.get('links', {})
                _check(isinstance(links, dict) and all(isinstance(word, str) and word.strip()
                       and gid in grounds and any(word in row.get(k, '') for k in ('a','b','aspect','qual','condition'))
                       for word, gid in links.items()), f"{where}: unknown Ground or missing literal")
            if 'parallel' in group:
                peers = group['rows'][1:] if group.get('supported') else group['rows']
                def common(row):
                    return {k:v for k,v in row.items() if k not in ('a','refs','links')}
                _check(group['parallel'] is True and len(peers) >= 2 and
                       peers[0].get('b') and peers[0]['type']=='finding' and
                       all(common(r)==common(peers[0]) for r in peers),
                       f"{where}: parallel observations require the same relation and scope")
            if group.get('supported'):
                def endpoints(row):
                    refs = _refs(row['refs'], where)
                    return {parent for obj, parent, kind in index.values() if kind == 'row' and
                            any(tuple(ref) in refs for ref in obj.get('semantic_refs', []))}
                target = endpoints(group['rows'][0])
                edges = [e for obj, _, _ in index.values() for e in obj.get('connections', [])]
                for row in group['rows'][1:]:
                    sources = endpoints(row)
                    _check(any(e['source'] in sources and e['target'] in target and e['relation'] == 'supports'
                               for e in edges), f"{where}: no recorded support link")
        _check(covered == expected, f"{cid}: incomplete detail coverage {sorted(covered ^ expected)}")
    projected = deepcopy(plans)
    for cid, plan in projected.items():
        _inherit_arrangements(plan, units(cards[cid]), cid)
    for cid, plan in projected.items():
        cards[cid]['detail_plan'] = plan
    for cid, titles in headings.items():
        cards[cid]['detail_headings'] = deepcopy(titles)
    return evidence
