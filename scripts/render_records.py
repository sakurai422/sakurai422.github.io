"""Render the shared academic records into HTML and LuaLaTeX fragments."""

import argparse
import json
from html import escape
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
SELF_NAMES = {"Shun Sakurai", "櫻井 舜"}
AUTHORSHIP = (
    ("first-author", "First-author publications (including co-first authorship)", "主著（筆頭著者・共同第一著者）"),
    ("co-authored", "Co-authored publications", "共著（筆頭著者・共同第一著者以外）"),
)
CATEGORIES = (
    ("journal", "journal-papers", "Journal Papers", "査読付き学術論文誌"),
    ("international", "international-conferences", "International Conferences & Workshops", "国際会議・ワークショップ"),
    ("domestic", "domestic-conferences", "Domestic Conferences", "国内学会・研究会"),
    ("technical_report", "technical-reports", "Technical Reports", "技術報告"),
)
EQUAL_NOTE = {"en": "* Equal contribution (co-first authors)", "ja": "* 共同第一著者（同等の貢献）"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def is_text(value):
    return isinstance(value, str) and bool(value.strip()) and "\n" not in value and "\r" not in value


def localized(value):
    return isinstance(value, dict) and all(is_text(value.get(lang)) for lang in ("en", "ja"))


def read_array(path):
    items = json.loads(path.read_text(encoding="utf-8"))
    require(isinstance(items, list), f"{path.relative_to(ROOT)} must contain a JSON array")
    for item in items:
        require(isinstance(item, dict), f"{path.relative_to(ROOT)} must contain JSON objects")
    return items


def load_records():
    data_dir = ROOT / "data"
    awards = read_array(data_dir / "awards.json")
    publications = []
    for category, *_ in CATEGORIES:
        path = data_dir / "publications" / f"{category}.json"
        for pub in read_array(path):
            require("category" not in pub, f"Category is determined by the file: {path.relative_to(ROOT)}")
            publications.append({**pub, "category": category})
    return {"awards": awards, "publications": publications}


def validate(records):
    for key in ("awards", "publications"):
        items = records[key]
        require(isinstance(items, list), f"{key} must be an array")
        ids = set()
        for item in items:
            record_id = item["id"]
            require(is_text(record_id) and record_id not in ids, f"Invalid or duplicate {key} ID: {record_id}")
            ids.add(record_id)
            require(type(item["year"]) is int and 1900 <= item["year"] <= 2999, f"Invalid year: {record_id}")
    awards = {award["id"]: award for award in records["awards"]}
    for award in awards.values():
        require(localized(award["title"]), f"Invalid award title: {award['id']}")
        for field in ("detail", "publication_label"):
            require(field not in award or localized(award[field]), f"Invalid {field}: {award['id']}")
    for pub in records["publications"]:
        record_id = pub["id"]
        require(is_text(pub["title"]), f"Invalid publication title: {record_id}")
        require(pub["language"] in ("en", "ja"), f"Invalid language: {record_id}")
        require(pub["category"] in {c[0] for c in CATEGORIES}, f"Unknown category: {record_id}")
        authors = pub["authors"]
        require(isinstance(authors, list) and all(is_text(a) for a in authors), f"Invalid authors: {record_id}")
        require(sum(a in SELF_NAMES for a in authors) == 1, f"Expected exactly one own name: {record_id}")
        cofirst = pub.get("co_first_authors", [])
        require(isinstance(cofirst, list) and all(a in authors for a in cofirst), f"Unknown co-first author: {record_id}")
        require(not cofirst or (len(set(cofirst)) >= 2 and authors[0] in cofirst), f"Invalid co-first authors: {record_id}")
        citation = pub["citation"]
        require(isinstance(citation, list) and citation and all(is_text(c) for c in citation), f"Invalid citation: {record_id}")
        award_ids = pub.get("award_ids", [])
        require(isinstance(award_ids, list) and all(a in awards for a in award_ids), f"Unknown award ID: {record_id}")
        require("distinction" not in pub or localized(pub["distinction"]), f"Invalid distinction: {record_id}")
        require("award_separator" not in pub or localized(pub["award_separator"]), f"Invalid award separator: {record_id}")
        links = pub.get("links", [])
        require(isinstance(links, list), f"Invalid links: {record_id}")
        for link in links:
            url = link["url"]
            require(is_text(url) and not any(c.isspace() or c in "{}\\" for c in url), f"Invalid URL: {record_id}")
            parsed = urlsplit(url)
            require(parsed.scheme in ("https", "http") and parsed.netloc, f"Invalid URL: {record_id}")
            require(localized(link["label"]), f"Invalid link label: {record_id}")
    return awards


def newest_first(items):
    # Python's stable sort preserves the JSON order within a year.
    return sorted(items, key=lambda item: -item["year"])


def first_author(pub):
    return pub["authors"][0] in SELF_NAMES or any(a in SELF_NAMES for a in pub.get("co_first_authors", []))


def publication_groups(publications):
    for index, (anchor, en, ja) in enumerate(AUTHORSHIP):
        groups = []
        for category, suffix, label_en, label_ja in CATEGORIES:
            items = newest_first(p for p in publications if p["category"] == category and first_author(p) == (index == 0))
            if items:
                group_anchor = suffix if index == 0 else f"co-authored-{suffix}"
                groups.append((group_anchor, label_en, label_ja, items))
        if groups:
            yield anchor, en, ja, groups


def distinction(pub, awards):
    labels = [awards[a].get("publication_label", awards[a]["title"]) for a in pub.get("award_ids", [])]
    if "distinction" in pub:
        labels.append(pub["distinction"])
    separators = pub.get("award_separator", {"en": " · ", "ja": "・"})
    return {lang: separators[lang].join(label[lang] for label in labels) for lang in ("en", "ja")} if labels else None


def translated(tag, value, class_name=""):
    attr = f' class="{class_name}"' if class_name else ""
    return f'<{tag}{attr} data-ja="{escape(value["ja"])}">{escape(value["en"])}</{tag}>'


def heading(level, anchor, en, ja):
    return f'<h{level} id="{anchor}"><a class="heading-link" href="#{anchor}" data-ja="{escape(ja)}">{escape(en)}</a></h{level}>'


def awards_html(awards):
    lines = ['        <dl class="cv-list">']
    for award in newest_first(awards):
        lines += ['          <div class="cv-row">', f'            <dt>{award["year"]}</dt>', '            <dd>']
        lines.append('              ' + translated("span", award["title"], "award-title"))
        if "detail" in award:
            lines.append('              ' + translated("span", award["detail"], "cv-detail"))
        lines += ['            </dd>', '          </div>']
    return "\n".join(lines + ['        </dl>'])


def publication_html(pub, awards):
    authors = []
    for name in pub["authors"]:
        author = escape(name) + ("<sup>*</sup>" if name in pub.get("co_first_authors", []) else "")
        authors.append(f"<strong>{author}</strong>" if name in SELF_NAMES else author)
    lines = [
        f'            <li lang="{pub["language"]}">',
        f'              <p class="publication-title">{escape(pub["title"])}</p>',
        f'              <p class="publication-authors">{", ".join(authors)}</p>',
    ]
    if pub.get("co_first_authors"):
        lines.append('              ' + translated("p", EQUAL_NOTE, "publication-authors"))
    lines.extend(f'              <p class="publication-venue">{escape(citation)}</p>' for citation in pub["citation"])
    note = distinction(pub, awards)
    if note:
        lines.append('              ' + translated("p", note, "distinction"))
    links = [
        f'<a href="{escape(link["url"])}" data-ja="{escape(link["label"]["ja"])}">{escape(link["label"]["en"])}</a>'
        for link in pub.get("links", [])
    ]
    if links:
        lines.append(f'              <p class="publication-links">{" · ".join(links)}</p>')
    return lines + ['            </li>']


def publications_html(publications, awards):
    lines = []
    for anchor, en, ja, groups in publication_groups(publications):
        lines += ['      <section class="subsection authorship-section">', '        ' + heading(3, anchor, en, ja)]
        for group_anchor, label_en, label_ja, items in groups:
            lines += ['        <div class="publication-group">', '          ' + heading(4, group_anchor, label_en, label_ja)]
            lines.append('          <ol class="publication-list">')
            for pub in items:
                lines.extend(publication_html(pub, awards))
            lines += ['          </ol>', '        </div>']
        lines.append('      </section>')
    return "\n".join(lines)


TEX_ESCAPES = str.maketrans({
    "\\": r"\textbackslash{}", "{": r"\{", "}": r"\}", "$": r"\$", "&": r"\&", "#": r"\#",
    "%": r"\%", "_": r"\_", "~": r"\textasciitilde{}", "^": r"\textasciicircum{}",
})


def tex(value):
    return value.translate(TEX_ESCAPES)


def tex_url(value):
    # These escapes also protect URLs when passed through the publication macro.
    return value.translate(str.maketrans({c: "\\" + c for c in "#%&_"}))


def tex_record(command, *args):
    return "\\" + command + "{" + args[0] + "}\n" + "\n".join("  {" + arg + "}" for arg in args[1:])


def awards_tex(awards):
    return "\n\n".join(
        tex_record("cvrecord", str(award["year"]), tex(award["title"]["en"]), tex(award.get("detail", {}).get("en", "")))
        for award in newest_first(awards)
    )


def publication_tex(pub, awards):
    authors = []
    for name in pub["authors"]:
        author = tex(name) + (r"\textsuperscript{*}" if name in pub.get("co_first_authors", []) else "")
        authors.append(r"\textbf{" + author + "}" if name in SELF_NAMES else author)
    extra = []
    if pub.get("co_first_authors"):
        extra.append(tex(EQUAL_NOTE["en"]))
    tail = []
    note = distinction(pub, awards)
    if note:
        tail.append(r"\textbf{" + tex(note["en"]) + "}")
    for link in pub.get("links", []):
        tail.append(r"\href{" + tex_url(link["url"]) + r"}{\underline{" + tex(link["label"]["en"]) + "}}")
    if tail:
        extra.append(r" \enspace ".join(tail))
    return tex_record("publication", tex(pub["title"]), ", ".join(authors), r"\\ ".join(map(tex, pub["citation"])), r"\\ ".join(extra))


def publications_tex(publications, awards):
    lines = []
    for _, en, _, groups in publication_groups(publications):
        lines.extend([r"\subsection*{" + tex(en) + "}", ""])
        for _, label_en, _, items in groups:
            lines.extend([r"\subsubsection*{" + tex(label_en) + "}", r"\begin{enumerate}"])
            lines.append("\n\n".join(publication_tex(pub, awards) for pub in items))
            lines.extend([r"\end{enumerate}", ""])
    return "\n".join(lines).rstrip()


def replace_region(html, name, content):
    start, end = f"<!-- BEGIN GENERATED {name} -->", f"<!-- END GENERATED {name} -->"
    require(html.count(start) == html.count(end) == 1, f"Missing or duplicate HTML markers: {name}")
    before, rest = html.split(start)
    old, after = rest.split(end)
    indentation = old.rsplit("\n", 1)[-1]
    return before + start + "\n" + content + "\n" + indentation + end + after


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Validate the data and check that index.html is up to date")
    args = parser.parse_args()
    records = load_records()
    awards = validate(records)
    publications = records["publications"]
    path = ROOT / "index.html"
    original = path.read_text(encoding="utf-8")
    html = replace_region(original, "AWARDS", awards_html(awards.values()))
    html = replace_region(html, "PUBLICATIONS", publications_html(publications, awards))
    if args.check:
        require(html == original, "index.html is stale; run python3 scripts/render_records.py")
    else:
        if html != original:
            path.write_text(html, encoding="utf-8")
        build = ROOT / "cv" / "build"
        build.mkdir(parents=True, exist_ok=True)
        for name, content in (("awards", awards_tex(awards.values())), ("publications", publications_tex(publications, awards))):
            target = build / f"{name}.tex"
            output = "% Generated from JSON files in data/. Do not edit.\n\n" + content + "\n"
            if not target.exists() or target.read_text(encoding="utf-8") != output:
                target.write_text(output, encoding="utf-8")
    print(f"{'Checked' if args.check else 'Rendered'} {len(awards)} awards and {len(publications)} publications")


if __name__ == "__main__":
    main()
