"""Source-exact, reviewed equation stories, separate from semantic assertions."""
from copy import deepcopy
from hashlib import sha256

from .common import digest


def require(value, message):
    if not value:
        raise ValueError(message)


def text(obj, key, where):
    value = obj.get(key)
    require(isinstance(value, str) and value.strip(), f"{where}: missing {key}")
    return value


def refs(value, where):
    require(isinstance(value, list) and value, f"{where}: missing semantic_refs")
    require(all(isinstance(ref, (list, tuple)) and len(ref) == 2
                and all(isinstance(x, str) and x.strip() for x in ref) for ref in value),
            f"{where}: invalid semantic_refs")
    result = [tuple(ref) for ref in value]
    require(len(result) == len(set(result)), f"{where}: duplicate semantic_refs")
    return set(result)


def compile_equations(declarations, cards, sources, semantic_ids, grounds):
    """Return copied cards, compiled stories and placement evidence; never mutate inputs."""
    require(isinstance(declarations, list), "equation_stories must be an array")
    stories = deepcopy(declarations)
    result = deepcopy(cards)
    ids, placements = set(), []
    for story in stories:
        require(isinstance(story, dict), "Invalid equation story")
        sid = text(story, "id", "Equation story")
        require(sid not in ids, f"Duplicate equation story {sid}")
        ids.add(sid)
        for field in ("title", "purpose"):
            text(story, field, sid)
        steps = story.get("steps")
        require(isinstance(steps, list) and steps, f"{sid}: missing steps")
        step_ids = set()
        for step in steps:
            require(isinstance(step, dict), f"{sid}: invalid step")
            tid = text(step, "id", sid)
            where = f"{sid}/{tid}"
            require(tid not in step_ids, f"{where}: duplicate step")
            step_ids.add(tid)
            for field in ("inputs", "operation", "output_meaning"):
                text(step, field, where)
            if "example" in step:
                text(step, "example", where)
            require("expression" not in step, f"{where}: expression must come from source")
            targets = refs(step.get("semantic_refs"), where)
            require(targets <= set(semantic_ids), f"{where}: unknown semantic_refs")
            source_id = text(step, "source_ref", where)
            require(source_id in sources, f"{where}: unknown source_ref")
            source = sources[source_id]
            require(text(step, "source_sha256", where) == digest(source), f"{where}: stale source_sha256")
            expression = text(source, "text", where)
            if "span" in step:
                span = step["span"]
                require(isinstance(span, list) and len(span) == 2
                        and all(type(x) is int for x in span)
                        and 0 <= span[0] < span[1] <= len(expression), f"{where}: invalid span")
                expression = expression[span[0]:span[1]]
            else:
                require(source.get("kind") == "equation", f"{where}: non-equation source requires span")
            require(expression.strip(), f"{where}: empty expression")
            step["expression"] = expression
            if "display_math" in step:
                display = step["display_math"]
                require(isinstance(display, dict), f"{where}: invalid display_math")
                text(display, "latex", where)
                require(display.get("placement") in ("inline", "detail"), f"{where}: invalid math placement")
                review = display.get("review")
                require(isinstance(review, dict) and review.get("status") == "accepted",
                        f"{where}: display math needs accepted source-equivalence review")
                require(review.get("source_sha256") == step["source_sha256"], f"{where}: stale display math source")
                require(review.get("expression_sha256") == sha256(expression.encode("utf-8")).hexdigest(),
                        f"{where}: stale display math expression")
                text(review, "note", where)
            symbols = step.get("symbols")
            require(isinstance(symbols, list) and symbols, f"{where}: missing symbols")
            symbol_names = set()
            for symbol in symbols:
                require(isinstance(symbol, dict), f"{where}: invalid symbol")
                name = text(symbol, "symbol", where)
                require(name not in symbol_names, f"{where}: duplicate symbol {name}")
                symbol_names.add(name)
                text(symbol, "meaning", where)
                if "ground_id" in symbol:
                    require(text(symbol, "ground_id", where) in grounds, f"{where}: unknown Ground")
            attachment = {"story_id": sid, "step_id": tid}
            start = len(placements)

            def matches(obj, key):
                return bool(targets & {tuple(ref) for ref in obj.get(key, [])})

            def attach(obj, card_id, kind):
                obj.setdefault("equation_refs", []).append(deepcopy(attachment))
                placements.append({**attachment, "card_id": card_id, "kind": kind, "detail_id": obj["id"]})

            def group_walk(group, card_id):
                rows = group.get("rows", []) + group.get("shared_settings", [])
                matched = False
                for row in rows:
                    if matches(row, "semantic_refs"):
                        attach(row, card_id, "row")
                        matched = True
                    for nested in row.get("reading_groups", []):
                        group_walk(nested, card_id)
                if not matched and (matches(group, "semantic_owner") or matches(group, "semantic_refs")):
                    attach(group, card_id, "group")
                for child in group.get("children", []):
                    group_walk(child, card_id)

            for card_id, card in result.items():
                if matches(card, "title_semantic_refs"):
                    attach(card, card_id, "front")
                for group in card.get("details", []):
                    group_walk(group, card_id)
            require(len(placements) > start, f"{where}: no real reading placement")
    return result, stories, placements
