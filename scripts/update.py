# Downloads the fingerprint lists of the Problematic Paper Screener
# (https://dbrech.irit.fr/pls/apex/f?p=9999:5::::::) and keeps a copy of each
# in data/. Uses only the Python standard library.
#
#   python scripts/update.py [--data-dir data]
#
# A list is only replaced when the download is the list: a CSV file whose
# first line has the expected column names (a failed download is an HTML
# page), with at least 90% of the rows of the copy it replaces (a list cut
# short is kept out). A list that fails keeps its old copy; the script ends
# with exit status 1 when every list failed, so the scheduled run shows red.

import argparse
import csv
import io
import os
import sys
import time
import urllib.error
import urllib.request

BASE = "https://dbrech.irit.fr/pls/apex/f?p=9999:5::IR%5B{}%5D_CSV::::"

# the lists, with a column name the first line must have
LISTS = {
    "tortured": "Fingerprint - Tortured Phrase",
    "scigen": "Fingerprint",
    "mathgen": "Fingerprint",
    "sbir": "Fingerprint",
    "dada": "Fingerprint",
    "suspect": "Fingerprint",
    "citejacked": "Fingerprint",
}
TIMEOUT = 120      # the Screener can take more than 10 seconds to answer
TRIES = 3
MIN_SHARE = 0.9    # a new copy needs at least this share of the old rows


def download(name):
    url = BASE.format(name)
    for attempt in range(1, TRIES + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "pps-backup (GitHub Actions)"})
            with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
                if r.status != 200:
                    raise urllib.error.HTTPError(url, r.status, "status", r.headers, None)
                return r.read()
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            print(f"{name}: try {attempt} failed: {e}", flush=True)
            if attempt < TRIES:
                time.sleep(30)
    return None


def rows(data):
    text = data.decode("utf-8-sig", errors="replace")
    return list(csv.reader(io.StringIO(text)))


def check(name, data, old_path):
    # the reason the download is not the list, or None when it is
    if not data:
        return "nothing downloaded"
    if data.lstrip()[:1] == b"<":
        return "an HTML page, not a CSV file"
    new = rows(data)
    if not new or not any(LISTS[name] in col for col in new[0]):
        return f"first line has no column '{LISTS[name]}'"
    if len(new) < 2:
        return "no rows"
    if os.path.exists(old_path):
        with open(old_path, "rb") as f:
            old = rows(f.read())
        if len(new) < MIN_SHARE * len(old):
            return f"{len(new) - 1} rows, fewer than {MIN_SHARE:.0%} of the {len(old) - 1} rows of the copy"
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default="data")
    args = ap.parse_args()
    os.makedirs(args.data_dir, exist_ok=True)

    ok = 0
    for name in LISTS:
        path = os.path.join(args.data_dir, name + ".csv")
        data = download(name)
        why = check(name, data, path)
        if why:
            print(f"{name}: kept the old copy: {why}", flush=True)
            continue
        with open(path, "wb") as f:
            f.write(data)
        ok += 1
        print(f"{name}: saved, {len(rows(data)) - 1} rows", flush=True)

    if ok == 0:
        print("No list could be downloaded", flush=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
