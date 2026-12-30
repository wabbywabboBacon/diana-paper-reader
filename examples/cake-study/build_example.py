"""Build the original fictional cake demonstration; no extraction benchmark.

Run with Python from this package or the Diana workspace. Only the three example
files beside this script are written. Reader validation is a separate command.
"""
from __future__ import annotations

import json
import sys
from fractions import Fraction
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = next(parent for parent in HERE.parents if (parent / "current/pipeline/ranking.py").is_file())
sys.path.insert(0, str(ROOT))
from current.pipeline.common import digest, encoded
from current.pipeline.ranking import compile_ranking
from current.pipeline.reading_equations import compile_equations
from current.pipeline.grammar import validate_map


def add_ground_tree(reading):
    """A hand-authored, offline example using the same graph compiler as a paper."""
    from current.pipeline import ground_tree as gt
    grounds = reading["grounds"]
    originals = {g["ground_id"]: dict(name=g["name"], definition=g["definition"],
                 record_sha256=digest(g), provenance={"evidence_blocks": g["source_refs"]}) for g in grounds}
    binding = dict(revision="cake-demo", scope={"mode": "full", "excluded_block_ids": []},
                   ground_sha256=digest(grounds), source_sha256=reading["provenance"]["source_sha256"])
    draft = gt.starter(binding, originals)
    rows = draft["entries"]

    def entry(topic, tag, explanation, example, why, links=(), **extra):
        return dict(topic=topic, tag=tag, links=list(links), reading=dict(
            explanation=explanation, example=example, why=why), **extra)

    def needs(target, reason):
        return [target, "prerequisite", "general", "background", reason]

    def related(target, reason):
        return [target, "related", "local", "paper", reason]

    dough, texture = "Mixing and structure", "Reading the crumb"
    rows["G_gluten"] = entry(dough, "Concept",
        "When water reaches wheat flour, some of its proteins can join into a stretchy web as you mix.",
        "Imagine stretching a small piece of dough. A web of proteins helps it hold together as it stretches.",
        "This web could help explain a texture difference. The cake study never measured how much of it formed.",
        [needs("network", "Gluten in the recipe is described as a network of proteins."),
         related("duration", "The authors varied mixing time to investigate texture."),
         related("mix", "Mixing hydrated flour can help a gluten network develop.")],
        definition_roles={"network": "class"})
    rows["G_crumb"] = entry(texture, "Concept",
        "Cut through a cupcake and look at the soft interior. Its texture depends in part on the air pockets inside.",
        "Two cupcakes can have the same crust and very different interiors, one airy and the other compact.",
        "Height tells you how far the cake rose. Crumb describes how the inside turned out.",
        [needs("texture", "Crumb here describes the texture inside the cake."),
         related("rating", "The authors assign a score to each mixing condition.")],
        definition_roles={"texture": "class"})
    rows["network"] = entry(dough, "Concept",
        "Many protein molecules can connect at different points to form a web.",
        "Imagine lots of threads tied together at scattered points.",
        "A connected web helps explain how dough holds together.",
        [needs("protein", "The links in this web are between proteins.")],
        name="Protein network", definition="A connected structure formed by interacting proteins.",
        basis="Background for the proposed mechanism.", definition_roles={"protein": "feature"})
    rows["protein"] = entry(dough, "Concept", "A protein is made of small units called amino acids joined in a chain.",
        "Wheat flour contains several kinds of protein.", "Their interactions help explain the properties of dough.",
        name="Protein", definition="A molecule made of one or more chains of amino acids.", basis="Background for protein networks.")
    rows["mix"] = entry(dough, "Method", "Stir the ingredients together after adding flour.",
        "Keep mixing one batch for 20 seconds and another for 120 seconds.",
        "This lets the study vary the time that wet flour is worked.",
        name="Batter mixing", definition="Combining the wet and dry ingredients by stirring.", basis="Fictional study procedure.")
    rows["duration"] = entry(dough, "Quantity", "Start the clock when mixing begins after adding flour.",
        "Two minutes of mixing is 120 seconds.", "Timing makes the two treatments easy to compare.",
        name="Mixing time", definition="Elapsed time spent mixing after flour addition.", basis="Fictional treatment definition.")
    rows["texture"] = entry(texture, "Concept", "Texture describes how a food feels or looks because of its structure.",
        "A sponge cake feels different from a dense brownie.", "It captures differences that height alone can miss.",
        name="Texture", definition="A physical quality of food arising from its structure.", basis="Background for crumb assessment.")
    rows["score"] = entry(texture, "Quantity", "Larger numbers indicate a denser interior on this five-point scale.",
        "A score of 4 ranks above 2. It does not mean twice as dense.", "The score lets you order the two interiors by density.",
        [needs("G_crumb", "The score describes the cupcake interior.")],
        name="Crumb density score", definition="A rating of the crumb from 1 (airy) to 5 (dense).", basis="Fictional study scale.")
    rows["rating"] = entry(texture, "Method", "Compare the crumb with the ends of the scale and choose a score for each condition.",
        "An airy batch might receive a 2.", "This records a texture judgment in a consistent form.",
        [needs("score", "The procedure assigns a score using the study scale.")],
        name="Crumb rating", definition="Assigning a crumb density score to a mixing condition.", basis="Fictional study scale.")
    # A single directed edge represents both the dependency and the reverse lookup.
    rows["G_crumb"]["reuse"] = {"score": "The density score measures this property."}
    nodes, edges, errors, gaps = gt.resolve(binding, originals, draft)
    if errors or gaps:
        raise ValueError((errors, gaps))
    files = gt.artifacts(binding, draft, nodes, edges)
    reading["ground_tree"] = {"tree": files[gt.TREE], "reading": files[gt.READING]}
    reading["provenance"]["input_sha256"] = {"source": binding["source_sha256"], "ground": binding["ground_sha256"]}


