"""Stable serialization, file hashes, CSV, environment and numeric helpers."""
from __future__ import annotations
import csv, hashlib, json, os, platform, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

def stable_json(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)

def digest(value):
    return hashlib.sha256(stable_json(value).encode('utf-8')).hexdigest()

def write_json(path, value):
    p=Path(path);p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False)+'\n', encoding='utf-8')

def write_csv(path, rows):
    p=Path(path);p.parent.mkdir(parents=True,exist_ok=True)
    keys=list(dict.fromkeys(k for row in rows for k in row))
    with p.open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=keys);w.writeheader();w.writerows(rows)

def read_jsonl(path):
    with Path(path).open(encoding='utf-8') as f:
        return [json.loads(line) for line in f if line.strip()]

def write_jsonl(path,rows):
    p=Path(path);p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('w',encoding='utf-8') as f:
        for row in rows:f.write(stable_json(row)+'\n')

