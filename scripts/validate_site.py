from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit


ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / "index.html"
PRIVACY = ROOT / "privacy.html"
STYLES = ROOT / "styles.css"
SCRIPT = ROOT / "script.js"
REQUIRED_SECTIONS = {"home": "header", "collection": "section",
                     "waitlist": "section", "contact": "section"}
REQUIRED_FORM_HOOKS = {"waitlist-form": "form", "contact-form": "form",
                       "waitlist-status": "p", "form-status": "p"}


class Page(HTMLParser):
    def __init__(self, text: str):
        super().__init__(convert_charrefs=True)
        self.ids: list[str] = []
        self.tags: dict[str, str] = {}
        self.references: list[str] = []
        self.feed(text)
        self.close()

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if values.get("id"):
            element_id = values["id"]
            self.ids.append(element_id)
            self.tags[element_id] = tag
        for attr in ("href", "src"):
            if values.get(attr) is not None:
                self.references.append(values[attr])


def local_reference(raw, source, pages):
    try:
        link = urlsplit(raw)
    except ValueError:
        return f"Invalid reference: {raw}"
    if link.scheme or link.netloc or raw.startswith("//"):
        return None
    path = unquote(link.path)
    if path.startswith("/"):
        target = ROOT / path.lstrip("/")
    elif path:
        target = source.parent / path
    else:
        target = source
    target = target.resolve()
    if not target.is_relative_to(ROOT):
        return f"Reference leaves site root: {raw}"
    if target.is_dir():
        target = target / "index.html"
    if not target.is_file():
        return f"Missing local target: {raw}"
    if link.fragment and target.suffix == ".html":
        page = pages.get(target)
        if page is None:
            page = Page(target.read_text(encoding="utf-8"))
        if unquote(link.fragment) not in page.tags:
            return f"Missing anchor: {raw}"
    return None


def main() -> int:
    errors: list[str] = []
    for path in (INDEX, PRIVACY, STYLES, SCRIPT, ROOT / "images/logo.svg"):
        if not path.is_file():
            errors.append(f"Missing required file: {path.relative_to(ROOT)}")

    pages = {}
    if INDEX.is_file():
        html = INDEX.read_text(encoding="utf-8")
        pages[INDEX] = page = Page(html)
        js = SCRIPT.read_text(encoding="utf-8") if SCRIPT.is_file() else ""
        if "your-form-id" in html or "formspree.io" in html:
            errors.append("Placeholder form endpoint still exists in index.html.")
        if "admin@branchoffholdings.com" not in html and "admin@branchoffholdings.com" not in js:
            errors.append("A live contact destination is missing.")
        for section_id, tag in REQUIRED_SECTIONS.items():
            if page.tags.get(section_id) != tag:
                errors.append(f"Missing required section id: {section_id}")
        for hook, tag in REQUIRED_FORM_HOOKS.items():
            if page.tags.get(hook) != tag:
                errors.append(f"Missing required {tag} hook: {hook}")
    if PRIVACY.is_file():
        pages[PRIVACY] = Page(PRIVACY.read_text(encoding="utf-8"))
    for source, page in pages.items():
        for element_id, count in Counter(page.ids).items():
            if count > 1:
                errors.append(f"{source.name}: Duplicate id: {element_id}")
        for raw in dict.fromkeys(page.references):
            error = local_reference(raw, source, pages)
            if error:
                errors.append(f"{source.name}: {error}")

    if errors:
        for error in errors:
            print(f"ERROR: {error}")
        return 1

    print("Brand site validation passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
