#!/usr/bin/env python3
"""Generate and run a clearly labeled synthetic interface example for template adaptation."""
from __future__ import annotations

import json
import struct
import subprocess
import sys
import tempfile
import zipfile
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from lib.ooxml import build_deck, minimal_base  # noqa: E402


def png(path: Path, width: int = 160, height: int = 90) -> None:
    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    scanlines = b"".join(b"\x00" + bytes([0, 114, 178] * width) for _ in range(height))
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)) +
                     chunk(b"IDAT", zlib.compress(scanlines)) + chunk(b"IEND", b""))


def main() -> None:
    demo_root = Path(tempfile.mkdtemp(prefix="q9-synthetic-template-demo-"))
    input_dir = demo_root / "input"
    input_dir.mkdir()
    source_file = input_dir / "synthetic_source.md"
    source_file.write_text((ROOT / "examples" / "synthetic_source.md").read_text(encoding="utf-8"), encoding="utf-8")
    target_deck = input_dir / "target_template.pptx"
    minimal_base(target_deck)
    # Differentiate the target theme accent from the starting deck without storing a binary fixture.
    with zipfile.ZipFile(target_deck) as archive:
        pkg_parts = {part_name: archive.read(part_name) for part_name in archive.namelist() if not part_name.endswith("/")}
    for part_name, payload in list(pkg_parts.items()):
        if part_name.startswith("ppt/theme/"):
            pkg_parts[part_name] = payload.replace(b"4472C4", b"0072B2")
    with zipfile.ZipFile(target_deck, "w", zipfile.ZIP_DEFLATED) as archive:
        for part_name, payload in pkg_parts.items():
            archive.writestr(part_name, payload)
    fixture_image = demo_root / "synthetic-pixel-fixture.png"
    png(fixture_image)
    pages = [
        {"id": "p01", "role": "title", "title": "Synthetic template adaptation example", "body": [],
         "claim": "Synthetic template adaptation example", "notes": "Introduce the interface fixture and state that it contains no research finding.",
         "seconds": 60, "evidence": [{"source": str(source_file), "page": 1, "quote": "The synthetic example asks whether a template adapter can preserve a six-slide narrative while changing the master."}]},
        {"id": "p02", "role": "question", "title": "Research question and scope", "body": ["Preserve a six-slide narrative while changing the master; report no scientific finding."],
         "claim": "The fixture tests narrative preservation only", "notes": "Clarify the mechanical question and explicitly exclude scientific interpretation.",
         "seconds": 60, "evidence": [{"source": str(source_file), "page": 1, "quote": "The synthetic example asks whether a template adapter can preserve a six-slide narrative while changing the master. The example reports no scientific finding."}]},
        {"id": "p03", "role": "method", "title": "Methods and editable object mapping", "body": ["Import editable text and one 160 by 90 pixel test image; bind slides to target layouts."],
         "claim": "The fixture imports editable objects", "notes": "Point to the object-mapping operation and explain that the image dimensions only describe the fixture.",
         "seconds": 60, "evidence": [{"source": str(source_file), "page": 1, "quote": "The fixture imports editable text and one 160 by 90 pixel test image, then binds each slide to a target layout. The numbers 160 and 90 describe only the synthetic image dimensions."}]},
        {"id": "p04", "role": "result", "title": "Results: six-slide interface check", "body": ["Expected interface output: 6 slides with a 6 minute timing allocation."],
         "claim": "Six slides exercise the interface checks", "notes": "Distinguish expected fixture counts from measured scientific or benchmark performance.",
         "seconds": 60, "evidence": [{"source": str(source_file), "page": 1, "quote": "In this fixture, the expected output contains 6 slides and a 6 minute timing allocation. These values test interface checks and are not performance measurements."}], "visual": {"path": str(fixture_image)}},
        {"id": "p05", "role": "limitation", "title": "Limitations of the fixture", "body": ["Animations, SmartArt, embedded third-party objects and scientific correctness are outside this test."],
         "claim": "The fixture has a narrow verification boundary", "notes": "State the untested behaviors before drawing any conclusion about general presentation quality.",
         "seconds": 60, "evidence": [{"source": str(source_file), "page": 1, "quote": "The fixture does not test animations, SmartArt, embedded third-party objects or scientific correctness. It cannot establish real presentation quality."}]},
        {"id": "p06", "role": "conclusion", "title": "Conclusion and verification boundary", "body": ["The example demonstrates file mechanics and evidence mapping only; all content is synthetic."],
         "claim": "Only interface mechanics are demonstrated", "notes": "Close by repeating the synthetic status and identifying the final visual review as a separate required step.",
         "seconds": 60, "evidence": [{"source": str(source_file), "page": 1, "quote": "The example demonstrates only repeatable file mechanics and evidence mapping. All content is synthetic and must not be cited as research."}]},
    ]
    starting_deck = input_dir / "starting_deck.pptx"
    build_deck(str(target_deck), pages, {"p04": str(fixture_image)}, starting_deck, work_dir=str(demo_root))
    case_spec = {"case_id": "synthetic-template-demo", "title": "Synthetic template adaptation",
            "slide_count": 6, "duration_seconds": 360,
            "template": "target_template.pptx", "starting_deck": "starting_deck.pptx", "source": "synthetic_source.md",
            "output_contract": {"type": "object", "required": ["editable_deck", "layout_map", "evidence", "slide_count", "verification"],
                                "properties": {"editable_deck": {"type": "string", "description": "PPTX file path"},
                                               "layout_map": {"type": "string", "description": "Layout mapping file path"},
                                               "evidence": {"type": "array"}, "slide_count": {"type": "integer"},
                                               "verification": {"type": "array"}}}}
    (input_dir / "case.json").write_text(json.dumps(case_spec, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (input_dir / "task.md").write_text("Exactly 6 slides in exactly 6 minutes. Apply target_template.pptx to starting_deck.pptx; retain synthetic evidence and native notes.\n", encoding="utf-8")
    out_dir, work_dir = demo_root / "output", demo_root / "work"
    common_args = ["--case", str(input_dir / "case.json"), "--out", str(out_dir), "--work", str(work_dir)]
    subprocess.run([sys.executable, str(ROOT / "run.py"), "prepare", *common_args], check=True)
    subprocess.run([sys.executable, str(ROOT / "run.py"), "build", *common_args, "--pages", str(work_dir / "pages.json")], check=True)
    print(json.dumps({"example": "synthetic only", "directory": str(demo_root), "result": json.loads((out_dir / "result.json").read_text(encoding="utf-8"))["case_status"],
                      "next": "Open every final PNG and native notes, then run review as documented in examples/README.md."}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
