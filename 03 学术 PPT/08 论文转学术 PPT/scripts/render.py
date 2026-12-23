"""Export the final PPTX via an Office renderer, then inspect and rasterize the resulting PDF."""
import argparse
import json
import os
import platform
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pymupdf
from PIL import Image, ImageChops
from pptx import Presentation

from objects import sha
from staging import staging_dir


def configured_export(deck, folder, config_file):
    config_raw = Path(config_file).read_bytes()
    config_data = json.loads(config_raw.decode("utf-8-sig"))
    argv = config_data["argv"]
    if not isinstance(argv, list) or not argv or not all(isinstance(arg, str) and arg for arg in argv):
        raise ValueError("renderer config needs argv as a nonempty array of command arguments")
    placeholders = {field for arg in argv for field in re.findall(r"\{(input|output|outdir)\}", arg)}
    if "input" not in placeholders or not placeholders.intersection({"output", "outdir"}):
        raise ValueError("renderer argv needs {input} and either {output} or {outdir}")
    target_pdf = folder / (deck.stem + ".pdf")
    replacements = {"{input}": str(deck), "{output}": str(target_pdf), "{outdir}": str(folder)}
    command = [re.sub(r"\{(?:input|output|outdir)\}", lambda match: replacements[match[0]], arg) for arg in argv]
    proc = subprocess.run(command, capture_output=True, text=True, errors="replace", timeout=150)
    if proc.returncode or not target_pdf.is_file():
        detail = (proc.stderr or proc.stdout).strip()
        raise RuntimeError(f"{command[0]} returned {proc.returncode}, expected {target_pdf.name}. {detail}")
    renderer_info = {"renderer": config_data.get("name") or Path(command[0]).name,
                     "renderer_executable": command[0], "renderer_config_sha256": sha(config_raw)}
    return renderer_info, target_pdf


def export(deck, folder, renderer, config_file=None):
    if renderer == "auto":
        config_file = config_file or os.environ.get("PPT_RENDERER_CONFIG")
        if config_file:
            return configured_export(deck, folder, config_file)
    binary = os.environ.get("SOFFICE") or shutil.which("soffice") or shutil.which("libreoffice")
    if renderer == "libreoffice" or (renderer == "auto" and binary):
        if not binary:
            raise RuntimeError("LibreOffice unavailable; set SOFFICE to its executable")
        profile = (folder/"lo-profile").as_uri()
        cmd = [binary,f"-env:UserInstallation={profile}","--headless","--convert-to","pdf:impress_pdf_Export",
               "--outdir",str(folder),str(deck)]
        result = subprocess.run(cmd,capture_output=True,text=True,errors="replace",timeout=150)
        if result.returncode or not (folder/(deck.stem+".pdf")).is_file():
            raise RuntimeError((result.stdout+" "+result.stderr).strip() or "no PDF from LibreOffice")
        return {"renderer": "LibreOffice"}, folder/(deck.stem+".pdf")
    if platform.system() != "Windows":
        raise RuntimeError("no Office renderer; set --renderer-config to the case converter's argv file or install LibreOffice Impress")
    # Isolate COM automation in a short-lived worker that closes only the deck it opens.
    target_pdf = folder/(deck.stem+".pdf")
    worker_proc = subprocess.run([sys.executable,"-B",__file__,"--powerpoint-worker",str(deck),str(target_pdf)],
                                 capture_output=True,text=True,errors="replace",timeout=150)
    if worker_proc.returncode or not target_pdf.is_file():
        raise RuntimeError(worker_proc.stderr.strip() or "PowerPoint did not export a PDF")
    return {"renderer": "Microsoft PowerPoint "+worker_proc.stdout.strip()},target_pdf


def ppt_worker(deck, target):
    import win32com.client
    app = win32com.client.DispatchEx("PowerPoint.Application")
    presentation = app.Presentations.Open(str(deck),-1,0,0)
    try:
        presentation.SaveAs(str(target),32)
        print(app.Version)
    finally:
        presentation.Close()


def compact(text):
    return re.sub(r"\s+", "", text).casefold()


def hints(slide):
    for shape in slide.shapes:
        if shape.has_text_frame:
            yield from (p.text for p in shape.text_frame.paragraphs if p.text.strip())
        if shape.has_table:
            yield from (c.text for c in shape.table.iter_cells() if c.text.strip())


def pixels(page):
    pix = page.get_pixmap(matrix=pymupdf.Matrix(1.5,1.5),colorspace=pymupdf.csRGB,alpha=False)
    return Image.frombytes("RGB",(pix.width,pix.height),pix.samples)


def font_name(name):
    # Some PDF writers embed UTF-8 bytes inside PDF name tokens that readers decode as Latin-1.
    try:
        return name.encode("latin1").decode("utf-8")
    except UnicodeError:
        return name