def apply_grammar(cards, links):
    """Illustrative author decisions, keyed by the same scientific references."""
    fronts = {
        "Q": ("question", "One recipe · 120 s vs 20 s after flour",
              [("Longer mixing", "affects", "height and crumb density", "")]),
        "H": ("prediction", "Longer mixing", [("Height", "down", "", ""), ("Crumb density", "up", "", "")]),
        "M": ("method", "After adding flour", [("20 s", "compare", "120 s", "Same recipe and baking conditions")]),
        "M_batch": ("method", "Per mixing time", [("3 independent batches", "prepare", "", "4 cupcakes per batch")]),
        "M_mix": ("method", "After adding flour", [("each batch", "mix", "20 s or 120 s", "Same mixer and speed")]),
        "M_bake": ("method", "Equal portions", [("oven positions", "randomize", "", "Same baking and cooling times")]),
        "M_measure": ("method", "After cooling", [("height", "measure", "cm", "Average within batches first"),
                     ("crumb density", "score on", "a 1–5 scale", "")]),
        "R": ("finding", "120 s vs 20 s of mixing", [("Height", "down", "", ""), ("Crumb density", "up", "", "")]),
        "R_height": ("finding", "Mean height", [("120 s (4.8 cm)", "lt", "20 s (6.0 cm)", "20% lower with longer mixing")]),
        "R_crumb": ("finding", "Crumb density", [("120 s (4/5)", "gt", "20 s (2/5)", "Illustrative scores")]),
        "D_gluten": ("interpretation", "120 s vs 20 s of mixing", [("More gluten development", "explain", "", "Gluten was not measured")]),
        "D_limits": ("interpretation", "One recipe · three batches per condition", [("Results", "apply to", "other recipes, mixers or ovens", "")]),
        "D_next": ("method", "Proposed follow-up · New batches", [("gluten development and crumb density", "measure", "", "Use repeatable measurements")]),
    }
    for key, (kind, condition, rows) in fronts.items():
        card = cards[key]
        if len(rows) > 1:
            original = card["title_semantic_refs"][0]
            refs = [[original[0], original[1] + ":" + str(n + 1)] for n in range(len(rows))]
            card["semantic_refs"] = card["title_semantic_refs"] = refs
            for link in links:
                for side in ("source", "target"):
                    if link[side] == key:
                        index = {"height-summary": 0, "crumb-summary": 1, "measure-height": 0,
                                 "measure-crumb": 1, "summary-mechanism": 1, "mechanism-prediction": 1}.get(link["id"])
                        link[side + "_semantic_refs"] = refs if index is None else [refs[index]]
        card["v2"] = dict(type=kind, condition=condition, rows=[
            dict(a=a,op=op,b=b,qual=q,aspect="",refs=[card["title_semantic_refs"][n]])
            for n,(a,op,b,q) in enumerate(rows)])
        for term in card["front_terms"]:
            if term["text"] == "crumb" and key in ("H","R"):
                term["text"] = "Crumb"
    change = cards["R"]["v2"]["rows"][1]
    target = {"expr":{"a":"Crumb density", "op":"up", "type":"finding"}, "refs":change["refs"]}
    cards["D_gluten"]["v2"]["rows"][0].update(b=target, strength="possible explanation")
    cards["D_gluten"]["v2"]["terms"] = [*ground_word("gluten","G_gluten"),*ground_word("Crumb","G_crumb")]
    cards["D_limits"]["v2"]["rows"][0].update(negated=True, strength="generalization unsupported")
    # Simple settings and values keep their original rows. Scientific assertions use the same grammar as the fronts.
    details = {
        "hypothesis:1":dict(type="hypothesis", a="Gluten development", op="explain", b="a denser crumb", qual="Mechanism unmeasured"),
        "batch-unit:1":dict(type="definition", a="Independent unit", op="define", b="one batch", qual="Cupcakes within a batch are subsamples"),
        "batch-unit:2":dict(type="method", a="ingredients and amounts", op="match", b="the same recipe", qual="6 batches · 24 cupcakes"),
        "bake-settings:1":dict(type="method", a="cupcakes", op="bake", qual="180 °C · 20 min · cool for 15 min before assessment"),
        "height-method:1":dict(type="method", a="height from base to highest point", op="measure", qual="Average the 4 cupcakes in each batch, then the 3 batch means per condition"),
        "limits:1":dict(type="finding", a="12 cupcakes per condition", op="neq", b="12 independent batches"),
    }
    for card in cards.values():
        for section in card["details"]:
            for row in section["rows"]:
                if row["id"] in details:
                    row["v2"] = details[row["id"]]
                    ref = [card["source_refs"][0], "demo:detail:" + row["id"]]
                    row["semantic_refs"] = [ref]
                    card.setdefault("detail_semantic_refs", []).append(ref)
    # The question and interpretation are discoverable even while folded.
    for link in links:
        relation = link["relation"]
        typ, role = {
            "precedes": ("Process","next"), "produces": ("Process","output"),
            "supports": ("Supports","other"), "answers": ("Reference","answer"),
            "qualified by": ("Reference","qualification"), "revisits": ("Reference","context"),
            "may explain": ("Explains","other")
        }.get(relation,("Motivates","other"))
        link["v2"] = dict(type=typ,role=role,reason=link["basis"])

