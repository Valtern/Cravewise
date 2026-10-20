"""Acquire the official Windows CUDA wheel with its publisher SHA-256."""

from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit

import httpx
from verified_download import download


class Links(HTMLParser):
    links = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.links.extend(value for key, value in attrs if key == "href")


if __name__ == "__main__":
    base = "https://download.pytorch.org/whl/cu128/torch/"
    parser = Links()
    parser.feed(httpx.get(base, timeout=60).raise_for_status().text)
    candidates = [
        urljoin(base, u)
        for u in parser.links
        if "torch-2.11.0" in u and "cp311-cp311-win_amd64" in u
    ]
    if len(candidates) != 1:
        raise ValueError("Expected exactly one official pinned wheel")
    url = candidates[0]
    sha = urlsplit(url).fragment.removeprefix("sha256=")
    url = url.split("#")[0]
    with httpx.Client(follow_redirects=True, timeout=60) as client:
        probe = client.get(url, headers={"Range": "bytes=0-0"}).raise_for_status()
    size = int(probe.headers["content-range"].split("/")[-1])
    directory = Path(__file__).resolve().parents[1] / ".sites-runtime/wheels"
    directory.mkdir(parents=True, exist_ok=True)
    download(url, directory / unquote(urlsplit(url).path.rsplit("/", 1)[-1]), size, sha, workers=8)
