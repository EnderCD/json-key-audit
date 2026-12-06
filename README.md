# JSON Key Audit

A dependency-free Python CLI for catching two problems that permissive JSON
parsers can hide: duplicate object keys and the invalid numeric constants
`NaN`, `Infinity`, and `-Infinity`. It never modifies input files.

## Usage

Requires Python 3.10 or newer. From the project directory:

```sh
python -m json_key_audit example.json
python -m json_key_audit settings.json data.json
python -m unittest discover -v
```

A diagnostic includes the file and its JSON Pointer. For example:

```text
"data.json": "/items/0/label": duplicate key (occurrence 2)
"data.json": "/threshold": non-finite constant NaN is not valid JSON
```

JSON Pointer uses zero-based array indices, `~0` for a literal `~`, and `~1`
for a literal slash. The root pointer is the empty string `""`. When duplicated
members share one pointer, the duplicate diagnostic includes the occurrence
number; their values are still inspected separately. Findings are reported in
a deterministic traversal order. JSON syntax errors report parser line and
column information instead.

Exit codes: **0** clean, **1** audit findings, **2** unreadable, oversized or
malformed input or invalid command usage. Status 2 takes precedence when
checking several files. Input is UTF-8 with or without a BOM, up to 16 MiB
per file. This is not a JSON Schema validator. The example data is fictional.

Licensed under the MIT License.
