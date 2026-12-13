"""Offline end-to-end exercise with disposable aggregates and no live reports."""
from dataclasses import asdict
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from campus_evolution import catalog, contribute, evaluate, route, version
from campus_sources import assemble
from documents import read_document
from evidence_turn import EvidenceTurn
from evolution_policy import SEEDS, variants
from evolution_store import Store
from grounding import AnswerResult


def run():
    data, checks = assemble()
    doc = read_document(data, "guide.html")
    rows = catalog()
    result = {i: asdict(evaluate(i, doc, checks, rows)) for i in SEEDS}
    with TemporaryDirectory() as tmp:
        store = Store(Path(tmp) / "exercise.db")
        query = variants(10)[0]
        miss = EvidenceTurn(query, AnswerResult("", "no_match"), "Guide")
        changes = [contribute(miss, "missing", store) for _ in range(3)]
        hit = route(doc, query, False, store)
        if not hit:
            raise RuntimeError("The positive fixture did not activate")
        note, rev = hit
        received = [s.locations[0] for s in note.sources]
        served = EvidenceTurn(query, note, "Guide", route_version=rev)
        changes.extend(contribute(served, "wrong", store) for _ in range(3))
        if (received != rows[10]["entries"] or route(doc, query, True, store) is not None
                or store.status(10, version(rows[10])) != "rolled_back"):
            raise RuntimeError("Incorrect sources or rollback failure")
        return {"synthetic": True, "families": result, "transition": changes,
                "returned_sources": received, "saved_probes": len(store.summary()["cases"])}


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
