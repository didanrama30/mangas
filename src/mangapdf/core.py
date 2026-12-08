"""Core logic: find images on a web page, download them, and merge them into one PDF.

This module has no UI code. Progress and messages are reported through callbacks,
so the same logic drives both the command-line interface and the TUI.
"""

from __future__ import annotations

import io
import re
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path
from typing import Callable
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup
from PIL import Image

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
    ),
    "Accept": "image/avif,image/webp,image/apng,image/*,*/*;q=0.8",
}

# Attributes commonly used for lazy-loaded images
LAZY_ATTRS = ["data-src", "data-lazy-src", "data-original", "data-url", "data-srcset", "src"]
IMG_EXT_RE = re.compile(r"\.(jpe?g|png|webp|gif|bmp|avif)(\?.*)?$", re.I)

LogFn = Callable[[str], None]
ProgressFn = Callable[[int, int], None]


class ScrapeError(Exception):
    """A failure worth showing to the user as a plain message."""


class Cancelled(Exception):
    """Raised when the job is cancelled by the user."""


@dataclass
class Job:
    url: str
    output: str | None = None
    output_dir: Path | None = None
    min_size: int = 200
    workers: int = 8


def normalize_url(url: str) -> str:
    url = url.strip()
    if url and not url.startswith(("http://", "https://")):
        url = "https://" + url
    return url


def pick_from_srcset(srcset: str) -> str:
    """Return the URL with the largest width from a srcset attribute."""
    best_url, best_w = "", -1.0
    for part in srcset.split(","):
        bits = part.strip().split()
        if not bits:
            continue
        w = 0.0
        if len(bits) > 1:
            num = re.sub(r"[^\d.]", "", bits[1])
            try:
                w = float(num) if num else 0.0
            except ValueError:
                w = 0.0
        if w > best_w:
            best_url, best_w = bits[0], w
    return best_url


def extract_image_urls(html: str, base_url: str) -> list[str]:
    soup = BeautifulSoup(html, "html.parser")
    urls: list[str] = []

    for tag in soup.find_all(["img", "source"]):
        url = ""
        for attr in LAZY_ATTRS:
            val = (tag.get(attr) or "").strip()
            if not val or val.startswith("data:"):
                continue
            url = pick_from_srcset(val) if "srcset" in attr else val
            if url:
                break
        if not url and tag.get("srcset"):
            url = pick_from_srcset(tag["srcset"])
        if url and not url.startswith("data:"):
            urls.append(urljoin(base_url, url))

    # Fallback: <a href> links that point straight at an image file
    for a in soup.find_all("a", href=True):
        if IMG_EXT_RE.search(a["href"]):
            urls.append(urljoin(base_url, a["href"]))

    # Remove duplicates, keep order
    return list(dict.fromkeys(urls))


def to_rgb(img: Image.Image) -> Image.Image:
    """PDF has no transparency or palette mode, so flatten onto white RGB."""
    if img.mode in ("RGBA", "LA", "P"):
        img = img.convert("RGBA")
        bg = Image.new("RGB", img.size, (255, 255, 255))
        bg.paste(img, mask=img.split()[-1])
        return bg
    if img.mode != "RGB":
        return img.convert("RGB")
    return img


def download_image(session: requests.Session, url: str, referer: str) -> Image.Image:
    r = session.get(url, headers={"Referer": referer}, timeout=30)
    r.raise_for_status()
    img = Image.open(io.BytesIO(r.content))
    img.load()
    return to_rgb(img)


def default_pdf_name(url: str) -> str:
    parsed = urlparse(url)
    path = parsed.path.strip("/") or parsed.netloc
    name = re.sub(r"[^\w\-]+", "_", path)[:80].strip("_") or "output"
    return f"{name}.pdf"


def make_session(workers: int) -> requests.Session:
    session = requests.Session()
    session.headers.update(HEADERS)
    adapter = requests.adapters.HTTPAdapter(pool_connections=workers, pool_maxsize=workers)
    session.mount("http://", adapter)
    session.mount("https://", adapter)
    return session


def run(
    job: Job,
    log: LogFn = print,
    progress: ProgressFn | None = None,
    cancel: threading.Event | None = None,
) -> Path:
    """Run a full scrape. Returns the path of the written PDF.

    Raises ScrapeError for user-facing failures and Cancelled if `cancel` is set.
    """
    url = normalize_url(job.url)
    if not url:
        raise ScrapeError("URL is empty.")

    workers = max(1, job.workers)
    session = make_session(workers)

    log(f"Opening {url} ...")
    try:
        resp = session.get(url, timeout=30)
        resp.raise_for_status()
    except requests.RequestException as e:
        raise ScrapeError(f"Could not open the page: {e}") from e

    img_urls = extract_image_urls(resp.text, resp.url)
    log(f"Found {len(img_urls)} image URLs.")
    if not img_urls:
        raise ScrapeError("No images found. The page may load its images with JavaScript.")

    # Results are stored by index so the page order matches the HTML order
    total = len(img_urls)
    results: list[Image.Image | None] = [None] * total
    done = 0
    if progress:
        progress(0, total)

    pool = ThreadPoolExecutor(max_workers=workers)
    try:
        futures = {pool.submit(download_image, session, u, resp.url): i for i, u in enumerate(img_urls)}
        for fut in as_completed(futures):
            if cancel is not None and cancel.is_set():
                raise Cancelled()
            i = futures[fut]
            done += 1
            try:
                img = fut.result()
            except Exception as e:  # noqa: BLE001 - any failure just skips that image
                log(f"[skip] {img_urls[i]} -> {e}")
                img = None
            if img is not None and (img.width < job.min_size or img.height < job.min_size):
                log(f"[skip] too small ({img.width}x{img.height}): {img_urls[i]}")
                img = None
            results[i] = img
            if progress:
                progress(done, total)
    finally:
        pool.shutdown(wait=False, cancel_futures=True)

    images = [img for img in results if img is not None]
    if not images:
        raise ScrapeError("No valid images to put in the PDF.")

    out = Path(job.output or default_pdf_name(resp.url))
    if out.suffix.lower() != ".pdf":
        out = out.with_name(out.name + ".pdf")
    if job.output_dir and not out.is_absolute():
        out = Path(job.output_dir).expanduser() / out
    out.parent.mkdir(parents=True, exist_ok=True)

    log(f"Writing {len(images)} pages to PDF ...")
    images[0].save(out, "PDF", save_all=True, append_images=images[1:], resolution=100.0)
    return out.resolve()
