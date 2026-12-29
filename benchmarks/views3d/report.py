"""Produce a Markdown report from recorded benchmark, validation and host evidence."""

import argparse
from collections import defaultdict
from pathlib import Path
import statistics

from report_assets import build_assets
from views3d.jobs import read

GPU_MODELS = ("qwen3.6:35b","qwen4:35b-a3b-q4_K_M","muse-glimmer-1.5:30b")
GIB = 1024**3


def value(number,precision=2):
    return "unavailable" if number is None else f"{number:.{precision}f}"


def times(rows):
    collected = [row["seconds"] for row in rows if row.get("seconds") is not None]
    if not collected:
        return "—"
    return f"{statistics.median(collected):.1f} ({min(collected):.1f}–{max(collected):.1f})"


def resource(rows,key):
    collected = [row["resources"][key]/GIB for row in rows if key in row.get("resources",{})]
    return value(max(collected) if collected else None,1)


def matrix_rows(path):
    if (path/"matrix.json").exists():
        return read(path/"matrix.json")["runs"]
    return []


def native_report(regression, track, result):
    attempt = regression/track/"jobs"/result["evidence"]["job"]/"attempts/000"
    return read(attempt/"cad/cad_report.json"), attempt


def visual_sections(panels, same_muse_build, proof):
    sections = [
        "## Visual results", "",
        "The panels use the original photograph, supplied historical reference images and the real tessellated CAD outputs "
        "saved during the runs. Thumbnails retain the recorded view and are scaled to fit the page.", "",
        "### Template-assisted rebuild of the historical armchair", "",
        "![Original armchair photo, supplied historical CAD and views3d's template-assisted rebuild](report-assets/armchair-comparison.jpg)", "",
        "![Historical reprojection and template-assisted fitted CAD overlay](report-assets/armchair-overlays.jpg)", "",
        "The armchair fixture ports the historical design into declarative geometry. It carries forward the human-authored "
        "curved arm profile, topology, parameter bounds and priors, and the 26 annotated landmarks and 140 curve samples. "
        "`views3d` fits those inputs through the shared solver, creates native FreeCAD parts, and renders the tessellated mesh. "
        "This checks that the package can rebuild a specified design from known evidence. It leaves independent discovery "
        "of that design unresolved.", "",
        "[Front, side, rear and isometric CAD views](report-assets/armchair-standard-views.jpg)", "",
    ]
    if proof.get("passed"):
        sections.extend([
            "#### Evidence for the four standard views", "",
            "An input-only rebuild started with the original photo, the historical observation fixture, and Python source in "
            "a fresh temporary directory. The supplied historical FCStd and renders were outside that input set. The solver "
            f"and FreeCAD produced {proof['solid_count']} solids. All four saved view PNGs, the fit JSON, CAD mesh, STL and photo "
            "overlay matched the original `views3d` output byte for byte. FreeCAD also reopened the new document and reimported "
            f"{proof['step_solid_count']} valid STEP solids.", "",
            "[Input and output hashes](report-assets/armchair-provenance.json) · [Input-only rebuild log](report-assets/armchair-provenance.log)", "",
            "The fresh job and its replay archive are under `armchair-provenance/fresh-fit/jobs/` in the full evidence ZIP.", "",
        ])
    if "blind-cad.jpg" in panels:
        sections.extend([
            "### Blind GPU, hybrid and NPU drafts", "",
            "The blind trials intentionally withheld the template, manual landmarks, old CAD and renders. They used the photo, "
            "benchmark prompt and generic tools. Feeding the assisted rebuild into these runs would turn them into a template-assisted "
            "experiment. The compact authoring tool offers boxes and cylinders, so these runs could not express the chair’s curved "
            "arm-to-leg profile. The earlier attempts with the full grammar failed before building usable CAD.", "",
            "[View all blind CAD drafts](report-assets/blind-cad.jpg) · [View all blind photo overlays](report-assets/blind-overlays.jpg)", "",
            "Each tile shows the selected draft or an empty cell. The compact drafts include disconnected components and flat rails. "
            "The sole NPU-only CAD-valid candidate was a stack of four disconnected solids. The closed-solid check applies to each "
            "individual solid. Photo correspondence and assembly fidelity have separate quality requirements.", "",
        ])
    if "muse-deadline-comparison.jpg" in panels:
        sections.extend([
            "### Muse deadline comparison of the blind protocol", "",
            "[Compare the saved CAD and overlays at both deadlines](report-assets/muse-deadline-comparison.jpg)", "",
        ])
        if same_muse_build:
            sections.extend([
                "Both runs selected the same geometry. Their fit JSON, CAD mesh and photo overlay are byte-identical. "
                "The isometric tiles use different saved camera angles because the standard-view orientation was updated "
                "between the matrix and the longer-budget run.", "",
            ])
    sections.extend([
        "## Build artifacts and replay", "",
        "Download the assisted curved armchair as [editable FreeCAD](report-assets/curved-armchair.FCStd), "
        "[STEP](report-assets/curved-armchair.step), or an [STL compound of separate solids](report-assets/curved-armchair.stl).", "",
        "The [build artifact index](report-assets/artifact-index.md) gives the exact paths to the per-trial CAD files and replay bundles "
        "inside the full benchmark evidence ZIP. The [visual source index](report-assets/visual-source-index.md) maps each panel to "
        "its full-resolution source. [Report asset checksums](report-assets/SHA256SUMS)", "",
        "The package implementation guide at `packages/views3d/README.md` traces the code from image ingestion to numerical fitting, "
        "FreeCAD and replay. It also documents an n8n example to build after visual review.", "",
    ])
    return sections


