import re
import unicodedata
from datetime import date, timedelta
from urllib.parse import unquote, urlsplit, urlunsplit


FIELD_TERMS = {
    "自然语言处理 NLP": ("natural language processing", "NLP", "自然语言处理"),
    "大语言模型 LLM": ("large language model", "LLM", "大语言模型"),
    "AI Agent": ("AI agent", "LLM agent", "autonomous agent", "智能体"),
    "检索增强生成 RAG": ("retrieval augmented generation", "RAG", "检索增强生成"),
    "计算机视觉 CV": ("computer vision", "计算机视觉"),
    "机器学习 ML": ("machine learning", "机器学习"),
    "信息安全": ("information security", "cybersecurity", "信息安全"),
    "全同态加密 FHE": ("fully homomorphic encryption", "FHE", "全同态加密"),
}
ARXIV_ID = re.compile(r"(?:\d{4}\.\d{4,5}|[a-z][a-z.\-]+/\d{7})(?:v\d+)?", re.I)
DOI = re.compile(r"10\.\d{4,}/[^\s]+", re.I)


def search_terms(fields, keywords):
    unique = {}
    field_terms = [FIELD_TERMS.get(field, (field,)) for field in fields]
    aliases = [group for group in FIELD_TERMS.values() if any(
        keyword.casefold().strip() in {term.casefold() for term in group} for keyword in keywords
    )]
    candidates = [*(group[0] for group in field_terms), *keywords,
                  *(term for group in [*field_terms, *aliases] for term in group)]
    for term in candidates:
        cleaned = " ".join(term.translate(str.maketrans({'"': ' ', '\\': ' '})).split())
        if cleaned and len(cleaned) <= 200:
            unique.setdefault(cleaned.casefold(), cleaned)
    selected = []
    budget = 2000
    for term in unique.values():
        # Both providers impose URL length constraints. UTF-8 bytes can expand when encoded.
        size = len(term.encode("utf-8")) * 3 + 50
        if size <= budget:
            selected.append(term)
            budget -= size
    return selected


def date_bounds(date_range, today=None):
    today = today or date.today()
    return (None if date_range == "all" else today - timedelta(days=int(date_range[:-1]) - 1), today)


def safe_url(value):
    if not isinstance(value, str) or not value.strip():
        return None
    value = value.strip()
    if re.search(r"[\s\\\x00-\x1f\x7f]", value):
        return None
    try:
        url = urlsplit(value)
        if url.scheme not in ("http", "https") or not url.hostname or url.username is not None:
            return None
        if url.port is not None and not (1 <= url.port <= 65535):
            return None
    except ValueError:
        return None
    return urlunsplit(url._replace(fragment=""))


