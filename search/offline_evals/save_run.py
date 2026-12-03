# /// script
# requires-python = ">=3.10"
# dependencies = ["pyarrow>=17"]
# ///
"""Save the current `search_results` to the `eval_runs` sink dataset, as one run.

A `sink` dataset has no schema until its first write, so the first write must
come over Arrow Flight DoPut. The Arrow record batches that Spice returns are
written back unchanged. After the first write, `INSERT INTO eval_runs` also works.

Usage: uv run save_run.py <pipeline name>
"""

import argparse
import os

import pyarrow.flight as flight


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("pipeline", help="A name for this run, such as llm_rerank.")
    parser.add_argument("--endpoint", default="grpc://127.0.0.1:50051")
    args = parser.parse_args()

    client = flight.FlightClient(args.endpoint)
    auth = (b"authorization", f"Bearer {os.environ['SPICE_API_KEY']}".encode())
    options = flight.FlightCallOptions(headers=[auth])

    pipeline = args.pipeline.replace("'", "''")
    sql = f"SELECT '{pipeline}' AS pipeline, now() AS run_at, * FROM search_results"
    info = client.get_flight_info(flight.FlightDescriptor.for_command(sql), options)
    results = client.do_get(info.endpoints[0].ticket, options).read_all()

    writer, _ = client.do_put(
        flight.FlightDescriptor.for_path("eval_runs"), results.schema, options
    )
    writer.write_table(results)
    writer.close()
    print(f"Saved {results.num_rows} rows to eval_runs as pipeline '{args.pipeline}'.")


if __name__ == "__main__":
    main()
