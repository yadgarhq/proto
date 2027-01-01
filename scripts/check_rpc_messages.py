#!/usr/bin/env python3
"""Fail when a *Request or *Response message is not used by any rpc.

Every message whose name ends in `Request` or `Response`, in any .proto file
under --root, must be the input or the output of at least one `rpc` (streaming
or not, in any package). A declared message that no rpc uses is an orphan: the
commit deleted the rpc and kept its messages, which `buf format`, `buf lint`
and `buf breaking` all accept.

A message that is legitimately unused goes in the allowlist file, one fully
qualified name per line with a reason after `#`. An entry that is no longer an
orphan fails the check, so the list cannot go stale.

Stdlib only. A file that cannot be parsed fails the check (fail closed).
"""

import argparse
import re
import sys
from pathlib import Path

DEFAULT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_ALLOWLIST = Path(__file__).resolve().parent / "rpc-messages-allowlist.txt"
SUFFIXES = ("Request", "Response")

TOKEN = re.compile(
    r"""
    (?P<comment>//[^\n]*|/\*.*?\*/)
  | (?P<badcomment>/\*)
  | (?P<string>"(?:[^"\\\n]|\\.)*"|'(?:[^'\\\n]|\\.)*')
  | (?P<ident>\.?[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*)
  | (?P<punct>[^\s])
    """,
    re.VERBOSE | re.DOTALL,
)


class ParseError(Exception):
    pass


def tokenize(text):
    """Return [(kind, value, line)] with comments dropped and strings kept opaque."""
    tokens = []
    for m in TOKEN.finditer(text):
        kind = m.lastgroup
        line = text.count("\n", 0, m.start()) + 1
        if kind == "comment":
            continue
        if kind == "badcomment":
            raise ParseError(f"line {line}: unterminated /* comment")
        tokens.append((kind, m.group(), line))
    return tokens


class Parser:
    def __init__(self, tokens):
        self.t = tokens
        self.i = 0
        self.package = ""
        self.messages = []  # (fqn, line)
        self.rpcs = []  # (scope, input type, output type)

    def peek(self):
        return self.t[self.i] if self.i < len(self.t) else None

    def skip_balanced(self):
        """At a `{`: consume through its matching `}`."""
        depth = 0
        start = self.t[self.i][2]
        while self.i < len(self.t):
            v = self.t[self.i][1]
            kind = self.t[self.i][0]
            self.i += 1
            if kind != "punct":
                continue
            if v == "{":
                depth += 1
            elif v == "}":
                depth -= 1
                if depth == 0:
                    return
        raise ParseError(f"line {start}: unbalanced {{")

    def statement(self):
        """Read tokens to the end of one statement. Returns (tokens, has_body)."""
        toks = []
        bracket = 0
        while True:
            tok = self.peek()
            if tok is None:
                raise ParseError(f"line {toks[0][2] if toks else '?'}: unterminated statement")
            kind, v, _ = tok
            if kind == "punct":
                if v == "[":
                    bracket += 1
                elif v == "]":
                    bracket -= 1
                elif v == ";" and bracket <= 0:
                    self.i += 1
                    return toks, False
                elif v == "{":
                    is_value = bracket > 0 or any(k == "punct" and x == "=" for k, x, _ in toks)
                    if is_value:
                        self.skip_balanced()
                        continue
                    self.i += 1
                    return toks, True
                elif v == "}":
                    raise ParseError(f"line {tok[2]}: unexpected }}")
            toks.append(tok)
            self.i += 1

    def body(self, scope, in_service=False, top=False):
        """Parse statements until the closing `}` (or end of file at top)."""
        while True:
            tok = self.peek()
            if tok is None:
                if top:
                    return
                raise ParseError("unexpected end of file: missing }")
            if tok[0] == "punct" and tok[1] == "}":
                if top:
                    raise ParseError(f"line {tok[2]}: unexpected }}")
                self.i += 1
                return
            if tok[0] == "punct" and tok[1] == ";":
                self.i += 1
                continue
            toks, has_body = self.statement()
            if not toks:
                continue
            head = toks[0][1]
            words = [v for _, v, _ in toks]
            if head == "package" and len(toks) >= 2 and not has_body:
                self.package = toks[1][1]
            elif head == "message" and len(toks) == 2 and has_body:
                name = toks[1][1]
                fqn = ".".join(p for p in (scope, name) if p)
                self.messages.append((fqn, toks[1][2]))
                self.body(fqn)
            elif head in ("service", "enum", "oneof", "extend", "group") and has_body:
                if head == "service":
                    self.body(scope, in_service=True)
                else:
                    self.skip_block()
            elif head == "rpc" and in_service:
                self.rpc(toks, has_body)
            elif has_body:
                self.skip_block()

    def skip_block(self):
        """We consumed the `{` of a block we do not interpret; skip to its end."""
        self.i -= 1
        self.skip_balanced()

    def rpc(self, toks, has_body):
        words = [v for _, v, _ in toks]
        # rpc Name ( [stream] In ) returns ( [stream] Out )
        try:
            open1 = words.index("(")
            close1 = words.index(")", open1)
            ret = words.index("returns", close1)
            open2 = words.index("(", ret)
            close2 = words.index(")", open2)
        except ValueError:
            raise ParseError(f"line {toks[0][2]}: cannot parse rpc")
        ins = [w for w in words[open1 + 1 : close1] if w != "stream"]
        outs = [w for w in words[open2 + 1 : close2] if w != "stream"]
        if len(ins) != 1 or len(outs) != 1:
            raise ParseError(f"line {toks[0][2]}: cannot parse rpc")
        self.rpcs.append((self.package, ins[0], outs[0]))
        if has_body:
            self.skip_block()


