import argparse
import html as ihtml
import json
import re
import sys
from dataclasses import asdict, dataclass
from datetime import datetime, time as dtime, timedelta, timezone
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

import httpx


_MONTH = {
    "Jan": 1,
    "Feb": 2,
    "Mar": 3,
    "Apr": 4,
    "May": 5,
    "Jun": 6,
    "Jul": 7,
    "Aug": 8,
    "Sep": 9,
    "Oct": 10,
    "Nov": 11,
    "Dec": 12,
}
_ET = ZoneInfo("America/New_York")


@dataclass
class VersionInfo:
    version: str
    submitted_utc: str
    announcement_utc_est: str
    size: str | None = None


def _parse_input(s: str) -> tuple[str, str | None]:
    s = s.strip()
    if s.startswith("http://") or s.startswith("https://"):
        p = urlparse(s).path
        m = re.search(r"/(?:abs|pdf)/(.+)$", p)
        if not m:
            raise SystemExit("Could not parse arXiv id from URL.")
        s = m.group(1)

    s = s.rstrip("/")
    s = re.sub(r"\.pdf$", "", s, flags=re.I)

    ver = None
    mv = re.search(r"(v\d+)$", s)
    if mv:
        ver = mv.group(1)
        s = s[: -len(ver)]
    return s, ver


def _strip_html(html: str) -> str:
    html = re.sub(r"(?is)<script.*?</script>", " ", html)
    html = re.sub(r"(?is)<style.*?</style>", " ", html)
    text = re.sub(r"(?s)<[^>]+>", " ", html)
    text = ihtml.unescape(text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _parse_abs(text: str) -> dict:
    # Header: "Submitted on 28 Oct 2024 (v1), last revised 16 Apr 2025 (this version, v4)"
    hdr = None
    mh = re.search(
        r"Submitted on\s+(\d{1,2})\s+([A-Za-z]{3})\s+(\d{4})\s+\(v(\d+)\),\s+"
        r"last revised\s+(\d{1,2})\s+([A-Za-z]{3})\s+(\d{4})\s+\(this version,\s+v(\d+)\)",
        text,
    )
    if mh:
        hdr = {
            "submitted_on_date": f"{mh.group(3)}-{_MONTH[mh.group(2)]:02d}-{int(mh.group(1)):02d}",
            "submitted_version": f"v{mh.group(4)}",
            "last_revised_date": f"{mh.group(7)}-{_MONTH[mh.group(6)]:02d}-{int(mh.group(5)):02d}",
            "this_version": f"v{mh.group(8)}",
        }

    # Submission history lines: "[v1] Mon, 28 Oct 2024 16:11:35 UTC (1,804 KB)"
    vers: list[VersionInfo] = []
    for v, _wd, dd, mon, yyyy, hh, mm, ss, size in re.findall(
        r"\[v(\d+)\]\s+([A-Za-z]{3}),\s+(\d{1,2})\s+([A-Za-z]{3})\s+(\d{4})\s+"
        r"(\d{2}):(\d{2}):(\d{2})\s+UTC\s+\(([^)]*)\)",
        text,
    ):
        iso = f"{yyyy}-{_MONTH[mon]:02d}-{int(dd):02d}T{hh}:{mm}:{ss}Z"
        vers.append(
            VersionInfo(
                version=f"v{v}",
                submitted_utc=iso,
                announcement_utc_est=_estimate_announcement_utc(iso),
                size=size,
            )
        )

    return {"header": hdr, "submission_history": [asdict(x) for x in vers]}


def _parse_atom(xml: str) -> dict:
    # minimal XML parsing without extra deps
    def first(tag: str) -> str | None:
        m = re.search(rf"<{tag}[^>]*>([^<]+)</{tag}>", xml)
        return m.group(1) if m else None

    def to_utc_iso(s: str | None) -> str | None:
        if not s:
            return None
        s2 = s.replace("Z", "+00:00")
        dt = datetime.fromisoformat(s2).astimezone(timezone.utc)
        return dt.isoformat().replace("+00:00", "Z")

    return {
        "published": to_utc_iso(first("published")),
        "updated": to_utc_iso(first("updated")),
    }


def _estimate_announcement_utc(submitted_utc: str) -> str:
    dt_utc = datetime.fromisoformat(submitted_utc.replace("Z", "+00:00"))
    dt_et = dt_utc.astimezone(_ET)
    cutoff = dtime(14, 0)
    wd = dt_et.weekday()  # Mon=0 .. Sun=6
    date = dt_et.date()

    if wd == 0:  # Mon
        announce_date = date if dt_et.time() < cutoff else date + timedelta(days=1)
    elif wd == 1:  # Tue
        announce_date = date if dt_et.time() < cutoff else date + timedelta(days=1)
    elif wd == 2:  # Wed
        announce_date = date if dt_et.time() < cutoff else date + timedelta(days=1)
    elif wd == 3:  # Thu
        announce_date = date if dt_et.time() < cutoff else date + timedelta(days=3)
    elif wd == 4:  # Fri
        announce_date = date + timedelta(days=2) if dt_et.time() < cutoff else date + timedelta(days=3)
    elif wd == 5:  # Sat
        announce_date = date + timedelta(days=2)
    else:  # Sun
        announce_date = date + timedelta(days=1)

    announce_dt_et = datetime.combine(announce_date, dtime(20, 0), tzinfo=_ET)
    return announce_dt_et.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def main() -> None:
    ap = argparse.ArgumentParser(prog="arxiv-dates")
    ap.add_argument("arxiv", help="arXiv id or URL (optionally with vN)")
    ap.add_argument("--no-api", action="store_true", help="Skip Atom API call")
    ap.add_argument("--timeout", type=float, default=20.0)
    ap.add_argument("--raw", action="store_true", help="Do not normalize timestamps")
    args = ap.parse_args()

    arxiv_id, requested_ver = _parse_input(args.arxiv)

    headers = {"user-agent": "arxiv-dates/0.1.0 (+https://github.com/<you>/arxiv-dates)"}
    with httpx.Client(timeout=args.timeout, headers=headers, follow_redirects=True) as c:
        abs_html = c.get(f"https://arxiv.org/abs/{arxiv_id}").text
        abs_text = _strip_html(abs_html)
        abs_parsed = _parse_abs(abs_text)

        atom = None
        if not args.no_api:
            xml = c.get(f"https://export.arxiv.org/api/query?id_list={arxiv_id}").text
            atom_parsed = _parse_atom(xml)
            atom = atom_parsed if not args.raw else {
                "published": atom_parsed["published"],
                "updated": atom_parsed["updated"],
            }

    out = {
        "id": arxiv_id,
        "requested_version": requested_ver,
        "abs": abs_parsed["header"],
        "submission_history": abs_parsed["submission_history"],
        "atom": atom,
    }
    json.dump(out, sys.stdout, indent=2, sort_keys=False)
    sys.stdout.write("\n")


if __name__ == "__main__":
    main()
