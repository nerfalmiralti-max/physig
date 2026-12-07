"""Human-readable UTF-8 artifacts. Blank CSV cells denote missing values."""

import csv
import json
import shutil
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Iterable, Mapping


@contextmanager
def artifact_stage(destination: Path, *, directory: bool):
    """Publish completed files exclusively. A report JSON is the last completion record."""
    parent = destination if directory else destination.parent
    parent.mkdir(parents=True, exist_ok=True)
    lock = parent / (".physiq-running" if directory else f".{destination.name}.physiq-running")
    try:
        handle = lock.open("x")
    except FileExistsError as exc:
        raise ValueError("Another run reserved this output. Choose a fresh destination.") from exc
    handle.close()
    try:
        if directory and any(p != lock for p in parent.iterdir()):
            raise ValueError("Output directory contains input or existing evidence. Choose a fresh --out directory.")
        with TemporaryDirectory(prefix=".physiq-", dir=parent) as tmp:
            stage = Path(tmp)
            yield stage if directory else stage / destination.name
            files = sorted(stage.iterdir(), key=lambda p: (p.name == "report.json", p.name))
            if any((parent / p.name).exists() for p in files):
                raise ValueError("Output would overwrite an existing artifact. Choose another --out.")
            created = []
            try:
                for item in files:
                    target = parent / item.name
                    # Exclusive creation also protects overlapping sidecar names.
                    with target.open("xb") as sink:
                        created.append(target)
                        with item.open("rb") as source:
                            shutil.copyfileobj(source, sink)
            except BaseException:
                for target in created:
                    target.unlink(missing_ok=True)
                raise
    finally:
        lock.unlink(missing_ok=True)


def write_json(path: Path, payload: object) -> None:
    data = json.dumps(payload, allow_nan=False, indent=2, ensure_ascii=False)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(data + "\n", encoding="utf8")


def write_csv(path: Path, rows: Iterable[Mapping]) -> None:
    iterator = iter(rows)
    first = next(iterator, None)
    if first is None:
        raise ValueError("No rows to export")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(first))
        writer.writeheader()
        writer.writerow(first)
        writer.writerows(iterator)