def budget_comparison(root, runs, independent):
    followup = root/"longer-budget"
    trials = matrix_rows(followup)
    scores_path = followup/"independent-evaluation.json"
    if not trials or not scores_path.exists():
        return []
    longer = trials[0]
    key = (longer["route"],longer["model"],longer["run"])
    def matches(row):
        return (row["route"],row["model"],row["run"]) == key

    original = next(row for row in runs if matches(row))
    original_score = next(row for row in independent["runs"] if matches(row))
    longer_score = next(row for row in read(scores_path)["runs"] if matches(row))
    lines = ["", "## Execution budget follow-up", "",
             f"One paired pilot used `{longer['model']}` on GPU with the same photo, seed, context and four-fit cap. "
             "The longer trial increased the run deadline and provider HTTP deadline together. "
             "The three-run route in the main matrix documents repeat variability at the original budget.",
             "", "| Run deadline / provider deadline | Context | Residency | Elapsed | Fits | Stop | Fixed score / coverage |",
             "| --- | ---: | --- | ---: | ---: | --- | ---: |"]
    for row, score, deadline in ((original,original_score,"360 s / 140–170 s"),
                                  (longer,longer_score,f"{longer['run_timeout_seconds']} s / {longer['request_timeout_seconds']} s")):
        coverage = score.get("coverage")
        percentage = "unavailable" if coverage is None else f"{100*coverage:.1f}%"
        stop = row.get("stop_reason",row["status"])
        lines.append(f"| {deadline} | {row.get('actual_context') or 'unavailable'} | {row.get('load_at_start','unavailable')} | "
                     f"{value(row.get('seconds'),1)} s | "
                     f"{len(row.get('controller',{}).get('history',[]))} | `{stop}` | "
                     f"{value(score.get('score'),4)} / {percentage} |")
    if (longer.get("stop_reason")=="saturation" and original_score.get("score") is not None
            and all(original_score[key]==longer_score[key] for key in ("score","coverage"))):
        lines.extend(["", "The longer trial reached saturation with the same independent score and coverage as the timed-out trial."])
    lines.extend(["", "The GPU catalog now groups context capacity and benchmark deadlines by model. Existing token capacities "
                  "and maxima were preserved. Ollama’s load timeout governs stalled model loads. The benchmark run cap and "
                  "request cap are enforced by the harness. Evidence is under `longer-budget/`."])
    return lines


