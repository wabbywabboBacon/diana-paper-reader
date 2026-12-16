#!/usr/bin/env python3
"""Diana local pipeline commands. Models author/review; this CLI moves exact records."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from pipeline import agent_inputs, common, native, runtime
else:
    from . import agent_inputs, common, native, runtime


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skills-root", type=Path, default=Path(__file__).resolve().parent.parent / "skills")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init").add_argument("run", type=Path)
    item = sub.add_parser("scope", help="bind exhaustive source-block selection")
    item.add_argument("--run", type=Path, required=True)
    item.add_argument("--source", type=Path, required=True)
    item.add_argument("--declaration", type=Path, required=True)
    for command in ("prepare", "compile"):
        item = sub.add_parser(command)
        item.add_argument("stage", choices=runtime.STAGES)
        item.add_argument("--run", type=Path, required=True)
        item.add_argument("--claims-candidate", help="03a-local only: exact current02 candidate for joint review")
        item.add_argument("--input", action="append", default=[], metavar="NAME=PATH")
        if command == "compile":
            item.add_argument("--draft", type=Path, required=True)
            item.add_argument("--prepared", type=Path)
            item.add_argument("--paper-type", choices=("research", "review"), default="research")
    item = sub.add_parser("native", help="invoke an existing stage command with its unchanged arguments")
    item.add_argument("stage", choices=native.SCRIPTS)
    item.add_argument("arguments", nargs=argparse.REMAINDER)
    item = sub.add_parser("register-source")
    item.add_argument("--run", required=True, type=Path)
    item.add_argument("--source-run", required=True, type=Path)
    item = sub.add_parser("status")
    item.add_argument("run", type=Path)
    item = sub.add_parser("resume")
    item.add_argument("run", type=Path)
    item.add_argument("--execute", action="store_true", help="retry saved interrupted or failed compile recipes")
    item.add_argument("--stage", choices=runtime.STAGES)
    item = sub.add_parser("accept")
    item.add_argument("stage", choices=runtime.STAGES)
    item.add_argument("--run", type=Path, required=True)
    item.add_argument("--review", type=Path, required=True)
    item.add_argument("--structure-review", type=Path, help="Stage 05 placement and overview audit sidecar")
    item = sub.add_parser("export-html", help="preload a reading map in a standalone offline reader")
    item.add_argument("--data", type=Path, required=True, help="paper.reading.json")
    item.add_argument("--output", type=Path, required=True, help="new .html file")
    item = sub.add_parser("lookup")
    item.add_argument("file", type=Path)
    item.add_argument("id")
    item = sub.add_parser("review-plan")
    item.add_argument("stage", choices=runtime.STAGES)
    item.add_argument("--run", required=True, type=Path)
    item.add_argument("--output", type=Path)
    item = sub.add_parser('decode-packet')
    item.add_argument('file', type=Path)
    item.add_argument('--output', type=Path, required=True)
    item = sub.add_parser("span")
    item.add_argument("file", type=Path)
    item.add_argument("id")
    item.add_argument("text")
    item.add_argument("--occurrence", type=int)
    item = sub.add_parser("correct")
    item.add_argument("authored", type=Path)
    item.add_argument("correction", type=Path)
    item.add_argument("--output", required=True, type=Path)
    item = sub.add_parser("impact")
    item.add_argument("run", type=Path)
    item.add_argument("ids", nargs="+")
    item.add_argument("--effect", choices=("meaning", "structure", "wording", "mechanical"), default="meaning")
    args = parser.parse_args(argv)
    try:
        if args.command == "init":
            result = runtime.init(args.run)
        elif args.command == "scope":
            result = runtime.set_scope(args.run, args.source, args.declaration, args.skills_root)
        elif args.command in ("prepare", "compile"):
            paths = runtime.paths_for(args.run, args.input)
            if args.command == "prepare":
                result = runtime.prepare(args.run, args.stage, paths, args.skills_root, args.claims_candidate)
            else:
                result = runtime.compile_run(args.run, args.stage, paths, args.draft, args.skills_root,
                                             args.prepared, args.paper_type, args.claims_candidate)
        elif args.command == "native":
            arguments = args.arguments[1:] if args.arguments[:1] == ["--"] else args.arguments
            return native.invoke(args.skills_root, args.stage, arguments)
        elif args.command == "register-source":
            result = runtime.register_source(args.run, args.source_run, args.skills_root)
        elif args.command == "status":
            result = runtime.status(args.run, args.skills_root)
        elif args.command == "resume":
            result = runtime.resume(args.run, args.skills_root, stage=args.stage, execute=args.execute)
        elif args.command == "accept":
            result = runtime.accept(args.run, args.stage, args.review, args.skills_root,
                                    structure_review=args.structure_review)
        elif args.command == "export-html":
            result = runtime.export_html(args.data, args.output, args.skills_root)
        elif args.command == "lookup":
            value = common.load(args.file)
            if isinstance(value, dict) and value.get('format') == agent_inputs.PACKET_FORMAT:
                value = agent_inputs.decode_packet(value)
            result = common.lookup(value, args.id)
        elif args.command == 'decode-packet':
            if args.output.exists():
                raise ValueError('decoded packet output must be a new file')
            value = agent_inputs.decode_packet(common.load(args.file))
            common.write(args.output, value)
            result = {'output': str(args.output), 'sha256': common.file_hash(args.output)}
        elif args.command == "review-plan":
            result = runtime.review_plan(args.run, args.stage, args.skills_root)
            plan_hash = common.digest(result)
            if args.output:
                if args.output.exists():
                    raise ValueError('review plan output must be a new file')
                common.write(args.output, result)
                result = {'output': str(args.output), 'plan_sha256': plan_hash,
                          'mode': result['mode'], 'reasons': result['reasons'],
                          'review_required': len(result.get('review_required', [])),
                          'reusable': len(result.get('reusable', []))}
            else:
                result = {**result, 'plan_sha256': plan_hash}
        elif args.command == "span":
            matches = [r for r in common.records(common.load(args.file)) if args.id in (r["id"], r["qualified_id"])]
            if len(matches) != 1:
                raise ValueError("span needs one exact source/claim ID; qualify duplicate IDs")
            row = matches[0]["record"]
            text = next((row[k] for k in ("text", "original", "natural") if isinstance(row.get(k), str)), None)
            result = common.span(text, args.text, args.occurrence)
        elif args.command == "correct":
            if args.output.exists() or args.output.resolve() in (args.authored.resolve(), args.correction.resolve()):
                raise ValueError("correction output must be a new file")
            output, result = common.corrected(common.load(args.authored), common.load(args.correction), common.file_hash(args.authored))
            common.write(args.output, output)
            common.write(args.output.with_name(args.output.name + ".changes.json"), result)
            result.update({"output": str(args.output), "sha256": common.file_hash(args.output)})
        elif args.command == "impact":
            result = runtime.impact(args.run, args.ids, args.effect)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (ValueError, KeyError, TypeError, OSError) as exc:
        print(json.dumps({"status": "FAIL", "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