def parse(text):
    p = Parser(tokenize(text))
    p.body("", top=True)
    # Nested message FQNs were built from the scope at parse time; the package
    # is known only after `package`, so prefix it now.
    pkg = p.package
    messages = [((pkg + "." + f) if pkg else f, line) for f, line in p.messages]
    return pkg, messages, p.rpcs


def resolve(scope, name, defined):
    """Resolve a type name the way protoc does: innermost scope outward."""
    if name.startswith("."):
        return name[1:] if name[1:] in defined else None
    parts = scope.split(".") if scope else []
    while True:
        candidate = ".".join(parts + [name])
        if candidate in defined:
            return candidate
        if not parts:
            return None
        parts.pop()


def load_allowlist(path):
    """Return ({fqn: reason}, [errors])."""
    entries, errors = {}, []
    if path is None or not Path(path).exists():
        return entries, errors
    for n, raw in enumerate(Path(path).read_text().splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        name, _, reason = line.partition("#")
        name, reason = name.strip(), reason.strip()
        if not reason:
            errors.append(f"{path}:{n}: allowlist entry {name!r} has no reason after '#'")
        entries[name] = reason
    return entries, errors


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    ap.add_argument("--allowlist", type=Path, default=DEFAULT_ALLOWLIST)
    args = ap.parse_args(argv)

    files = sorted(args.root.rglob("*.proto"))
    files = [f for f in files if ".git" not in f.relative_to(args.root).parts]
    if not files:
        print(f"check-rpc-messages: no .proto files under {args.root}", file=sys.stderr)
        return 1

    problems = []
    declared = {}  # fqn -> (relpath, line)
    rpcs = []
    for f in files:
        rel = f.relative_to(args.root).as_posix()
        try:
            _, messages, file_rpcs = parse(f.read_text())
        except ParseError as e:
            problems.append(f"{rel}: cannot parse: {e}")
            continue
        for fqn, line in messages:
            declared[fqn] = (rel, line)
        rpcs.extend(file_rpcs)

    defined = set(declared)
    used = set()
    for scope, inp, out in rpcs:
        for name in (inp, out):
            hit = resolve(scope, name, defined)
            if hit:
                used.add(hit)

    allow, allow_errors = load_allowlist(args.allowlist)
    problems.extend(allow_errors)
    orphans = {
        fqn
        for fqn in defined
        if fqn.rsplit(".", 1)[-1].endswith(SUFFIXES) and fqn not in used
    }
    for fqn in sorted(orphans - set(allow), key=lambda q: declared[q]):
        rel, line = declared[fqn]
        problems.append(f"{rel}:{line}: {fqn} is not the input or output of any rpc")
    for fqn in sorted(set(allow) - orphans):
        problems.append(f"{args.allowlist}: {fqn} is allowlisted but is not an orphan (used, renamed or deleted): remove the entry")

    if problems:
        print("check-rpc-messages: FAILED", file=sys.stderr)
        for p in problems:
            print("  " + p, file=sys.stderr)
        print(
            "Wire the message to an rpc, delete it, or list it with a reason in "
            f"{args.allowlist.name}.",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
