"""Rebuild the template-assisted armchair from source and two input files."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile


PROJECT = Path(__file__).resolve().parents[2]
REGRESSION = Path(__file__).with_name("regression.py")
INPUTS = ("four-armchairs.webp","reference-observations.json")
HISTORICAL_NATIVE = "codex-3d-from-views-handoff/reference-results/curved-armchair.FCStd"
DETERMINISTIC_FILES = (
    "geometry.json","scene.json","observations.json","fit.json","cad/design.stl","cad/mesh.json",
    "renders/front.png","renders/side.png","renders/rear.png","renders/isometric.png","renders/img1_comparison.png",
)


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()


def completed_attempt(root):
    result = json.loads((root/"regression-result.json").read_text())
    if not result["passed"]:
        raise RuntimeError(f"Armchair regression did not pass under {root}")
    job = root/"jobs"/result["evidence"]["job"]
    return job/"attempts/000", result


def rebuild(destination):
    with TemporaryDirectory(prefix="views3d-armchair-inputs-") as temporary:
        clean = Path(temporary)
        fixtures = clean/"fixtures"
        framework = clean/"framework/views3d"
        fixtures.mkdir()
        framework.mkdir(parents=True)
        shutil.copyfile(REGRESSION,clean/REGRESSION.name)
        for name in INPUTS:
            shutil.copyfile(REGRESSION.parent/"fixtures"/name,fixtures/name)
        for source in (PROJECT/"packages/views3d/src/views3d").glob("*.py"):
            shutil.copyfile(source,framework/source.name)
        inputs = {path.relative_to(clean).as_posix():sha256(path) for path in sorted(clean.rglob("*")) if path.is_file()}
        (destination/"inputs-before-execution.sha256").write_text(
            "".join(f"{checksum}  {name}\n" for name,checksum in inputs.items()),encoding="utf-8")
        subprocess.run([sys.executable,REGRESSION.name,"--output",str(destination/"fresh-fit")],cwd=clean,check=True,
                       env={**os.environ,"PYTHONPATH":str(framework.parent),"OPENBLAS_NUM_THREADS":"1","OMP_NUM_THREADS":"1"})
    return inputs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--recorded",type=Path,required=True,help="The recorded armchair regression directory.")
    parser.add_argument("--output",type=Path,required=True,help="A new directory for the rebuild and hash evidence.")
    parser.add_argument("--handoff",type=Path,help="Read the historical FCStd digest after rebuilding.")
    args = parser.parse_args()
    destination = args.output.resolve()
    destination.mkdir(parents=True)
    inputs = rebuild(destination)
    previous,_ = completed_attempt(args.recorded)
    fresh,result = completed_attempt(destination/"fresh-fit")
    compared = {}
    for name in (*DETERMINISTIC_FILES,"cad/design.FCStd","cad/design.step"):
        original,direct = sha256(previous/name),sha256(fresh/name)
        compared[name] = {"recorded_sha256":original,"fresh_sha256":direct,"identical":original==direct}
    native = json.loads((fresh/"cad/cad_report.json").read_text())
    proof = {
        "case":"template-assisted curved armchair",
        "inputs":inputs,
        "fresh_job":result["evidence"]["job"],
        "fresh_bundle_sha256":result["evidence"]["sha256"],
        "solid_count":native["solid_count"],
        "native_reopen_valid":native["native_reopen_valid"],
        "step_reimport_valid":native["step"]["valid"],
        "step_solid_count":native["step"]["solid_count"],
        "fresh_bounds_mm":native["bounds_mm"],
        "comparisons":compared,
    }
    if args.handoff:
        with ZipFile(args.handoff) as archive, archive.open(HISTORICAL_NATIVE) as file:
            proof["historical_native_sha256"] = hashlib.file_digest(file,"sha256").hexdigest()
    proof["passed"] = (all(compared[name]["identical"] for name in DETERMINISTIC_FILES)
                       and native["native_reopen_valid"] and native["step"]["valid"]
                       and native["solid_count"] == native["step"]["solid_count"] == 14)
    (destination/"provenance.json").write_text(json.dumps(proof,indent=2)+"\n",encoding="utf-8")
    print(f"Input-only rebuild: {'matched' if proof['passed'] else 'mismatch'}, {native['solid_count']} solids.")
    if not proof["passed"]:
        raise SystemExit(1)


if __name__=="__main__":
    main()
