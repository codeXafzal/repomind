"""Python definition-aware chunks with overlapping line windows for other code."""
import ast
from itertools import zip_longest

MAX_CHUNKS = 900


def chunk_file(path, content, chunk_size=60, overlap=10, offset=0, symbol=""):
    if not 0 <= overlap < chunk_size:
        raise ValueError("Expected 0 <= overlap < chunk_size")
    lines = content.splitlines()
    chunks = []
    start = 0
    while start < len(lines):
        end = min(start + chunk_size, len(lines))
        while end > start + 1 and len("\n".join(lines[start:end])) > 2400:
            end -= 1
        text = "\n".join(lines[start:end])
        for pos in range(0, len(text), 2400):
            piece = text[pos:pos+2400]
            if piece.strip():
                chunks.append(dict(path=path, start_line=offset+start+1, end_line=offset+end,
                                   content=piece, symbol=symbol))
        if end == len(lines):
            break
        start = end - min(overlap, (end-start)//2)
    return chunks


def code_chunks(path, content):
    if not path.lower().endswith(".py"):
        return chunk_file(path, content)
    try:
        tree = ast.parse(content)
    except (SyntaxError, ValueError, RecursionError):
        return chunk_file(path, content)
    lines = content.splitlines()
    regions = []

    def collect(body, prefix=""):
        for node in body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                start = min([node.lineno] + [d.lineno for d in node.decorator_list]) - 1
                name = prefix + node.name
                # Index class headers and methods separately, including class-level fields.
                if isinstance(node, ast.ClassDef):
                    methods = [m for m in node.body if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))]
                    header_end = min([min([m.lineno]+[d.lineno for d in m.decorator_list])-1 for m in methods], default=node.end_lineno)
                    regions.append((start, header_end, name))
                    collect(methods, name+".")
                else:
                    regions.append((start, node.end_lineno, name))

    collect(tree.body)
    if not regions:
        return chunk_file(path, content)
    chunks = []
    cursor = 0
    for start, end, name in sorted(regions):
        if start > cursor:
            chunks.extend(chunk_file(path, "\n".join(lines[cursor:start]), offset=cursor))
        chunks.extend(chunk_file(path, "\n".join(lines[start:end]), offset=start, symbol=name))
        cursor = max(cursor, end)
    if cursor < len(lines):
        chunks.extend(chunk_file(path, "\n".join(lines[cursor:]), offset=cursor))
    return chunks


def chunk_repository(files):
    by_file = [code_chunks(f["path"], f["content"]) for f in files]
    # Round-robin coverage prevents the first large file consuming the whole budget.
    result = []
    for group in zip_longest(*by_file):
        for chunk in group:
            if chunk:
                result.append(chunk)
                if len(result) >= MAX_CHUNKS:
                    return result
    return result
