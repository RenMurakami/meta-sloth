"""The rules that keep the code easy to change.  scripts/README.md, "Changing the code", has them.

A failing test here means: the code works, but something is in the wrong place.
"""

import ast
import re
import unittest

import support
from sloth_pipeline import commands
from sloth_pipeline.steps.step3_gate1 import checks

PACKAGE = support.SCRIPTS / "sloth_pipeline"
README = (support.SCRIPTS / "README.md").read_text()
STEPS = sorted(path.name for path in (PACKAGE / "steps").glob("step*"))
# What the files of each layer may import from the package, besides their own layer.
MAY_USE = {
    "commands": {"steps", "tools", "config", "common"},
    "steps": {"tools", "config", "common"},
    "tools": {"config", "common"},
    "config": {"common"},
    "common": set(),
}
# A name is a verb and its object.  A condition belongs into the docstring.
NOT_IN_NAMES = {"if", "unless", "when", "or", "and"}
# A file with more lines most likely does more than one job.
MAX_LINES = 120


def files(folder, pattern="*.py"):
    return [p for p in sorted((PACKAGE / folder).rglob(pattern)) if p.name != "__init__.py"]


COMMAND_FILES = [path for path in files("commands") if path.stem != "define_command"]


def imports(path):
    """The modules a file imports, as lists of names: sloth_pipeline.tools.git.run and so on."""
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.ImportFrom):
            yield from ([*node.module.split("."), alias.name] for alias in node.names)
        elif isinstance(node, ast.Import):
            yield from (alias.name.split(".") for alias in node.names)


def own_imports(path):
    """imports() of this package only, without the name of the package."""
    return [names[1:] for names in imports(path) if names[0] == "sloth_pipeline"]


class LayersTest(unittest.TestCase):
    def test_a_layer_uses_only_what_is_below_it(self):
        for layer, allowed in MAY_USE.items():
            for path in files(layer):
                used = {names[0] for names in own_imports(path)}
                self.assertLessEqual(used - {layer}, allowed, path)

    def test_commands_do_not_use_each_other(self):
        for path in files("commands"):
            used = [names[1] for names in own_imports(path) if names[0] == "commands"]
            self.assertLessEqual(set(used), {"define_command"}, path)

    def test_a_step_does_not_use_a_later_one(self):
        for path in files("steps"):
            step = path.relative_to(PACKAGE / "steps").parts[0]
            for names in own_imports(path):
                if names[0] == "steps":
                    self.assertLessEqual(names[1], step, path)

    def test_only_the_archive_knows_build_json(self):
        for path in files("."):
            strings = [node.value for node in ast.walk(ast.parse(path.read_text()))
                       if isinstance(node, ast.Constant) and node.value == "build.json"]
            if path != PACKAGE / "tools/archive/build_json.py":
                self.assertEqual(strings, [], path)


class OneJobTest(unittest.TestCase):
    def test_files_stay_small(self):
        for path in files("."):
            self.assertLessEqual(len(path.read_text().splitlines()), MAX_LINES, path)

    def test_no_two_functions_have_the_same_name(self):
        """A name leads to one place: in a search, in an error, in the outline of the editor."""
        places = {}
        for path in PACKAGE.rglob("*.py"):
            for node in ast.parse(path.read_text()).body:
                if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
                    places.setdefault(node.name, []).append(path.name)
        self.assertEqual({name: where for name, where in places.items() if len(where) > 1}, {})

    def test_a_file_has_the_name_of_its_function(self):
        for path in files("commands") + files("steps") + files("tools") + files("common"):
            names = [node.name for node in ast.parse(path.read_text()).body
                     if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and node.name[0] != "_"]
            # The folder says "command" already: commands/check.py holds check_command.
            suffix = "_command" if path in COMMAND_FILES else ""
            if len(names) == 1:
                self.assertEqual(path.stem + suffix, names[0], path)

    def test_names_hold_no_condition(self):
        for path in PACKAGE.rglob("*.py"):
            names = [node.name for node in ast.walk(ast.parse(path.read_text()))
                     if isinstance(node, (ast.FunctionDef, ast.ClassDef))]
            for name in [path.stem, *names]:
                self.assertFalse(NOT_IN_NAMES & set(name.split("_")), f"{path}: {name}")

    def test_every_file_says_what_its_job_is(self):
        for path in PACKAGE.rglob("*.py"):
            self.assertTrue(ast.get_docstring(ast.parse(path.read_text())), path)


class CommandsTest(unittest.TestCase):
    def test_every_command_is_listed(self):
        there = {f"{path.stem}_command" for path in COMMAND_FILES}
        self.assertEqual({command.__name__ for command in commands.COMMANDS}, there)


class StepsTest(unittest.TestCase):
    def test_the_numbers_have_no_gap(self):
        numbers = [int(re.match(r"step(\d+)_", name)[1]) for name in STEPS]
        self.assertEqual(numbers, list(range(1, len(STEPS) + 1)))

    def test_every_step_is_explained(self):
        overview = (PACKAGE / "steps" / "__init__.py").read_text()
        for name in STEPS:
            self.assertTrue(name in overview and name in README, name)


class Gate1ChecksTest(unittest.TestCase):
    def test_every_check_is_listed(self):
        there = {path.stem for path in files("steps/step3_gate1/checks")}
        self.assertEqual({check.__name__ for check in checks.CHECKS}, there)

    def test_a_check_only_judges(self):
        """No files, no programs: everything comes from load_image_data()."""
        allowed = ("sloth_pipeline.common.", "sloth_pipeline.steps.step3_gate1.check_results.",
                   "sloth_pipeline.steps.step3_gate1.define_check.")
        for path in files("steps/step3_gate1/checks"):
            for names in imports(path):
                name = ".".join(names)
                self.assertTrue(name == "re" or name.startswith(allowed), f"{path}: {name}")

    def test_every_check_is_in_the_readme(self):
        for check in checks.CHECKS:
            if check.title not in ("rootfs archive", "build settings", "L4T version"):  # not a rule
                self.assertTrue(f"| {check.title} |" in README.replace("`", ""), check.title)


if __name__ == "__main__":
    unittest.main()
