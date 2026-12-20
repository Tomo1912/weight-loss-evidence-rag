"""Phase 2: turn each downloaded XML article into clean text fragments (chunks).

Run:  python src/parse_and_chunk.py
Result: data/chunks.jsonl, one JSON object per fragment, with everything we
need to cite it later (article title, section, year, link).
"""
import json
import re

from lxml import etree

import config


def clean(text):
    text = re.sub(r"\s+", " ", text or "")
    text = re.sub(r"\s+([.,;:)])", r"\1", text)  # "word ." -> "word."
    text = re.sub(r"\(\s*\)|\[\s*[,\s–-]*\]", "", text)  # empty citation brackets
    return text.strip()


def element_text(el):
    """All text inside an element, without footnote/table-wrap noise."""
    for junk in el.xpath(".//table-wrap | .//fig | .//disp-formula | .//fn"):
        junk.getparent().remove(junk)
    return clean("".join(el.itertext()))


def should_skip(section_title):
    t = section_title.lower()
    return any(k in t for k in config.SKIP_SECTION_KEYWORDS)


def extract_sections(xml_bytes):
    """Return a list of (section_title, [paragraphs]) in reading order."""
    root = etree.fromstring(xml_bytes, parser=etree.XMLParser(recover=True, huge_tree=True))
    sections = []

    abstract = root.find(".//front//abstract")
    if abstract is not None:
        paras = [element_text(p) for p in abstract.iter("p")]
        sections.append(("Abstract", [p for p in paras if p]))

    body = root.find(".//body")
    if body is None:
        return sections

    def walk(sec, parent_title):
        title_el = sec.find("title")
        title = clean("".join(title_el.itertext())) if title_el is not None else ""
        full_title = f"{parent_title} > {title}" if parent_title and title else (title or parent_title)
        if should_skip(full_title):
            return
        paras = [element_text(p) for p in sec.findall("p")]
        paras = [p for p in paras if p]
        if paras:
            sections.append((full_title or "Body", paras))
        for child in sec.findall("sec"):
            walk(child, full_title)

    # paragraphs sitting directly in <body> (some articles have no <sec>)
    loose = [element_text(p) for p in body.findall("p")]
    if any(loose):
        sections.append(("Body", [p for p in loose if p]))
    for sec in body.findall("sec"):
        walk(sec, "")
    return sections


def chunk_paragraphs(paragraphs):
    """Pack whole paragraphs into ~CHUNK_WORDS fragments with a small overlap.
    A paragraph longer than CHUNK_WORDS is split by words."""
    words_per_para = [p.split() for p in paragraphs]
    chunks, current = [], []
    for words in words_per_para:
        if len(words) > config.CHUNK_WORDS:  # very long paragraph: split it
            if current:
                chunks.append(current)
                current = current[-config.OVERLAP_WORDS:]
            step = config.CHUNK_WORDS - config.OVERLAP_WORDS
            for i in range(0, len(words), step):
                chunks.append(current + words[i:i + config.CHUNK_WORDS])
                current = []
            current = chunks[-1][-config.OVERLAP_WORDS:]
            continue
        if len(current) + len(words) > config.CHUNK_WORDS and current:
            chunks.append(current)
            current = current[-config.OVERLAP_WORDS:]
        current = current + words
    if current and (not chunks or current != chunks[-1][-len(current):]):
        chunks.append(current)
    return [" ".join(c) for c in chunks if len(c) >= config.MIN_CHUNK_WORDS]


def main():
    metas = {}
    for line in config.METADATA_FILE.read_text(encoding="utf-8").splitlines():
        m = json.loads(line)
        metas[m["pmcid"]] = m

    total = 0
    with config.CHUNKS_FILE.open("w", encoding="utf-8") as out:
        for xml_path in sorted(config.RAW_XML_DIR.glob("*.xml")):
            pmcid = xml_path.stem
            meta = metas.get(pmcid)
            if meta is None:
                continue
            sections = extract_sections(xml_path.read_bytes())
            n = 0
            for section_title, paras in sections:
                for text in chunk_paragraphs(paras):
                    out.write(json.dumps({
                        "chunk_id": f"{pmcid}-{n:03d}",
                        "pmcid": pmcid,
                        "title": meta["title"],
                        "section": section_title,
                        "year": meta["year"],
                        "journal": meta["journal"],
                        "doi": meta["doi"],
                        "url": meta["url"],
                        "license": meta["license"],
                        "text": text,
                    }, ensure_ascii=False) + "\n")
                    n += 1
            total += n
            print(f"{pmcid}: {len(sections)} sections -> {n} chunks")
    print(f"\nTotal: {total} chunks from {len(metas)} articles -> {config.CHUNKS_FILE}")


if __name__ == "__main__":
    main()
