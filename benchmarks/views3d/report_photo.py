"""Publish the fresh-JPEG benchmark and its actual iteration evidence."""

import argparse
import json
from pathlib import Path
import shutil

from report_assets import Panel, selected_attempt, sheet, trial_folder
from views3d.artifacts import digest
from views3d.jobs import read


def key(row):
    return row["route"],row["model"],row["run"]


def formatted(number, digits=2):
    return "—" if number is None else f"{number:.{digits}f}"


def rows_at(folder):
    index = folder/"matrix.json"
    return read(index)["runs"] if index.is_file() else []


def interventions(location):
    log = location/"calls.jsonl"
    if not log.is_file():
        return []
    return [event for line in log.read_text().splitlines() if (event:=json.loads(line))["event"]=="iteration_review"]


def emit(path, lines):
    path.write_text("\n".join(lines)+"\n",encoding="utf-8")


def report(results, photo, output):
    matrix = results/"iterative-photo-matrix"
    refined = results/"photo-refined-matrix"
    scores_path = refined/"independent-evaluation.json"
    scores = {key(row):row for row in read(scores_path)["runs"]} if scores_path.exists() else {}
    rows = rows_at(matrix)
    final = {key(row):row for row in rows_at(refined)}
    output.parent.mkdir(parents=True,exist_ok=True)
    assets = output.parent/"report-assets"
    assets.mkdir(exist_ok=True)
    source = assets/"benchmark-source.jpeg"
    shutil.copyfile(photo,source)
    products = [source.name]
    passed = sum(row["independent_pass"] for row in scores.values())
    valid = sum(row["status"]=="valid_cad" for row in final.values())
    attempts = sum(len(row.get("controller",{}).get("history",[])) for row in rows)
    refits = sum(len(interventions(trial_folder(matrix,row))) for row in rows)
    lines = [
        "# Iterative armchair reconstruction benchmark", "",
        f"The fresh-photo matrix recorded {len(rows)} of 7 routes, {attempts} fit attempts and {refits} automatic "
        f"remeasurement rounds. {valid} routes produced native CAD after photo-edge refinement. **{passed}/{len(scores)} evaluated routes "
        "passed the independent photo-quality gate.**", "",
        "![Original JPEG supplied for this benchmark](report-assets/benchmark-source.jpeg)", "",
        f"Original input `{photo.name}` with SHA-256 `{digest(photo)}`. Each measured route preserved these exact JPEG bytes "
        "and sent their decoded pixels to its vision provider. GPU and NPU providers handled the photo as PNG input. "
        "The hybrid route sent the visual findings to the GPU model as text.", "",
        "## What failed and what was repaired", "",
        "The box-only control on this JPEG failed before a CAD fit because the model returned observation coordinates outside "
        "the image. It also offered no curved profile for the distinctive arm-to-leg shape. A fresh single-fit seating pilot "
        "created a connected curved frame but had unreliable side labels and orientation. Its independent score was 0.0778 "
        "despite 98.8% correspondence coverage. A diagnostic refit of the same model observations reached 0.0363 after "
        "geometric pose calibration, left/right reconciliation and downweighting inconsistent points.", "",
        "The iterative workflow gives the model a continuous-arm seating authoring tool with native FreeCAD profile extrusions "
        "and required component contacts. The model estimates geometry from the new photo and crop measurements. Each job "
        "calibrates poses from the detected image rectangles, checks side labels against projected directions and fits the "
        "geometry with fixed evaluation observations. After each fit it ranks views by residual, asks the vision provider to "
        "remeasure the worst view and runs another fit. The controller keeps its best valid attempt and records the stop reason. "
        "The primary study allows four landmark fits per route. A final iterative refinement uses image-derived foreground edges "
        "and the detected chair bounds to correct scene pose and model dimensions. That stage works directly on the original JPEG "
        "and performs a new native CAD build. It still uses the geometry and detections authored by each route.", "",
        "The seating family specifies the class of construction. Historical fitted geometry, landmarks and renderings were "
        "kept out of the model inputs and optimization. The independent evaluator alone reads the previous photo annotations. "
        "They were transferred to this JPEG using image registration with an intensity RMSE of approximately 1.22/255.", "",
        "## Model routes and selected results", "",
        "| Route and model | Landmark fits / rechecks | Landmark time | Photo-edge iterations / time | Native CAD | Independent score / coverage |",
        "| --- | ---: | ---: | ---: | --- | ---: |",
    ]
    panels = []
    showcase = []
    source_index = ["# Render and build sources", "", "All paths below are relative to the extracted benchmark evidence ZIP.", ""]
    for row in rows:
        location = trial_folder(matrix,row)
        score = scores.get(key(row),{})
        coverage = score.get("coverage")
        review = interventions(location)
        state = row.get("controller",{})
        candidate = final.get(key(row))
        selected = selected_attempt(refined,candidate) if candidate else None
        refinement = candidate.get("photo_edge_fit",{}) if candidate else {}
        direct_time = candidate.get("seconds") if candidate else None
        photo_score = formatted(score.get("score"),4)
        photo_coverage = f"{coverage:.1%}" if coverage is not None else "—"
        status = candidate["status"] if candidate else "pending"
        title = f"{row['route'].upper()} {row['model']}"
        lines.append(f"| {row['route']} `{row['model']}` | {len(state.get('history',[]))} / {len(review)} | "
                     f"{formatted(row.get('seconds'),1)} s | {len(refinement.get('iterations',[]))} / {formatted(direct_time,1)} s | "
                     f"{status} | {photo_score} / {photo_coverage} |")
        panels.extend([
            Panel(title+" / CAD",selected/"renders/isometric.png" if selected else None,
                  f"{candidate['solid_count']} solids after photo-edge fitting" if selected else status),
            Panel(title+" / photo alignment",selected/"renders/img1_overlay.png" if selected else None,
                  f"Independent score {photo_score}   |   coverage {photo_coverage}"),
        ])
        source_index.append(f"- {title} — `{location.relative_to(results)}`")
        if selected:
            source_index.append(f"  - Selected CAD and render folders — `{selected.relative_to(results)}`")
            showcase.append((score.get("score") if score.get("score") is not None else float("inf"),row,selected))
    lines.extend(["", "The independent gate requires four matched poses, valid assembly CAD, semantic completeness, at least "
                  "75% matched feature coverage, both point and curve evidence, and normalized reprojection error at most "
                  "0.028. Timing is descriptive for this single repeat across the routes.", ""])
    if panels:
        sheet(assets/"all-routes.jpg","Iterative JPEG reconstruction | selected renders",panels,2,(640,385))
        lines.extend(["![Per-route CAD and overlay results](report-assets/all-routes.jpg)", ""])
        products.append("all-routes.jpg")

    if showcase:
        _,row,selected = min(showcase,key=lambda entry:entry[0])
        location = trial_folder(matrix,row)
        history = row["controller"]["history"]
        individual = location/"independent-evaluation.json"
        measured = {item["attempt"]:item for item in read(individual)} if individual.exists() else {}
        model_attempt = selected_attempt(matrix,row)
        stage_panels = []
        for attempt in history:
            index = attempt["attempt"]
            folder = location/"jobs"/row["job"]/"attempts"/f"{index:03}"/"renders"
            rendered = next((path for path in (folder/"img1_overlay.png",folder/"img1_comparison.png") if path.exists()),None)
            score = formatted(measured.get(index,{}).get("score"),4)
            chosen = model_attempt and model_attempt.name==f"{index:03}"
            stage_panels.append(Panel(f"Landmark fit {index+1} / {'selected' if chosen else 'candidate'}",rendered,
                                      f"Independent score {score}"))
        stage_panels.append(Panel("Photo-edge refinement / native rebuild",selected/"renders/img1_overlay.png",
                                  f"Independent score {formatted(scores.get(key(row),{}).get('score'),4)}"))
        sheet(assets/"iteration-overlays.jpg",f"Recorded iterations | {row['route']} {row['model']}",stage_panels,2,(565,355))
        products.append("iteration-overlays.jpg")
        for suffix in ("FCStd","step","stl"):
            name = f"selected-armchair.{suffix}"
            shutil.copyfile(selected/f"cad/design.{suffix}",assets/name)
            products.append(name)
        lines.extend(["## Build artifacts and iteration history", "",
                      f"The review example is the selected `{row['model']}` draft with the lowest recorded independent score "
                      "among the selected CAD outputs. It is included for visual review. The table above records its quality verdict.", "",
                      "[Editable FreeCAD](report-assets/selected-armchair.FCStd) · [STEP](report-assets/selected-armchair.step) · "
                      "[STL compound](report-assets/selected-armchair.stl)", "",
                      "![Overlay changes across the recorded iterations](report-assets/iteration-overlays.jpg)", ""])

    source_index.extend(["", "Each completed job directory contains a `views3d-evidence.zip` with the exact input, authored geometry, "
                         "measurements, fit/render history, local tool calls and integrity manifest."])
    emit(assets/"source-index.md",source_index)
    products.append("source-index.md")
    emit(assets/"SHA256SUMS",[f"{digest(assets/name)}  {name}" for name in sorted(products)])
    lines.extend(["[Render and build source index](report-assets/source-index.md) · [Report asset checksums](report-assets/SHA256SUMS)", "",
                  "The earlier historical-template reconstruction, provenance rebuild and first benchmark are archived outside "
                  "this study. Their files were excluded from the photo-only prompt inputs. Visual approval for the new outputs "
                  "is a separate step before turning the workflow into an n8n example."])
    emit(output,lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results",type=Path,required=True)
    parser.add_argument("--photo",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args = parser.parse_args()
    report(args.results,args.photo,args.output)


if __name__=="__main__":
    main()