def family_key(name):
    normalized = compact(name.split("+")[-1]).replace("-","")
    for native, english in (("微软雅黑","microsoftyahei"),("宋体","simsun"),("黑体","simhei")):
        normalized = normalized.replace(native,english)
    return normalized


def report_pages(deck, pdf, stage, baseline, expected_fonts):
    prs = Presentation(deck)
    page_reports = []
    with pymupdf.open(pdf) as document:
        if not document.is_pdf:
            raise ValueError("renderer output is not a PDF")
        if len(document) != len(prs.slides):
            raise ValueError("PDF page count differs from PPTX; check hidden slides and export settings")
        if baseline is not None and len(baseline) != len(document):
            raise ValueError("pixel comparison requires the same page order and count")
        for page_no,(page,slide) in enumerate(zip(document,prs.slides),1):
            rendered = pixels(page)
            filename = f"slide-{page_no:03d}.png"
            rendered.save(stage/filename)
            page_text = page.get_text()
            fonts = sorted({font_name(entry[3]) for entry in page.get_fonts()})
            flat_text = compact(page_text)
            warnings = []
            if not rendered.getbbox() or all(lo==hi for lo,hi in rendered.getextrema()):
                warnings.append("uniform page")
            if "\ufffd" in page_text:
                warnings.append("replacement character in PDF text")
            expected_size = [prs.slide_width/12700,prs.slide_height/12700]
            if any(abs(actual-expected)>1 for actual,expected in zip((page.rect.width,page.rect.height),expected_size)):
                warnings.append("PDF slide size differs from PPTX by more than 1 pt")
            entry = {"page": page_no, "png": filename,"pixel_size":list(rendered.size),"pdf_fonts":fonts,
                     "text_to_review":[s for s in hints(slide) if compact(s) not in flat_text],"warnings":warnings}
            entry["text_box_review"] = []
            for shape in slide.shapes:
                if shape.has_text_frame and shape.text.strip() and shape.rotation == 0:
                    x,y,w,h = [v/12700 for v in (shape.left,shape.top,shape.width,shape.height)]
                    rect = pymupdf.Rect(x-3,y-3,x+w+3,y+h+3)
                    if compact(shape.text) not in compact(page.get_textbox(rect)):
                        entry["text_box_review"].append(shape.shape_id)
            if baseline is not None:
                prev_img = pixels(baseline[page_no-1])
                if prev_img.size == rendered.size:
                    diff_bbox = ImageChops.difference(rendered,prev_img).getbbox()
                    entry["pixel_difference_bbox"] = list(diff_bbox) if diff_bbox else None
                else:
                    warnings.append("baseline page dimensions changed")
            page_reports.append(entry)
    used_families = [family_key(font) for entry in page_reports for font in entry["pdf_fonts"]]
    missing = [font for font in expected_fonts if not any(family_key(font) in fam for fam in used_families)]
    return {"pages":page_reports, "requested_fonts_absent_from_pdf":missing}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("deck",type=Path)
    parser.add_argument("out",type=Path)
    engines = parser.add_mutually_exclusive_group()
    engines.add_argument("--renderer",choices=["auto","libreoffice","powerpoint"],default="auto")
    engines.add_argument("--renderer-config",type=Path,help="JSON file describing the case-provided PPTX to PDF command")
    parser.add_argument("--baseline-pdf",type=Path)
    parser.add_argument("--expect-font",action="append",default=[])
    args = parser.parse_args()
    if args.out.exists():
        raise FileExistsError("choose a new preview directory")
    with staging_dir(args.out.parent) as folder:
        stage = folder/"ready"
        stage.mkdir()
        engine,pdf = export(args.deck.resolve(),folder,args.renderer,args.renderer_config)
        baseline = pymupdf.open(args.baseline_pdf) if args.baseline_pdf else None
        try:
            record = report_pages(args.deck,pdf,stage,baseline,args.expect_font)
        finally:
            if baseline is not None:
                baseline.close()
        shutil.copyfile(pdf,stage/"slides.pdf")
        record.update(engine,pptx_sha256=sha(args.deck.read_bytes()),pdf_sha256=sha(pdf.read_bytes()),
                      baseline_pdf_sha256=sha(args.baseline_pdf.read_bytes()) if args.baseline_pdf else None)
        (stage/"render.json").write_text(json.dumps(record,indent=2,ensure_ascii=False),encoding="utf-8")
        stage.rename(args.out)
    print(args.out/"render.json")


if __name__ == "__main__":
    try:
        if sys.argv[1:2] == ["--powerpoint-worker"]:
            ppt_worker(Path(sys.argv[2]), Path(sys.argv[3]))
        else:
            main()
    except Exception as exc:
        sys.exit(f"{type(exc).__name__}: {exc}")
