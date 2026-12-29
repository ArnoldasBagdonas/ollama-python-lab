"""Package the checkout and recorded benchmark evidence without Git metadata."""

import argparse
import hashlib
from pathlib import Path
import shutil
import subprocess
from zipfile import ZIP_DEFLATED, ZipFile


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()


def tracked_and_new(project):
    raw = subprocess.check_output(["git","ls-files","-z","--cached","--others","--exclude-standard"],cwd=project)
    return [project/name.decode() for name in sorted(set(raw.split(b"\0"))-{b""})]


def write_zip(output, files):
    with ZipFile(output,"w",compression=ZIP_DEFLATED,compresslevel=5) as archive:
        manifest = []
        for name,path in sorted(files.items()):
            if path.is_file() and not path.is_symlink():
                archive.write(path,name)
                manifest.append(f"{sha(path)}  {name}")
        archive.writestr("SHA256SUMS","\n".join(manifest)+"\n")
    with ZipFile(output) as archive:
        failed = archive.testzip()
        if failed:
            raise RuntimeError(f"ZIP check failed for {failed}")


def patch(project, path, files):
    changed = subprocess.check_output(["git","diff","--binary","HEAD"],cwd=project)
    known = set(subprocess.check_output(["git","ls-files","-z"],cwd=project).split(b"\0"))
    with path.open("wb") as stream:
        stream.write(changed)
        for file in files:
            name = file.relative_to(project).as_posix()
            if name.encode() in known or not file.is_file():
                continue
            process = subprocess.run(["git","diff","--no-index","--binary","--","/dev/null",name],
                                     cwd=project,stdout=subprocess.PIPE,check=False)
            if process.returncode not in {0,1}:
                raise RuntimeError(f"Could not create diff for {name}")
            stream.write(process.stdout)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    args = parser.parse_args()
    project = Path(__file__).resolve().parents[2]
    target = args.out.resolve()
    target.mkdir(parents=True,exist_ok=True)
    sources = tracked_and_new(project)
    project_zip = target/"ollama-python-lab-3d-from-views.zip"
    write_zip(project_zip,{f"ollama-python-lab/{p.relative_to(project).as_posix()}":p for p in sources})
    patch_file = target/"ollama-python-lab-3d-from-views.patch"
    patch(project,patch_file,sources)

    result_root = args.results.resolve()
    evidence = {}
    for path in result_root.rglob("*"):
        relative = path.relative_to(result_root)
        if path.is_relative_to(target) or relative.parts[0] in {"replay-clean","history"} or any(
                part.startswith(".") or part=="__pycache__" for part in relative.parts):
            continue
        if path.is_file():
            evidence[relative.as_posix()] = path
    for name in ("docs/views3d.md","prompts/3d_from_views.md","prompts/3d_from_views_blind.md"):
        evidence[f"reproduction/{name}"] = project/name
    package_report = project/"packages/views3d"
    report_files = [package_report/"BENCHMARK_REPORT.md",*sorted((package_report/"report-assets").glob("*"))]
    for path in report_files:
        if path.is_file():
            name = path.relative_to(package_report)
            evidence[name.as_posix()] = path
            copied = target/name
            copied.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(path,copied)
    evidence_zip = target/"views3d-benchmark-artifacts.zip"
    write_zip(evidence_zip,evidence)
    for result in (project_zip,patch_file,evidence_zip):
        print(f"{sha(result)}  {result}")


if __name__=="__main__":
    main()
