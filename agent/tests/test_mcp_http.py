import _boot  # noqa: F401

import unittest
from types import SimpleNamespace

from pixie_mcp_http import declaration_to_tool, schema_to_json


class SchemaTest(unittest.TestCase):
    def test_schema_conversion(self):
        Enum = SimpleNamespace(value="STRING")
        sub = SimpleNamespace(type=Enum, description="d", enum=["a", "b"], properties=None, required=None, items=None)
        obj = SimpleNamespace(type="Type.OBJECT", description=None, enum=None, properties={"x": sub},
                              required=["x"], items=None)
        self.assertEqual(schema_to_json(obj), {"type": "object", "properties": {
            "x": {"type": "string", "description": "d", "enum": ["a", "b"]}}, "required": ["x"]})
        self.assertEqual(schema_to_json(None), {"type": "object", "properties": {}})
        decl = SimpleNamespace(name="t", description="desc", parameters=None)
        self.assertEqual(declaration_to_tool(decl)["inputSchema"]["type"], "object")


if __name__ == "__main__":
    unittest.main()
