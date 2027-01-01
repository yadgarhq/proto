#!/usr/bin/env python3
"""Tests for check_rpc_messages.py. Run: python3 -m unittest discover -s scripts"""

import contextlib
import io
import os
import tempfile
import unittest
from pathlib import Path

import check_rpc_messages as crm

USED = """\
syntax = "proto3";
package yadgar.demo.v1;

service DemoService {
  rpc Get(GetRequest) returns (GetResponse);
}

message GetRequest {}
message GetResponse {}
"""


def check(files, allowlist=None):
    """Write `files` ({relpath: text}) to a temp tree; return (exit code, stderr)."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for rel, text in files.items():
            path = root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        argv = ["--root", str(root)]
        if allowlist is not None:
            (root / "allow.txt").write_text(allowlist)
            argv += ["--allowlist", str(root / "allow.txt")]
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            code = crm.main(argv)
        return code, err.getvalue()


class CheckRpcMessages(unittest.TestCase):
    def test_a_used_pair_passes(self):
        code, err = check({"demo/v1/demo.proto": USED})
        self.assertEqual(code, 0, err)

    def test_b_orphan_request_fails_naming_file_and_line(self):
        src = USED.replace("  rpc Get(GetRequest) returns (GetResponse);\n", "  rpc Get(GetResponse) returns (GetResponse);\n")
        code, err = check({"demo/v1/demo.proto": src})
        self.assertEqual(code, 1)
        self.assertIn("demo/v1/demo.proto:8", err)
        self.assertIn("GetRequest", err)
        self.assertNotIn("GetResponse", err)

    def test_b2_orphan_response_fails(self):
        src = USED.replace("returns (GetResponse)", "returns (GetRequest)")
        code, err = check({"demo/v1/demo.proto": src})
        self.assertEqual(code, 1)
        self.assertIn("demo/v1/demo.proto:9", err)
        self.assertIn("GetResponse", err)

    def test_deleted_rpc_line_is_caught(self):
        src = USED.replace("  rpc Get(GetRequest) returns (GetResponse);\n", "")
        code, err = check({"demo/v1/demo.proto": src})
        self.assertEqual(code, 1)
        self.assertIn("GetRequest", err)
        self.assertIn("GetResponse", err)

    def test_c_commented_out_rpc_does_not_count(self):
        src = USED.replace(
            "  rpc Get(GetRequest) returns (GetResponse);",
            "  // rpc Get(GetRequest) returns (GetResponse);\n  /* rpc Get(GetRequest) returns (GetResponse); */",
        )
        code, err = check({"demo/v1/demo.proto": src})
        self.assertEqual(code, 1)
        self.assertIn("GetRequest", err)

    def test_message_keyword_in_comment_or_string_is_ignored(self):
        src = USED + '// message FakeRequest {}\n/* message FakeResponse {} */\noption x = "message BogusRequest {";\n'
        code, err = check({"demo/v1/demo.proto": src})
        self.assertEqual(code, 0, err)

    def test_d_streaming_rpc_counts(self):
        src = USED.replace("rpc Get(GetRequest) returns (GetResponse);", "rpc Get(stream GetRequest) returns (stream GetResponse);")
        code, err = check({"demo/v1/demo.proto": src})
        self.assertEqual(code, 0, err)

    def test_e_cross_package_reference_counts(self):
        types = """\
syntax = "proto3";
package yadgar.types.v1;
message SharedRequest {}
message SharedResponse {}
"""
        svc = """\