def report(args):
    root = args.results
    final_matrix = root/args.matrix
    runs = matrix_rows(final_matrix)
    independent = read(final_matrix/"independent-evaluation.json") if (final_matrix/"independent-evaluation.json").exists() else {}
    regression = root/"regression-final"
    arm = read(regression/"armchair/regression-result.json")
    straight = read(regression/"straight-chair/straight-chair-result.json")
    synthetic = read(regression/"synthetic/synthetic-result.json")
    arm_run = arm["result"]["history"][0]
    straight_run = straight["state"]["history"][0]
    synthetic_run = synthetic["status"]["history"][0]
    cad, arm_dir = native_report(regression,"armchair",arm)
    straight_cad, straight_dir = native_report(regression,"straight-chair",straight)
    synthetic_cad, synthetic_dir = native_report(regression,"synthetic",synthetic)
    fits = read(arm_dir/"fit.json")
    provenance = root/"armchair-provenance/provenance.json"
    proof = read(provenance) if provenance.exists() else {}
    order = [(route,model) for model in GPU_MODELS for route in ("gpu","hybrid")]+[("npu","qwen3.5:9b")]
    visuals = []
    if args.with_visuals:
        panels,same_muse_build = build_assets(args.output.parent/"report-assets",root,final_matrix,arm_dir,straight_dir,
                                              synthetic_dir,runs,order,independent,matrix_rows(root/"longer-budget"))
        visuals = visual_sections(panels,same_muse_build,proof)
    passes = sum(bool(row["independent_pass"]) for row in independent.get("runs",[]))
    evaluated = len(independent.get("runs",[]))
    sections = [
        "# 3d_from_views benchmark report",
        "",
        "## Outcome",
        "",
        "The supplied historical reconstruction is the result accepted in visual review. The `views3d` armchair figure "
        "is a template-assisted rebuild using data carried over from that work. "
        f"The separate photo-only trials achieved **{passes}/{evaluated} independent quality passes**. "
        "They provide evidence about the quality limits of the tested pipeline. The visually approved historical model "
        "remains the reference for future reconstruction work.",
        "",
        *visuals,
        "## Executed environment",
        "",
        "AMD Ryzen AI Max+ 388, 8 cores and 16 threads, Radeon 8060S with the amdgpu driver and XDNA2 with amdxdna. "
        "Linux 7.0.0-56-generic, approximately 61 GiB usable RAM and 8 GiB swap. The host exposed "
        "`/dev/kfd`, `/dev/dri/renderD128` and `/dev/accel/accel0`. Docker Engine 29.10.2 and Compose 5.7.1. "
        "The local providers ran Ollama ROCm 0.40.26 and Lemonade 2026.52.0 with FastFlowLM 1.0.17. "
        "Open WebUI 0.14.0 and Open Terminal 0.19.1 were checked from their installed packages.",
        "",
        f"Host numerical environment used Python 3.14.4, NumPy 2.4.2, SciPy 1.17.1 and Pillow 12.1.1. "
        f"The host/runner CAD boundary used FreeCAD {'.'.join(cad['freecad'][:3])} and OCCT {cad['occt']}. "
        "Full device and runtime fingerprints are in `host-inventory.log` and the per-job manifests.",
        "",
        "## Deterministic reconstruction",
        "",
        "| Track | Pose/model fit | Native and STEP solids | Elapsed fit/build/render |",
        "| --- | --- | --- | --- |",
        f"| Four armchairs, ported historical template and annotations | {arm_run['fit_rmse_px']['point']:.2f} px points / "
        f"{arm_run['fit_rmse_px']['curve']:.2f} px traces | {cad['solid_count']} / {cad['step']['solid_count']} | "
        f"{arm_run['seconds']:.1f} s |",
        f"| Generated straight chair, supplied landmarks | {straight_run['fit_rmse_px']['point']:.2f} px / "
        f"IoU {straight['silhouette_iou']:.4f} | {straight_cad['solid_count']} / {straight_cad['step']['solid_count']} | "
        f"{straight_run['seconds']:.1f} s |",
        f"| Synthetic CAD bracket, two calibrated views | {synthetic_run['fit_rmse_px']['point']:.3f} px fitted, "
        f"{synthetic['held_out_rmse_px']['point']:.3f} px on third camera | {synthetic_cad['solid_count']} / "
        f"{synthetic_cad['step']['solid_count']} | {synthetic_run['seconds']:.1f} s |",
        "",
        f"The historical armchair baseline was 15.64 px points and 9.16 px traces on the same 26 landmarks and "
        "140 trace samples. The shared reconstruction assumes 600 mm outer width. The native and STEP solids are closed, "
        f"with {len(cad['overlaps'])} positive-volume overlaps. New bounding box "
        f"{' × '.join(f'{v:.2f}' for v in cad['bounds_mm'])} mm and fitted seat height "
        f"{fits['parameters']['seat_height']:.2f} mm. These figures describe image-space agreement under the assumed scale. "
        "The exact input, editable part graph, native exports and matched CAD renders are in the armchair evidence package. "
        "A separate FreeCAD test shortened a seat board by 1 mm and recomputed its smaller, closed solid without saving over the delivered model.",
        "",
        f"The synthetic benchmark recovered all metric dimensions within {max(synthetic['absolute_errors_mm'].values()):.3f} mm "
        f"with projection Jacobian rank {synthetic['observability_rank']}. Training camera 2 had pixel noise, missing "
        "landmarks and an estimated planar pose. The source images rendered actual CAD. The third camera and metric truth were used for evaluation.",
        "",
        "## Real local blind matrix",
        "",
        "The blue-square capability check passed native visual tool calling for all exact tags. The first reconstruction matrix "
        "used the full geometry schema and failed all seven routes before fitting. The compact retry introduced a generic primitive draft, "
        "then accepted the provider’s exact flat point shorthand. These experiments retain separate records and are not pooled below.",
        "",
        "The compact retry requested three runs per route, capped each run at 360 seconds and four fit attempts, "
        "and kept the configured 10% rolling three-attempt rule. Models used their configured context capacities. "
        "Times are end-to-end run duration in seconds, including failures, "
        "with median and range. The independent pass gate requires valid CAD, semantic completeness, all four poses, "
        "both point and curve evidence, at least 75% sample coverage and normalized error at most 0.028.",
        "",
        "| Route | Exact model | Completed | Valid CAD | Independent passes | Median fixed score / coverage | Cold time | Resident time | Peak RAM / GTT / swap GiB |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    grouped = defaultdict(list)
    for row in runs:
        grouped[row["route"],row["model"]].append(row)
    successful = {(g["route"],g["model"]):g["valid"] for g in independent.get("aggregate",[])}
    for route,model in order:
        records = grouped[route,model]
        count = sum(r.get("status")=="valid_cad" for r in records)
        cold = [r for r in records if r.get("load_at_start")=="cold"]
        warm = [r for r in records if r.get("load_at_start")=="resident"]
        scored = [row for row in independent.get("runs",[]) if row["route"]==route and row["model"]==model and
                  row.get("score") is not None]
        accuracy = (f"{statistics.median(r['score'] for r in scored):.4f} / "
                    f"{100*statistics.median(r['coverage'] for r in scored):.1f}%" if scored else "—")
        sections.append(f"| {route} | `{model}` | {len(records)} / {args.expected} | {count} | "
                        f"{successful.get((route,model),'—')} | {accuracy} | {times(cold)} | {times(warm)} | "
                        f"{resource(records,'system_ram_in_use_bytes')} / {resource(records,'mem_info_gtt_used')} / "
                        f"{resource(records,'system_swap_in_use_bytes')} |")
    stops = defaultdict(int)
    for row in runs:
        stops[row.get("stop_reason",row["status"])] += 1
    sections.extend(["", "Recorded run stop counts are "+(", ".join(f"`{key}` {number}" for key,number in sorted(stops.items())) or "empty")+".",
                     "The matrix resumed after a host shutdown. The completed rows were preserved and the one interrupted "
                     "hybrid trial was rerun from its original seed. Per-run resource snapshots span both sessions. "
                     "The separate continuous utilization log begins after reboot.",
                     "", "The machine JSON/CSV give exact run timings and failures. Each run folder contains model identity, "
                     "actual active context when observable, vision and orchestration requests, token counts, CPU fit/CAD/render "
                     "timings, attempt validity and stop reason. NPU percent utilization and wire-only transfer latency were unavailable. "
                     "System-level peaks include concurrent system activity. The hybrid route sent image pixels to the NPU and its "
                     "structured observations to the GPU orchestrator. Hybrid performance includes the selected 9B model’s output quality. "
                     "Lemonade health recorded the NPU model resident and idle during a GPU-only route. The shared-memory "
                     "figures include the cost of any resident idle models.",
                     "",
                     "### Selection and NPU decision",""])
    winner = independent.get("winner")
    coverage = [row["coverage"] for row in independent.get("runs",[]) if row.get("coverage") is not None]
    if coverage:
        sections.extend([f"The highest matched feature coverage was {max(coverage):.1%} against a 75% gate.", ""])
    if winner:
        sections.append(f"The independent evaluator selected `{winner['model']}` with the {winner['route']} route "
                        f"after the completeness and quality gates. Median valid time was {winner['median_seconds']:.1f} s.")
    else:
        sections.append("No route met the independent quality and repeatability gates for a winner.")
    npu_runs = [row for row in runs if row["route"]=="npu"]
    if npu_runs:
        observations = sum(row.get("vision_seconds") is not None for row in npu_runs)
        drafts = sum(row["status"]=="valid_cad" for row in npu_runs)
        request_caps = sum(row.get("failure_type")=="TimeoutError" and row.get("stop_reason")!="run_timeout" for row in npu_runs)
        sections.extend(["", f"NPU-only vision returned structured observations in {observations}/{len(npu_runs)} trials. "
                         f"The route produced valid CAD in {drafts} and reached an individual request deadline in {request_caps}."])
    sections.extend(["", "Retain the existing optional NPU integration. Both accelerators are usable, and NPU-only native tool calls "
                     "were demonstrated. There are insufficient comparable independent passes to establish a material latency, "
                     "quality or memory advantage, or to justify removal. Materiality thresholds are 10% lower elapsed time, "
                     "5% lower fixed evaluation error, or a separately demonstrable 10% / 2 GiB peak-memory reduction, "
                     "conditional on acceptable quality and repeatability. GPU-only remains the recommended interactive reconstruction route."])
    crop_result = root/"npu-crop/result.json"
    if crop_result.exists():
        crop = read(crop_result)
        sections.extend(["", f"The separate real NPU crop tool probe `{crop['status']}` in {crop['seconds']:.1f} s. "
                         "Its image, structured call and result are under `npu-crop/`."])
        if crop.get("error"):
            sections.append(f"Validation rejected the output. {crop['error']}.")
    hybrid_crop = matrix_rows(root/"hybrid-crop")
    if matrix_rows(root/"hybrid-crop-initial"):
        sections.extend(["", "The initial hybrid crop trial returned a valid coordinate for the tabletop, which was outside "
                         "the reconstruction target. Its trace is in `hybrid-crop-initial/`. The corrected request includes the "
                         "benchmark’s target and scene exclusions, with a way for the vision model to report an unseen target."])
    if hybrid_crop:
        row = hybrid_crop[0]
        review = row.get("crop_review",{})
        sections.extend(["", f"The separate hybrid crop pilot used `{row['model']}` and the NPU vision model. "
                         f"The structured crop review returned `{review.get('status','unavailable')}` and the run finished with "
                         f"`{row['status']}` in {value(row.get('seconds'),1)} s. The harness requested normalized crop "
                         "coordinates. The crop helper converts accepted points back to original pixels. GPU tool requests received text only. "
                         "The pilot uses one repeat and is reported separately under `hybrid-crop/`."])
        if review.get("error"):
            sections.append(f"The NPU response was missing a valid crop field (`{review['error']}`).")
    handoff_replay = root/"hybrid-crop-replay/result.json"
    if handoff_replay.exists():
        handoff = read(handoff_replay)
        sections.extend(["", f"The final crop handoff replay `{handoff['status']}` in {handoff['seconds']:.1f} s using the "
                         "full-photo ROIs already returned by the NPU. The crop and GPU text handoff were fresh local requests. "
                         "The final schema requires the feature and normalized point as separate fields and retries malformed "
                         "output once within the existing deadline. Evidence is under `hybrid-crop-replay/`."])
    sections.extend(budget_comparison(root,runs,independent))
    if args.with_visuals:
        sections.extend(["", "## Supplementary software checks", "",
                         "The [straight-chair and bracket sheet](report-assets/other-regressions.jpg) documents two other "
                         "capabilities. The straight chair uses a generated image with supplied landmarks to exercise the "
                         "single-view path. The synthetic bracket recovers a known CAD shape across multiple cameras, with "
                         "a third camera reserved for evaluation. Both are regression fixtures for the package. The armchair "
                         "photo quality assessment uses the armchair trials above."])
    sections.extend(["", "## Integration and replay","",
                     "The host passed 34 Node tests and 17 reconstruction tests. The AMD GPU/NPU Compose deployment "
                     "served both machine listings. The new gateway rejected missing authorization and reverse tunnel access. "
                     "From the terminal runner, the gateway ingress and provider endpoints were inaccessible. The authenticated "
                     "WebUI multipart and Files paths preserved the exact image bytes. The browser displayed the original at 1294 × 944 "
                     "and the saved qwen3.6 Native chat confirmed image read and inspect dispatch. An authenticated preview check "
                     "read the actual crop, isometric render and comparison image. A distinct synthetic WebUI API job "
                     "exported and downloaded a checksum-matching CAD ZIP. The browser’s native file chooser automation stalled, "
                     "so the browser verification used the API-uploaded file in the actual Files panel.",
                     "",
                     "The offline clean replay verified the full manifest and reproduced fit JSON, isometric render and photo "
                     "overlay byte-for-byte. The platform-specific native documents were validated by reopen and STEP re-import.",
                     "",
                     args.profile_note,
                     "",
                     "## Decisions and limits","",
                     "- The compact benchmark uses an editable primitive draft to reduce the size of the first geometry call. "
                     "It leaves curved topology to the full grammar and exposes limited observation anchors. A valid solid draft can "
                     "still fail the held-out photo completeness gate.",
                     "- The immutable feedback comparisons are within each job. Cross-configuration quality uses the separate "
                     "fixed photo annotations, which are manually selected and share one underlying photograph.",
                     "- Planar profiles are editable unconstrained sketches in the native FreeCAD tree. Fitted dimensions are recorded "
                     "with the declarative inputs and native metadata. Arbitrary shape discovery and structural checks were outside this release.",
                     "- No model weights were pulled. All existing model tags, context limits and volumes were preserved.",
                     ""])
    return "\n".join(sections)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results",type=Path,required=True)
    parser.add_argument("--matrix",default="matrix-final")
    parser.add_argument("--expected",type=int,default=3)
    parser.add_argument("--profile-note",default="Windows/WSL deployment was not run.")
    parser.add_argument("--with-visuals",action="store_true",help="Publish the saved renders and curved-armchair build files next to the report.")
    parser.add_argument("--output",type=Path,required=True)
    args = parser.parse_args()
    args.output.write_text(report(args))


if __name__=="__main__":
    main()
