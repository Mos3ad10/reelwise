"""Start the local API with an optional explicit reranker mode."""

import argparse
import os
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("--port", type=int, default=8000)
parser.add_argument("--mode", type=str.lower, choices=["compact", "frozen"])
args = parser.parse_args()
if args.mode:
    os.environ["REELWISE_COMPACT"] = "1" if args.mode == "compact" else "0"
os.chdir(Path(__file__).resolve().parent)
import uvicorn

uvicorn.run("app:app", host="127.0.0.1", port=args.port, workers=1)