syntax = "proto3";
package yadgar.svc.v1;
import "types/v1/types.proto";
service SvcService {
  rpc Do(yadgar.types.v1.SharedRequest) returns (.yadgar.types.v1.SharedResponse) {
    option deprecated = true;
  }
}
"""
        code, err = check({"types/v1/types.proto": types, "svc/v1/svc.proto": svc})
        self.assertEqual(code, 0, err)

    def test_partially_qualified_reference_counts(self):
        types = 'syntax = "proto3";\npackage yadgar.types.v1;\nmessage XRequest {}\nmessage XResponse {}\n'
        svc = 'syntax = "proto3";\npackage yadgar.svc.v1;\nservice S { rpc Do(types.v1.XRequest) returns (types.v1.XResponse); }\n'
        code, err = check({"types/v1/types.proto": types, "svc/v1/svc.proto": svc})
        self.assertEqual(code, 0, err)

    def test_same_simple_name_in_other_package_is_not_a_use(self):
        a = 'syntax = "proto3";\npackage a.v1;\nmessage DoRequest {}\nmessage DoResponse {}\nservice AService { rpc Do(DoRequest) returns (DoResponse); }\n'
        b = 'syntax = "proto3";\npackage b.v1;\nmessage DoRequest {}\nmessage DoResponse {}\n'
        code, err = check({"a/v1/a.proto": a, "b/v1/b.proto": b})
        self.assertEqual(code, 1)
        self.assertIn("b/v1/b.proto:3", err)
        self.assertNotIn("a/v1/a.proto", err)

    def test_nested_messages_are_checked_and_resolved(self):
        src = """\
syntax = "proto3";
package p.v1;
service S { rpc Do(Outer.InRequest) returns (Outer.InResponse); }
message Outer {
  message InRequest {}
  message InResponse {}
  message LostRequest {}
}
"""
        code, err = check({"p/v1/p.proto": src})
        self.assertEqual(code, 1)
        self.assertIn("Outer.LostRequest", err)
        self.assertNotIn("InRequest", err)

    def test_options_with_braces_and_fields_do_not_confuse_the_parser(self):
        src = """\
syntax = "proto3";
package p.v1;
option (x.y) = { a: 1 b: { c: "}" } };
service S {
  option (svc) = { k: "v" };
  rpc Do(DoRequest) returns (DoResponse) { option (m) = { a: 1 }; }
}
message DoRequest {
  string message = 1 [(o) = { z: 1 }];
  map<string, Other> m = 2;
  oneof choice { string a = 3; int32 b = 4; }
  enum E { E_UNSPECIFIED = 0; }
}
message DoResponse {}
message Other {}
"""
        code, err = check({"p/v1/p.proto": src})
        self.assertEqual(code, 0, err)

    def test_non_request_response_names_are_not_checked(self):
        src = USED + "message Helper {}\nmessage RequestLog {}\n"
        code, err = check({"demo/v1/demo.proto": src})
        self.assertEqual(code, 0, err)

    def test_allowlist_names_a_current_orphan(self):
        src = USED + "message SharedRequest {}\n"
        code, err = check({"demo/v1/demo.proto": src}, allowlist="yadgar.demo.v1.SharedRequest  # wrapped by a client\n")
        self.assertEqual(code, 0, err)

    def test_allowlist_entry_needs_a_reason(self):
        src = USED + "message SharedRequest {}\n"
        code, err = check({"demo/v1/demo.proto": src}, allowlist="yadgar.demo.v1.SharedRequest\n")
        self.assertEqual(code, 1)
        self.assertIn("reason", err)

    def test_stale_allowlist_entry_fails(self):
        code, err = check({"demo/v1/demo.proto": USED}, allowlist="yadgar.demo.v1.GetRequest  # now used\n")
        self.assertEqual(code, 1)
        self.assertIn("yadgar.demo.v1.GetRequest", err)

    def test_unparseable_file_fails_closed(self):
        code, err = check({"demo/v1/demo.proto": USED + "message Broken {\n"})
        self.assertEqual(code, 1)
        self.assertIn("demo/v1/demo.proto", err)

    def test_unterminated_comment_fails_closed(self):
        code, err = check({"demo/v1/demo.proto": USED + "/* never closed\n"})
        self.assertEqual(code, 1)

    def test_tree_with_no_proto_files_fails_closed(self):
        code, err = check({"README.md": "x"})
        self.assertEqual(code, 1)
        self.assertIn("no .proto", err)


if __name__ == "__main__":
    unittest.main()
