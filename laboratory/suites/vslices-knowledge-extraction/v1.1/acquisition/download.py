"""Download public source candidates; no inference, annotation, or automatic ingestion."""
import argparse
import datetime as dt
import hashlib
import json
import re
import sys
import tempfile
import time
import zipfile
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from urllib.request import Request, urlopen, HTTPRedirectHandler, build_opener

ROOT = Path(__file__).resolve().parent
EXT = {".pdf", ".docx", ".xlsx", ".csv", ".odt", ".ods", ".txt", ".xml", ".json"}
MAX_BYTES = 20 * 1024 * 1024
UA = "AliveLab-Research-Acquisition/1.0 (public documents; bounded requests)"

def now():
    return dt.datetime.now(dt.timezone.utc).isoformat()

def host(url):
    u = urlsplit(url)
    if u.scheme != "https" or not u.hostname or u.username or u.password or u.port not in (None,443):
        raise ValueError("Only ordinary public HTTPS URLs are allowed")
    return u.hostname.lower()

def allowed(url, origin):
    h = host(url)
    return h == origin or h == "www." + origin or origin == "www." + h

class Redirects(HTTPRedirectHandler):
    def __init__(self, origin):
        self.origin = origin
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not allowed(newurl, self.origin):
            raise ValueError("Cross-host redirect requires manual review: " + newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)

class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links, self.parts = [], []
        self.skip = 0
    def handle_starttag(self, tag, attrs):
        if tag in ("script","style","noscript","template"):
            self.skip += 1
        if tag == "a":
            href = dict(attrs).get("href")
            if href:
                self.links.append(href)
        if tag in ("p","div","li","tr","h1","h2","h3","br","article","section"):
            self.parts.append("\n")
    def handle_endtag(self, tag):
        if tag in ("script","style","noscript","template") and self.skip:
            self.skip -= 1
        if tag in ("p","div","li","tr","article","section"):
            self.parts.append("\n")
    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)
    def text(self):
        return "\n".join(line.strip() for line in "".join(self.parts).splitlines() if line.strip()) + "\n"

def suffix(url, media, body):
    if body.startswith(b"%PDF-"):
        return ".pdf"
    if media in ("text/html","application/xhtml+xml") or body.lstrip().lower().startswith((b"<!doctype html",b"<html")):
        return ".html"
    if media in ("application/xml","text/xml") or body.lstrip().startswith(b"<?xml"):
        return ".xml"
    ext = Path(urlsplit(url).path).suffix.lower()
    if ext in EXT:
        return ext
    return {"text/plain":".txt","application/json":".json","text/csv":".csv"}.get(media,".bin")

def fetch(url, origin, timeout, max_bytes):
    if not allowed(url, origin):
        raise ValueError("Unexpected host")
    opener = build_opener(Redirects(origin))
    req = Request(url, headers={"User-Agent": UA, "Accept-Encoding":"identity"})
    with opener.open(req, timeout=timeout) as resp:
        final = resp.geturl()
        if not allowed(final, origin):
            raise ValueError("Unexpected final host")
        size = resp.headers.get("Content-Length")
        if size and int(size) > max_bytes:
            raise ValueError("Content-Length exceeds byte limit")
        body = resp.read(max_bytes + 1)
        if not body or len(body) > max_bytes:
            raise ValueError("Empty or oversized response")
        return body, final, resp.headers.get_content_type(), resp.headers.get_content_charset(), dict(resp.headers.items())

