"""Lay out recorded CAD renders and index their original build artifacts."""

from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
import shutil

from PIL import Image, ImageDraw, ImageFont, ImageOps

from views3d.artifacts import digest


@dataclass(frozen=True)
class Panel:
    title: str
    source: Path | None
    note: str = ""


def sheet(path, title, panels, columns=3, image_size=(405,260)):
    width,height = image_size
    gap = 16
    header = 64
    card_height = height+68
    rows = (len(panels)+columns-1)//columns
    canvas = Image.new("RGB",(gap+(width+gap)*columns,header+rows*(card_height+gap)),"#edf1f5")
    draw = ImageDraw.Draw(canvas)
    heading, label, caption = (ImageFont.load_default(size=size) for size in (29,18,15))
    draw.text((gap,17),title,font=heading,fill="#142332")
    for index,panel in enumerate(panels):
        row,column = divmod(index,columns)
        x,y = gap+column*(width+gap),header+row*(card_height+gap)
        draw.rectangle((x,y,x+width-1,y+card_height-1),fill="white")
        draw.text((x+10,y+9),panel.title,font=label,fill="#142332")
        body_y = y+36
        if panel.source is None:
            draw.rectangle((x+8,body_y,x+width-9,body_y+height-1),fill="#f5f7fa")
            draw.text((x+width//2,body_y+height//2),"No selected CAD render",anchor="mm",font=label,fill="#536777")
        else:
            with Image.open(panel.source) as source:
                photo = ImageOps.contain(source.convert("RGB"),(width-16,height),Image.Resampling.LANCZOS)
                canvas.paste(photo,(x+(width-photo.width)//2,body_y+(height-photo.height)//2))
        draw.text((x+10,y+height+43),panel.note,font=caption,fill="#41586b")
    canvas.save(path,quality=91,optimize=True,subsampling=0)


def trial_folder(root, row):
    return root/f"{row['route']}-{row['model'].replace(':','-')}-{row['run']:02}"


def selected_attempt(root, row):
    best = row.get("controller",{}).get("best_attempt")
    if best is None:
        return None
    return trial_folder(root,row)/"jobs"/row["job"]/"attempts"/f"{best:03}"


def matrix_panels(root, runs, scores):
    cad, overlays = [], []
    exact_scores = {(score["route"],score["model"],score["run"]):score for score in scores}
    for row in runs:
        key = row["route"],row["model"],row["run"]
        title = f"{row['route'].upper()} {row['model']} / run {row['run']}"
        attempt = selected_attempt(root,row)
        coverage = exact_scores.get(key,{}).get("coverage")
        if attempt is None:
            note = "Request timed out" if row.get("failure_type")=="TimeoutError" else "CAD candidate unavailable"
        else:
            note = f"Attempt {int(attempt.name)} | {row['solid_count']} solids"
            if coverage is not None:
                note += f" | {coverage:.1%} fixed coverage"
        cad.append(Panel(title,attempt/"renders/isometric.png" if attempt else None,note))
        overlays.append(Panel(title,attempt/"renders/img1_comparison.png" if attempt else None,note))
    return cad,overlays


def artifact_index(path, results, originals, matrix, runs, followup):
    lines = ["# Build artifact index", "",
             "Paths in this index are relative to the extracted full benchmark evidence ZIP. "
             "Each trial’s `jobs/<job-id>/views3d-evidence.zip` includes its exact inputs and history. "
             "`attempts/<number>/cad/` contains the build files "
             "when CAD construction reached that stage. `renders/` contains the valid CAD projections.", "",
             "## Offline regressions", "",
             "| Track | Job replay ZIP | Selected build folder |", "| --- | --- | --- |"]
    for title,attempt in originals:
        job = attempt.parent.parent.relative_to(results)
        lines.append(f"| {title} | `{job}/views3d-evidence.zip` | `{attempt.relative_to(results)}/cad/` |")
    lines.extend(["", "## Local model trials", "", "Each row points to the recorded run and its selected build.", "",
                  "| Route and model | Run | Evidence directory | Selected build under that directory |",
                  "| --- | ---: | --- | --- |"])
    trials = [(matrix,row) for row in runs]
    trials.extend((results/"longer-budget",row) for row in followup)
    for parent,row in trials:
        folder = trial_folder(parent,row)
        attempt = selected_attempt(parent,row)
        relative = f"`{attempt.relative_to(folder)}/cad/`" if attempt else "—"
        route = f"{row['route']} `{row['model']}`"
        lines.append(f"| {route} | {row['run']} | `{folder.relative_to(results)}/` | {relative} |")
    path.write_text("\n".join(lines)+"\n",encoding="utf-8")


def build_assets(output, results, matrix, arm, straight, synthetic, runs, order, independent, followup):
    output.mkdir(parents=True,exist_ok=True)
    regression = results/"regression-final"
    reference = results/"visual-reference"
    photo = arm.parent.parent/"images/originals/img1.webp"
    new_iso = arm/"renders/isometric.png"
    products = {}

    comparison = [Panel("Source photograph",photo,"Four instances of the same armchair")]
    old_iso = reference/"curved-armchair-render.png"
    if old_iso.exists():
        comparison.append(Panel("Supplied historical reconstruction",old_iso,"Historical CAD render from the handoff"))
    comparison.append(Panel("views3d rebuild of historical design",new_iso,"Ported template and annotated inputs"))
    products["armchair-comparison.jpg"] = ("Original photo and curved-armchair reconstructions",comparison,len(comparison),(420,310))

    projections = [Panel("views3d photo overlay",arm/"renders/img1_comparison.png","Current fitted poses and projected CAD")]
    old_overlay = reference/"curved-armchair-reprojection.png"
    if old_overlay.exists():
        projections.insert(0,Panel("Supplied historical reprojection",old_overlay,"Historical overlay from the handoff"))
    products["armchair-overlays.jpg"] = ("Curved armchair overlay comparison",projections,len(projections),(640,465))
    products["armchair-standard-views.jpg"] = ("views3d standard views | historical template rebuild",
        [Panel(title,arm/f"renders/{name}.png") for title,name in
         (("Front","front"),("Side","side"),("Rear","rear"),("Isometric","isometric"))],4,(310,245))
    products["other-regressions.jpg"] = ("Straight-chair and multi-view bracket regressions",[
        Panel("Generated straight-chair source",straight.parent.parent/"images/originals/img1.png"),
        Panel("Straight-chair CAD",straight/"renders/isometric.png"),
        Panel("Straight-chair photo overlay",straight/"renders/img1_comparison.png"),
        Panel("Bracket, held-out camera input",regression/"synthetic/img3.png"),
        Panel("Recovered bracket CAD",synthetic/"renders/isometric.png"),
        Panel("Bracket, fitting view 2 overlay",synthetic/"renders/img2_comparison.png"),
    ],3,(405,300))

    grouped = defaultdict(list)
    for row in runs:
        grouped[row["route"],row["model"]].append(row)
    ordered = [row for key in order for row in sorted(grouped[key],key=lambda row:row["run"])]
    if ordered:
        cad,overlays = matrix_panels(matrix,ordered,independent.get("runs",[]))
        products["blind-cad.jpg"] = ("Blind local model trials | saved isometric CAD",cad,3,(405,246))
        products["blind-overlays.jpg"] = ("Blind local model trials | saved photo overlays",overlays,3,(405,290))

    same_muse_build = False
    if followup:
        longer = followup[0]
        key = longer["route"],longer["model"],longer["run"]
        original = next(row for row in runs if (row["route"],row["model"],row["run"])==key)
        short_attempt = selected_attempt(matrix,original)
        long_attempt = selected_attempt(results/"longer-budget",longer)
        same_muse_build = bool(short_attempt and long_attempt and all(
            digest(short_attempt/name)==digest(long_attempt/name)
            for name in ("fit.json","cad/mesh.json","renders/img1_comparison.png")))
        short_note = "Original standard-view camera" if same_muse_build else "Original protocol"
        long_note = "Updated standard-view camera" if same_muse_build else "Longer-budget pilot"
        products["muse-deadline-comparison.jpg"] = ("Muse GPU | original and longer deadline",[
            Panel("360 s deadline / saved CAD",short_attempt/"renders/isometric.png" if short_attempt else None,short_note),
            Panel("900 s deadline / saved CAD",long_attempt/"renders/isometric.png" if long_attempt else None,long_note),
            Panel("Original protocol / photo overlay",short_attempt/"renders/img1_comparison.png" if short_attempt else None),
            Panel("Longer-budget pilot / photo overlay",long_attempt/"renders/img1_comparison.png" if long_attempt else None),
        ],2,(620,420))

    provenance = ["# Visual source index", "", "The sheets resize and label recorded images. Source paths are relative to the full benchmark evidence ZIP."]
    for name,(title,panels,columns,size) in products.items():
        sheet(output/name,title,panels,columns,size)
        provenance.extend(["",f"## {name}",""])
        for panel in panels:
            source = f"`{panel.source.relative_to(results)}`" if panel.source else "No selected CAD render"
            provenance.append(f"- {panel.title} — {source}")
    (output/"visual-source-index.md").write_text("\n".join(provenance)+"\n",encoding="utf-8")
    originals = [("Curved armchair",arm),("Straight chair",straight),("Synthetic bracket",synthetic)]
    artifact_index(output/"artifact-index.md",results,originals,matrix,ordered,followup)
    for extension in ("FCStd","step","stl"):
        shutil.copyfile(arm/f"cad/design.{extension}",output/f"curved-armchair.{extension}")
    names = [*products,"visual-source-index.md","artifact-index.md","curved-armchair.FCStd","curved-armchair.step","curved-armchair.stl"]
    proof = results/"armchair-provenance/provenance.json"
    if proof.exists():
        for source,name in ((proof,"armchair-provenance.json"),
                            (results/"armchair-provenance.log","armchair-provenance.log")):
            shutil.copyfile(source,output/name)
            names.append(name)
    (output/"SHA256SUMS").write_text("".join(f"{digest(output/name)}  {name}\n" for name in sorted(names)),encoding="utf-8")
    return set(products),same_muse_build