TITLE = "The Cake Must Rise: A Needlessly Serious Study of Overmixing"
BLOCKS = [
    ("notice", "About this demonstration", "notice", "paragraph",
     "This is a fictional study: every batch, cupcake, measurement and score is invented, and no experiment was performed. The paper demonstrates how methods, findings and limitations connect. Our imaginary laboratory owns one whisk and an unreasonable number of clipboards."),
    ("question", "Background", "background", "paragraph",
     "Our question was whether extending mixing after flour addition from 20 seconds to 120 seconds would change cupcake height and crumb density in one fixed recipe. The practical dilemma is familiar: when does enthusiastic stirring stop being helpful? The whisk declined to comment, so we designed a comparison rather than consulting its publicist."),
    ("expectation", "Background", "background", "paragraph",
     "We tentatively expected longer mixing to produce shorter cupcakes with a denser crumb. Gluten can form a network when wheat flour is hydrated and mixed, which offers a possible explanation for texture changes. This prediction guided the comparison."),
    ("batches", "Methods", "methods", "paragraph",
     "The design used three independently prepared batches per condition and four cupcakes per batch: six batches and 24 cupcakes overall, or 12 cupcakes per mixing condition. The batch was the independent preparation unit; the four cupcakes within it were subsamples. All batches used the same ingredients and ingredient amounts."),
    ("mix", "Methods", "methods", "paragraph",
     "After adding flour, each batch was mixed for either 20 seconds or 120 seconds. Mixing duration was the planned difference between conditions. Mixer setting, mixing equipment and the preceding preparation were held the same. No emergency spoon intervention was allowed."),
    ("bake", "Methods", "methods", "paragraph",
     "Cupcake portions were equal, and oven positions were randomized across conditions. Every cupcake was baked at 180 degrees Celsius for 20 minutes and cooled for the same 15 minutes before assessment."),
    ("measure", "Methods", "methods", "paragraph",
     "Height was defined as the distance from the base to the highest point, in centimetres. Four cupcake heights were averaged within each batch; condition means then averaged the three batch means. Crumb means the interior texture. A separate illustrative density scale ran from 1, airy, to 5, dense. Scores were assigned at condition level, not supplied as six separate batch measurements."),
    ("height", "Results", "results", "paragraph",
     "Batch-mean heights were 5.8, 6.0 and 6.2 cm after 20 seconds of mixing, and 4.6, 4.8 and 5.0 cm after 120 seconds. Their condition means were 6.0 and 4.8 cm. The longer-mixed cupcakes were therefore 1.2 cm, or 20%, lower relative to the short-mixing mean. No cupcake-level raw measurements are supplied."),
    ("reduction", "Results", "results", "equation",
     "Reduction (%) = ((H_short - H_long) / H_short) × 100 = ((6.0 - 4.8) / 6.0) × 100 = 20%."),
    ("crumb", "Results", "results", "paragraph",
     "The assigned crumb-density scores were 2 for short mixing and 4 for long mixing on the defined 1–5 scale. The height and crumb observations jointly describe shorter, denser cupcakes after longer mixing. We report no p-values or claims of statistical significance. The cake committee's confidence is not a statistical procedure."),
    ("mechanism", "Discussion", "discussion", "paragraph",
     "Longer mixing may develop the gluten network and thereby contribute to a denser texture. However, gluten development was not measured, so these outcomes cannot establish that mechanism."),
    ("limits", "Discussion", "discussion", "paragraph",
     "The comparison concerns only this fixed recipe and these conditions. Three independent batches per condition must not be described as twelve independent batches. The assigned crumb scores have no supplied uncertainty estimate, and the comparison supports no claim about other recipes, mixers or ovens."),
    ("next", "Discussion", "discussion", "paragraph",
     "A real follow-up would prepare new independent batches, measure crumb properties with a defined repeatable procedure, and measure gluten development if testing that explanation. Until then, our conclusion is deliberately modest: the long-mixing condition is shorter and denser, while the mechanism remains a question. The whisk may retain counsel."),
]


