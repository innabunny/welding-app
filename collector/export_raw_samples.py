"""CSV export to stdout, keeping unsynchronized clocks and deduplicating retries."""
import argparse
import csv
import os
import sys

from clickhouse_driver import Client
from raw_samples import COLUMNS


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--node", required=True)
    parser.add_argument("--boot-id", required=True)
    args = parser.parse_args()
    client = Client(host=os.getenv("CH_HOST", "clickhouse"), database=os.getenv("CH_DB", "welding"),
                    user=os.getenv("CH_USER", "welding"), password=os.getenv("CH_PASSWORD", "welding"))
    writer = csv.writer(sys.stdout)
    writer.writerow(COLUMNS.split(", "))
    for row in client.execute_iter(
        f"SELECT {COLUMNS} FROM welding.raw_samples FINAL "
        "WHERE node = %(node)s AND boot_id = %(boot)s ORDER BY sequence",
        {"node": args.node, "boot": args.boot_id},
    ):
        writer.writerow(row)


if __name__ == "__main__":
    main()