def acquire(entry, root, args, manifest):
    origin = host(entry["url"])
    seen = set()
    queue = [(entry["url"], None)]
    downloaded = 0
    while queue and downloaded < 1 + args.max_documents:
        url, parent = queue.pop(0)
        if url in seen:
            continue
        seen.add(url)
        item = {**entry, "requested_url":url, "parent_url":parent, "retrieved_at":now()}
        try:
            body, final, media, charset, headers = fetch(url, origin, args.timeout, args.max_bytes)
            digest = hashlib.sha256(body).hexdigest()
            ext = suffix(final, media, body)
            dest = root / "raw" / entry["domain"] / entry["id"] / (digest + ext)
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(body)
            item.update(status="downloaded-candidate", final_url=final, media_type=media, bytes=len(body),
                        sha256=digest, path=dest.relative_to(root).as_posix(),
                        http_last_modified=headers.get("Last-Modified"), etag=headers.get("ETag"))
            downloaded += 1
            if ext == ".html":
                page = Page()
                page.feed(body.decode(charset or "utf-8", errors="replace"))
                textpath = dest.with_suffix(".extracted.txt")
                textpath.write_text(page.text(), encoding="utf-8")
                item["extracted_path"] = textpath.relative_to(root).as_posix()
                item["extraction_note"] = "HTMLParser view, not verbatim raw bytes; includes navigation; review required"
                candidates = []
                for href in page.links:
                    link = urljoin(final, href).split("#",1)[0]
                    try:
                        if allowed(link, origin) and Path(urlsplit(link).path).suffix.lower() in EXT and link not in candidates:
                            candidates.append(link)
                    except ValueError:
                        pass
                item["document_links"] = candidates
                if parent is None and entry["follow_documents"]:
                    queue.extend((link, final) for link in candidates[:args.max_documents])
            print(f"OK {entry['id']} {len(body)} bytes {ext}", flush=True)
        except Exception as exc:
            item.update(status="failed", error=f"{type(exc).__name__}: {exc}")
            print(f"FAIL {entry['id']}: {exc}", flush=True)
        manifest.append(item)
        time.sleep(args.delay)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--domain", nargs="+", default=["all"])
    parser.add_argument("--output", type=Path, default=Path("results/acquisition"))
    parser.add_argument("--max-documents", type=int, default=3)
    parser.add_argument("--max-bytes", type=int, default=MAX_BYTES)
    parser.add_argument("--timeout", type=int, default=45)
    parser.add_argument("--delay", type=float, default=1.0)
    parser.add_argument("--plan", action="store_true")
    args = parser.parse_args()
    catalog = json.loads((ROOT/"sources.json").read_text(encoding="utf-8"))
    domains = {x["domain"] for x in catalog}
    if len(set(args.domain)) != len(args.domain) or ("all" in args.domain and args.domain != ["all"]) or set(args.domain)-domains-{"all"}:
        parser.error("Unknown or duplicate domain")
    if not 0 <= args.max_documents <= 10 or not 1 <= args.max_bytes <= 50*1024*1024 or not 1 <= args.timeout <= 180 or not 1 <= args.delay <= 60:
        parser.error("Invalid acquisition limits")
    selected = [x for x in catalog if args.domain == ["all"] or x["domain"] in args.domain]
    if args.plan:
        for x in selected:
            print(x["domain"], x["id"], x["url"])
        print(f"{len(selected)} seed URLs; at most {len(selected)*(1+args.max_documents)} requests excluding redirects")
        return 0
    args.output.mkdir(parents=True, exist_ok=True)
    manifest = []
    with tempfile.TemporaryDirectory(prefix="alive-acquisition-") as tmp:
        root = Path(tmp)
        for entry in selected:
            acquire(entry,root,args,manifest)
        (root/"manifest.json").write_text(json.dumps({"format":"alive-source-acquisition-v1","created_at":now(),
            "rights":"All candidates require reuse and privacy review; not evaluation records",
            "entries":manifest},ensure_ascii=False,indent=2),encoding="utf-8")
        (root/"catalog.json").write_text(json.dumps(selected,ensure_ascii=False,indent=2),encoding="utf-8")
        stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        archive = args.output / f"natural-sources-{stamp}.zip"
        with zipfile.ZipFile(archive,"x",compression=zipfile.ZIP_DEFLATED) as z:
            for path in sorted(root.rglob("*")):
                if path.is_file():
                    z.write(path,path.relative_to(root).as_posix())
        good = sum(x["status"] == "downloaded-candidate" for x in manifest)
        print(f"Downloaded {good}/{len(manifest)} candidates. ZIP: {archive.resolve()}")
        return 0 if good else 2

if __name__ == "__main__":
    sys.exit(main())