def normalize_doi(value):
    value = unquote((value or "").strip()).casefold()
    value = re.sub(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", "", value)
    return value if DOI.fullmatch(value) else None


def arxiv_identifier(value):
    if not value:
        return None
    if safe_url(value):
        url = urlsplit(value)
        if url.hostname not in ("arxiv.org", "www.arxiv.org", "export.arxiv.org"):
            return None
        parts = url.path.strip("/").split("/", 1)
        if len(parts) != 2 or parts[0] not in ("abs", "pdf"):
            return None
        value = unquote(parts[1]).removesuffix(".pdf")
    return value if ARXIV_ID.fullmatch(value) else None


def clean_record(record, bounds):
    start, today = bounds
    title = " ".join((record.get("title") or "").split())
    external_id = (record.get("external_id") or "").strip()
    url = safe_url(record.get("url"))
    doi = normalize_doi(record.get("doi"))
    source = record["source"]
    if not title or title.casefold() == "untitled" or not external_id:
        return None
    raw_date = record.get("published_at")
    try:
        published = date.fromisoformat(raw_date) if raw_date else None
    except (TypeError, ValueError):
        return None
    if published and (published > today or (start and published < start)):
        return None
    if not published and (start or source != "cnki"):
        return None
    pdf_url = safe_url(record.get("pdf_url"))
    if source == "arxiv":
        version = arxiv_identifier(external_id)
        if not version or arxiv_identifier(url) != version:
            return None
        url = f"https://arxiv.org/abs/{version}"
        pdf_url = f"https://arxiv.org/pdf/{version}" if arxiv_identifier(pdf_url) == version else None
    elif source == "openalex":
        if not re.fullmatch(r"W[1-9]\d*", external_id):
            return None
        url = url or (f"https://doi.org/{doi}" if doi else f"https://openalex.org/{external_id}")
    elif source == "cnki":
        url = url or (f"https://doi.org/{doi}" if doi else None)
    else:
        return None
    return {**record, "title": title, "external_id": external_id, "doi": doi,
            "published_at": published.isoformat() if published else None, "url": url, "pdf_url": pdf_url}


def identity_keys(paper):
    keys = {f'{paper["source"]}:{paper["external_id"]}'}
    doi = paper.get("doi")
    if doi:
        keys.add(f"doi:{doi}")
    arxiv_id = arxiv_identifier(paper["external_id"]) if paper["source"] == "arxiv" else None
    arxiv_id = arxiv_id or arxiv_identifier(paper.get("url")) or arxiv_identifier(paper.get("pdf_url"))
    if arxiv_id:
        keys.add("arxiv:" + re.sub(r"v\d+$", "", arxiv_id.lower()))
    if doi and doi.startswith("10.48550/arxiv."):
        arxiv_id = arxiv_identifier(doi.removeprefix("10.48550/arxiv."))
        if arxiv_id:
            keys.add("arxiv:" + re.sub(r"v\d+$", "", arxiv_id.lower()))
    return keys


def tokens(text):
    text = unicodedata.normalize("NFKC", text).casefold()
    return tuple(re.findall(r"[a-z0-9]+|[\u3400-\u9fff]|[^\W\d_]+", text))


def match_score(words, term, phrase_weight, word_weight):
    if not term:
        return 0
    if any(words[i:i + len(term)] == term for i in range(len(words) - len(term) + 1)):
        return phrase_weight
    vocabulary = set(words)
    if len(term) > 1 and all(word in vocabulary or word + "s" in vocabulary for word in term):
        return word_weight
    if len(term) == 1 and term[0] + "s" in vocabulary:
        return phrase_weight
    return 0


def rank_records(records, terms, bounds, preferred_ids=()):
    terms = [(term, tokens(term)) for term in terms]
    ranked = []
    for record in records:
        paper = clean_record(record, bounds)
        if paper is None:
            continue
        title, abstract, venue = (tokens(paper.get(field) or "") for field in ("title", "abstract", "venue"))
        matches = [(label, match_score(title, term, 12, 7), match_score(abstract, term, 5, 2))
                   for label, term in terms]
        score = max((title_score + abstract_score for _, title_score, abstract_score in matches), default=0)
        if score:
            score += max(match_score(venue, term, 2, 1) for _, term in terms)
        matches.sort(key=lambda match: (match[1] + match[2], match[1]), reverse=True)
        paper["matches"] = [
            {"term": label, "field": "title" if title_score else "abstract"}
            for label, title_score, abstract_score in matches
            if title_score or abstract_score
        ][:3]
        paper["relevance"] = score
        ranked.append(paper)
    ranked.sort(key=lambda paper: (paper["relevance"], paper["published_at"] or "",
                                  paper["source"], paper["external_id"]), reverse=True)

    # Join records by any shared identifier, including links between multiple aliases.
    parents = list(range(len(ranked)))
    owners = {}

    def root(index):
        while parents[index] != index:
            parents[index] = parents[parents[index]]
            index = parents[index]
        return index

    for index, paper in enumerate(ranked):
        for key in identity_keys(paper):
            if key in owners:
                parents[root(index)] = root(owners[key])
            owners[key] = index
    groups = {}
    for index, paper in enumerate(ranked):
        groups.setdefault(root(index), []).append(paper)
    output = []
    for group in groups.values():
        if terms and not group[0]["relevance"]:
            continue
        representative = next((item for item in group
                               if item.get("id") in preferred_ids and (not terms or item["matches"])), group[0])
        sources = sorted({item["source"] for item in group})
        output.append({**representative, "relevance": group[0]["relevance"], "sources": sources})
    return output
