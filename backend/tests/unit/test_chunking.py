from pathlib import Path

from app.rag.chunking import TextLine, chunk_lines, estimate_tokens
from app.rag.ingestion import LOADERS, clean_lines

KB = Path(__file__).resolve().parents[3] / "knowledge_base"


def test_each_section_is_a_chunk_with_its_heading():
    lines = [
        TextLine(t) for t in ("Notice", "## 1. Scope", "All staff.", "## 2. Rules", "Be kind.")
    ]
    chunks = chunk_lines(lines, 700, 100)
    assert [(c.index, c.section, c.content) for c in chunks] == [
        (0, "1. Scope", "Notice All staff."),
        (1, "2. Rules", "Be kind."),
    ]


def test_long_sections_split_with_overlap_and_respect_the_limit():
    sentences = [f"Sentence number {i} has exactly eight words here." for i in range(60)]
    chunks = chunk_lines([TextLine("## 1. Long"), TextLine(" ".join(sentences))], 100, 30)
    assert len(chunks) > 3
    assert all(c.token_count <= 105 for c in chunks)
    for left, right in zip(chunks, chunks[1:], strict=False):
        assert right.content.split(". ")[0] in left.content
    joined = " ".join(c.content for c in chunks)
    assert all(s in joined for s in sentences)


def test_a_run_on_sentence_cannot_exceed_the_limit():
    chunks = chunk_lines([TextLine("word " * 1000)], 100, 10)
    assert max(c.token_count for c in chunks) <= 102


def test_pages_follow_the_text():
    lines = [TextLine("## 1. One", 1), TextLine("First.", 1), TextLine("## 2. Two", 2),
             TextLine("Second.", 3)]  # fmt: skip
    assert [c.page for c in chunk_lines(lines, 700, 100)] == [1, 2]


def test_empty_input_gives_no_chunks():
    assert chunk_lines([], 700, 100) == []


def test_token_estimate_scales_with_words():
    assert estimate_tokens("one two three") == 4


def test_every_supported_format_yields_metadata_and_text():
    seen = set()
    for path in [*KB.glob("hr/*"), *KB.glob("it/*")]:
        loaded = LOADERS[path.suffix](path)
        assert {"title", "department", "category", "version", "effective_date"} <= set(
            loaded.metadata
        ), path.name
        text = " ".join(line.text for line in clean_lines(loaded.lines))
        assert "Fictional demonstration policy" in text, path.name
        has_pages = any(line.page for line in loaded.lines)
        assert has_pages == (path.suffix == ".pdf")
        seen.add(path.suffix)
    assert seen == {".pdf", ".docx", ".txt", ".md"}