def group(identity, label, rows, arrangement=None):
    return {"id": identity, "label": label, "arrangement": arrangement,
            "rows": [{"id": f"{identity}:{i}", "expression": text, "terms": terms}
                     for i, (text, terms) in enumerate(rows, 1)], "children": [], "shared_settings": []}


def ground_word(text, gid):
    return [{"text": text, "ground_ids": [gid]}]


def build():
    source = {"format": "diana.fictional-source", "version": "1.0.0",
              "paper": {"id": "cake-mixing-demo", "title": TITLE, "fictional": True},
              "purpose": "Hand-authored invented demonstration; no actual experiment or pipeline extraction attestation.",
              "blocks": [{"id": bid, "section_id": part, "kind": kind, "pages": [1], "text": text}
                         for bid, _, part, kind, text in BLOCKS]}
    sources = {row["id"]: row for row in source["blocks"]}
    markdown = ["# " + TITLE, ""]
    previous = None
    for _, section, _, _, text in BLOCKS:
        if section != previous:
            markdown.extend(["## " + section, ""])
            previous = section
        markdown.extend([text, ""])
    source_markdown = "\n".join(markdown)
    assert 400 <= len(source_markdown.split()) <= 700

    cards = {}
    def card(cid, part, role, title, front, natural, refs, *, children=(), arrangement=None, details=(), terms=()):
        cards[cid] = {"id": cid, "part": part, "role": role, "title": title,
                      "semantic_front": front, "natural": natural, "children": list(children),
                      "arrangement": arrangement, "source_refs": refs, "claim_ids": ["claim:" + cid],
                      "semantic_refs": [[refs[0], "demo:" + cid]], "title_semantic_refs": [[refs[0], "demo:" + cid]],
                      "details": list(details), "front_terms": list(terms), "ground_ids": [], "local_refs": []}

    card("Q", "background", "question", "Can a whisk overstay its welcome?",
         "20 s vs 120 s after flour: height and crumb?",
         "Would longer mixing change cupcake height and crumb density in one fixed recipe?",
         ["question", "notice"],
         terms=ground_word("crumb", "G_crumb"))
    card("H", "background", "prediction", "The tentative shorter-and-denser prediction",
         "Long mixing → shorter height + denser crumb?",
         "We tentatively expected longer mixing to produce shorter cupcakes with a denser crumb.",
         ["expectation"], details=[group("hypothesis", "Proposed explanation", [
             ("Gluten development is a possible explanation, not a measured mechanism.", ground_word("Gluten", "G_gluten"))])],
         terms=ground_word("crumb", "G_crumb"))
    card("M", "methods", "group", "A fair contest between two mixing times",
         "Prepare → mix → bake → assess",
         "The workflow holds preparation and baking conditions fixed while comparing two mixing durations.",
         ["batches", "mix", "bake", "measure"], children=["M_batch", "M_mix", "M_bake", "M_measure"], arrangement="sequence")
    card("M_batch", "methods", "method", "Prepare six independent batches",
         "3 batches/condition × 4 cupcakes/batch",
         "Each condition has three independently prepared batches and twelve cupcakes in total.",
         ["batches"], details=[group("batch-unit", "Replication and controls", [
             ("The batch is the independent preparation unit; cupcakes within a batch are subsamples.", []),
             ("Six batches and 24 cupcakes overall. Ingredients and ingredient amounts are identical across conditions.", [])])])
    card("M_mix", "methods", "method", "Change only the mixing duration",
         "After flour: 20 s or 120 s",
         "After adding flour, mix for twenty or one hundred and twenty seconds while keeping the other mixing conditions fixed.",
         ["mix"], details=[group("mix-controls", "Held the same", [
             ("Mixer setting, equipment and preceding preparation.", [])])])
    card("M_bake", "methods", "method", "Bake together, with randomized positions",
         "Equal portions + randomized oven positions",
         "Use equal portions, randomize oven positions across conditions, and keep baking and cooling conditions fixed.",
         ["bake"], details=[group("bake-settings", "Baking and cooling", [
             ("Bake at 180 °C for 20 minutes; cool for 15 minutes before assessment.", [])])])
    card("M_measure", "methods", "method", "Assess height and crumb separately",
         "Height in cm; crumb density on a 1–5 scale",
         "Average cupcake heights within each batch, then average batch means; describe crumb density on the illustrative scale.",
         ["measure"], details=[group("height-method", "Height", [
             ("Measure from the base to the highest point. Average four cupcakes within each batch, then the three batch means per condition.", [])]),
             group("crumb-method", "Illustrative crumb-density score", [
                 ("1 = airy; 5 = dense. Assigned condition-level scores, not six separate batch observations.", [])])],
         terms=ground_word("crumb", "G_crumb"))
    card("R", "results", "finding", "The long-mixing cakes are shorter and denser",
         "120 s vs 20 s: lower height + denser crumb",
         "The two observations jointly describe shorter, denser cupcakes after longer mixing.",
         ["height", "crumb"], children=["R_height", "R_crumb"], arrangement="independent",
         details=[group("result-status", "Status of the evidence", [
             ("Descriptive values; no p-values or claim of statistical significance.", [])])],
         terms=ground_word("crumb", "G_crumb"))
    card("R_height", "results", "finding", "Long-mixing mean height is 20% lower",
         "Height: 20 s (6.0 cm) > 120 s (4.8 cm)",
         "Mean height is 1.2 centimetres, or twenty percent, lower after long mixing relative to the short-mixing mean.",
         ["height", "reduction"], details=[group("height-values", "Batch means", [
             ("20 s mixing: 5.8, 6.0, 6.2 cm. Condition mean: 6.0 cm.", []),
             ("120 s mixing: 4.6, 4.8, 5.0 cm. Condition mean: 4.8 cm.", []),
             ("Three independent batch means per condition; individual cupcake heights are not supplied.", [])])])
    card("R_crumb", "results", "finding", "The long-mixing crumb gets the denser score",
         "Density: 20 s (2/5) < 120 s (4/5)",
         "The assigned crumb-density score is two after short mixing and four after long mixing on the illustrative one-to-five scale.",
         ["crumb", "measure"], details=[group("crumb-values", "Interpret the scale", [
             ("1 means airy and 5 means dense. These assigned condition-level scores have no supplied uncertainty estimate.", [])])])
    card("D_gluten", "discussion", "interpretation", "Gluten is a possibility, not the verdict",
         "Long mixing → gluten development? Not measured.",
         "Longer mixing may develop gluten and contribute to a denser texture, but this mechanism was not measured.",
         ["mechanism", "expectation"], terms=ground_word("gluten", "G_gluten"))
    card("D_limits", "discussion", "interpretation", "One imaginary recipe cannot speak for every cake",
         "One recipe; 3 independent batches/condition",
         "The comparison is limited to one fixed recipe and these conditions; it does not generalize to other recipes, mixers or ovens.",
         ["limits", "notice"], details=[group("limits", "What the demonstration does not establish", [
             ("Twelve cupcakes per condition are not twelve independent batches.", []),
             ("Assigned crumb scores have no uncertainty estimate. No statistical significance is asserted.", [])])])
    card("D_next", "discussion", "interpretation", "Next time, invite a real experiment",
         "New batches + repeatable crumb measures + gluten test",
         "A real follow-up would use new independent batches, repeatable crumb measurements, and direct gluten measurements to test the proposed mechanism.",
         ["next"], terms=[*ground_word("crumb", "G_crumb"), *ground_word("gluten", "G_gluten")])

    links, link_reviews = [], []
    def link(lid, a, b, relation, basis, refs, disposition="order", kind="reasoning"):
        links.append({"id": lid, "source": a, "target": b, "kind": kind, "direction": "directed",
                      "relation": relation, "basis": basis, "source_refs": refs,
                      "claim_ids": ["claim:" + a, "claim:" + b],
                      "source_semantic_refs": cards[a]["semantic_refs"], "target_semantic_refs": cards[b]["semantic_refs"]})
        link_reviews.append({"link_id": lid, "disposition": disposition, "basis": basis, "source_refs": refs})

    link("question-expectation", "Q", "H", "motivates", "Introduce the comparison before its tentative prediction.", ["question", "expectation"])
    link("question-design", "Q", "M", "frames", "The workflow implements the proposed mixing-duration comparison.", ["question", "batches", "mix"])
    link("hypothesis-design", "H", "M", "tested by", "The fictional comparison is designed to assess the proposed height and crumb outcomes.", ["expectation", "measure"])
    link("prepare-mix", "M_batch", "M_mix", "precedes", "Prepare independent batches before applying their mixing durations.", ["batches", "mix"], kind="procedure")
    link("mix-bake", "M_mix", "M_bake", "precedes", "Mixing precedes portioning and baking in the fictional workflow.", ["mix", "bake"], kind="procedure")
    link("bake-measure", "M_bake", "M_measure", "precedes", "Assess cooled cupcakes after the shared baking procedure.", ["bake", "measure"], kind="procedure")
    link("measure-height", "M_measure", "R_height", "produces", "The height summaries use the declared within-batch and across-batch averaging.", ["measure", "height"], kind="study")
    link("measure-crumb", "M_measure", "R_crumb", "produces", "The illustrative crumb finding uses the separately defined density scale.", ["measure", "crumb"], kind="study")
    link("height-summary", "R_height", "R", "supports", "The height finding supplies the shorter component of the combined statement.", ["height", "crumb"])
    link("crumb-summary", "R_crumb", "R", "supports", "The crumb finding supplies the denser component; it does not follow from height.", ["crumb"])
    link("summary-mechanism", "R", "D_gluten", "motivates possibility", "The combined observations motivate an explicitly unmeasured possible mechanism.", ["mechanism"])
    link("summary-limits", "R", "D_limits", "qualified by", "Interpret the combined outcome with its recipe, replication and fictional-data limits.", ["limits", "notice"])
    link("mechanism-next", "D_gluten", "D_next", "motivates test", "A proposed unmeasured mechanism motivates direct measurement in a real follow-up.", ["mechanism", "next"])
    link("limits-next", "D_limits", "D_next", "motivates follow-up", "The limited fictional comparison motivates new independent batches and repeatable assessments.", ["limits", "next"])
    link("mechanism-prediction", "D_gluten", "H", "revisits", "The discussion returns to the original tentative explanation; this is not forward precedence.", ["expectation", "mechanism"], "return")
    link("answer", "R", "Q", "answers", "The longer mixing condition produced shorter cupcakes with a denser crumb in the fictional comparison.", ["question","height","crumb"], "return")
    link("mechanism-crumb", "D_gluten", "R_crumb", "may explain", "The proposed gluten mechanism could account for the denser crumb. It was never measured.", ["mechanism","crumb"], "return")

    parts = ["background", "methods", "results", "discussion"]
    roots = {part: [cid for cid, c in cards.items() if c["part"] == part and not any(cid in p["children"] for p in cards.values())]
             for part in parts}
    introductions = {
        "background": "Could an overenthusiastic whisk change height and crumb? This study asks one narrow question.",
        "methods": "Six independent batches compare 20 s with 120 s mixing, with preparation and baking held the same.",
        "results": "Height means and assigned crumb scores jointly describe the long-mixing condition.",
        "discussion": "The gluten explanation remains unmeasured. Limits of replication and recipe motivate a real follow-up.",
    }
    blocks = [{"id": "block:" + part, "label": part.title(), "part": part, "order": i,
               "purpose": introductions[part], "roots": roots[part],
               "members": [cid for cid, c in cards.items() if c["part"] == part],
               "introduction": {"text": introductions[part], "card_ids": roots[part],
                                "source_refs": sorted({ref for cid in roots[part] for ref in cards[cid]["source_refs"]})}}
              for i, part in enumerate(parts)]
    review = {"version": "1.0.0", "cards": list(cards), "links": link_reviews,
              "scope_notes": {"family:M": "Four procedural steps; parent is a workflow heading.",
                              "family:R": "Height and crumb are parallel observations supporting the combined parent statement."}}
    ranked = compile_ranking(list(cards.values()), links, blocks, [], review)

    short = [Fraction("5.8"), Fraction("6.0"), Fraction("6.2")]
    long = [Fraction("4.6"), Fraction("4.8"), Fraction("5.0")]
    short_mean, long_mean = sum(short) / 3, sum(long) / 3
    assert short_mean == 6 and long_mean == Fraction("4.8")
    assert (short_mean - long_mean) / short_mean * 100 == 20
    expression = sources["reduction"]["text"]
    source_hash = digest(sources["reduction"])
    story = {"id": "height-reduction", "title": "How much lower is 4.8 than 6.0?",
             "purpose": "Express the height difference as a percentage of the short-mixing mean, the stated reference condition.",
             "steps": [{"id": "relative-drop", "semantic_refs": cards["R_height"]["title_semantic_refs"],
                        "source_ref": "reduction", "source_sha256": source_hash,
                        "inputs": "H_short = 6.0 cm and H_long = 4.8 cm, the means of three invented batch means per condition.",
                        "operation": "Subtract the long-mixing mean from the short-mixing mean, divide by the short-mixing mean, then multiply by 100.",
                        "output_meaning": "The long-mixing mean is 20% lower relative to the short-mixing mean. This is a descriptive difference, not a significance test.",
                        "example": "The gap is 1.2 cm. Dividing 1.2 by the 6.0 cm reference gives 0.20; multiplying by 100 gives 20%.",
                        "symbols": [{"symbol": "r", "meaning": "Percentage reduction relative to short mixing; displayed alias for Reduction (%) in the source."},
                                    {"symbol": "H_s", "meaning": "Mean height after 20 s mixing (cm); displayed alias for H_short in the source."},
                                    {"symbol": "H_l", "meaning": "Mean height after 120 s mixing (cm); displayed alias for H_long in the source."}],
                        "display_math": {"latex": r"\begin{aligned}r&=\frac{H_s-H_l}{H_s}\times100\\&=\frac{6.0-4.8}{6.0}\times100\\&=20\%\end{aligned}",
                                         "placement": "detail", "review": {"status": "accepted", "source_sha256": source_hash,
                                             "expression_sha256": sha256(expression.encode("utf-8")).hexdigest(),
                                             "note": "Display-only equivalence checked: r denotes source Reduction (%), and H_s/H_l denote H_short/H_long. The reference denominator, subtraction, multiplication and result are unchanged. This is not scientific-study acceptance."}}}]}
    grounds = [
        {"ground_id": "G_gluten", "name": "Gluten", "definition": "A protein network that can form when wheat flour is hydrated and mixed.",
         "definition_refs": [], "source_refs": ["expectation"], "reading_help": {"explanation": "It can affect the structure and texture of dough or batter. This example does not measure its development."}},
        {"ground_id": "G_crumb", "name": "Crumb", "definition": "The interior texture of a baked product, distinct from its outer crust.",
         "definition_refs": [], "source_refs": ["measure"]},
    ]
    cards, stories, _ = compile_equations([story], cards, sources,
                                         {tuple(ref) for card in cards.values() for ref in card["semantic_refs"]},
                                         {g["ground_id"]: g for g in grounds})
    reading = {"format": "diana.reading-map", "version": "0.1.0",
               "paper": {"id": "cake-mixing-demo", "title": TITLE, "subtitle": "Entirely invented data • no experiment performed"},
               "cards": list(cards.values()), "links": links, "grounds": grounds, "equation_stories": stories,
               "sources": [{"block_id": row["id"], "text": row["text"], "pages": row["pages"]} for row in source["blocks"]],
               "claims": [{"id": "claim:" + cid, "original": card["natural"], "section": card["part"],
                           "block_id": card["source_refs"][0], "source_refs": card["source_refs"], "card_ids": [cid]}
                          for cid, card in cards.items()],
               "roots": roots, "overview": ["Q", "H", "M", "R", "D_gluten", "D_limits", "D_next"],
               "view_blocks": blocks, "navigation": {"version": "1.0.0"}, "rank_review": review, **ranked,
               "issues": [], "provenance": {"kind": "hand_authored_fictional_demonstration", "fictional_data": True,
                                             "source_sha256": digest(source), "extraction_benchmark": False,
                                             "note": "Original invented source and demonstration map; no accepted extraction pipeline or real experiment is claimed."}}
    apply_grammar(cards, links)
    reading["diana_version"] = 2
    reading.update(statement_grammar=2, verbs={})
    add_ground_tree(reading)
    validate_map(reading)
    HERE.mkdir(parents=True, exist_ok=True)
    (HERE / "source.md").write_text(source_markdown, encoding="utf-8", newline="\n")
    (HERE / "source.json").write_bytes(encoded(source))
    (HERE / "cake.reading.json").write_bytes(encoded(reading))
    print(json.dumps({"source_words": len(source_markdown.split()), "cards": len(cards), "links": len(links),
                      "equation_stories": len(stories), "fictional": True}))


if __name__ == "__main__":
    build()
