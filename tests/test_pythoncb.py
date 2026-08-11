
import unittest
from pythoncb import compile_source, format_source, transpile_to_pyb

class PythonCBTests(unittest.TestCase):
    def test_forward(self):
        result = compile_source('''
if x {
    print(x)
} else {
    print("no")
}
''')
        compile(result, "<test>", "exec")

    def test_literals(self):
        result = compile_source('''
data = {"a": 1, "b": 2}
for x in {1, 2, 3} {
    print(data.get(str(x), x))
}
''')
        self.assertIn('data = {"a": 1, "b": 2}', result)

    def test_reverse(self):
        result = transpile_to_pyb('''
if x:
    print(x)
else:
    print("no")
''')
        self.assertIn("if x {", result)
        self.assertIn("else {", result)
        compile_source(result)

    def test_nested_reverse(self):
        result = transpile_to_pyb('''
def f(x):
    if x:
        while x > 0:
            x -= 1
    return x
''')
        compile_source(result)
        self.assertIn("def f(x) {", result)
        self.assertIn("    if x {", result)
        self.assertIn("        while x > 0 {", result)

    def test_roundtrip(self):
        pyb = '''
def f(x) {
    if x {
        return {"value": x}
    }
    return {"value": 0}
}
'''
        compile_source(transpile_to_pyb(compile_source(pyb)))

    def test_formatter(self):
        source = 'def f(x){\nif x{\nprint({"x":x})\n}\nelse{\nprint("no")\n}\n}\n'
        result = format_source(source)
        expected = 'def f(x) {\n    if x {\n        print({"x":x})\n    }\n    else {\n        print("no")\n    }\n}\n'
        self.assertEqual(result, expected)
        self.assertEqual(format_source(result), result)
        compile_source(result)

    def test_formatter_braces_in_literals(self):
        source = 'data={"x":1}\nif True{\nprint("literal { brace }")\n}\n'
        result = format_source(source)
        self.assertIn('data={"x":1}', result)
        self.assertIn('"literal { brace }"', result)
        compile_source(result)

if __name__ == "__main__":
    unittest.main()
