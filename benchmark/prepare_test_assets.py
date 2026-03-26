"""Prepare clean test-split benchmark assets for AGB-DE."""

from __future__ import annotations

import json
from pathlib import Path

from datasets import load_dataset


def main() -> None:
    root = Path("benchmark")
    batches_dir = root / "batches"
    batches_dir.mkdir(parents=True, exist_ok=True)

    ds = load_dataset("d4br4/agb-de")
    test_data = ds["test"]

    # Ground truth: test split only, clause IDs aligned to test index.
    ground_truth = []
    for idx, item in enumerate(test_data):
        ground_truth.append(
            {
                "clause_id": str(idx),
                "expected_void": 1 if int(item["label"]) == 1 else 0,
                "topics": item.get("topics") or [],
            }
        )

    with (root / "ground_truth_test.json").open("w", encoding="utf-8") as f:
        json.dump(ground_truth, f, ensure_ascii=False, indent=2)

    # Batch files for manual replication in Cursor/web interfaces.
    batch_size = 15
    batch_index = 0
    for start in range(0, len(test_data), batch_size):
        rows = []
        lines = []
        for idx in range(start, min(start + batch_size, len(test_data))):
            item = test_data[idx]
            rows.append(
                {
                    "clause_id": str(idx),
                    "text": item["text"],
                    "expected_void": 1 if int(item["label"]) == 1 else 0,
                    "topics": item.get("topics") or [],
                }
            )
            lines.append(f'Clause {idx}: "{item["text"]}"\n')

        with (batches_dir / f"test_batch_{batch_index:03d}.json").open("w", encoding="utf-8") as f:
            json.dump(rows, f, ensure_ascii=False, indent=2)
        with (batches_dir / f"test_batch_{batch_index:03d}.txt").open("w", encoding="utf-8") as f:
            f.write("\n".join(lines))
        batch_index += 1

    print(f"Prepared {batch_index} test batches and ground truth for {len(test_data)} clauses.")


if __name__ == "__main__":
    main()
