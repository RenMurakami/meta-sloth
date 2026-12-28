"""The rules that keep the code easy to change.  scripts/README.md, "Changing the code", has them.

A failing test here means: the code works, but something is in the wrong place.
"""

import ast
import importlib
import re
import unittest

from shared import test_support
from sloth_pipeline import commands
from sloth_pipeline.steps.step3_gate1 import checks

PACKAGE = test_support.SCRIPTS / "sloth_pipeline"
TESTS = [path for path in sorted((test_support.SCRIPTS / "tests").rglob("*.py"))
         if path.name != "__init__.py"]
README = (test_support.SCRIPTS / "README.md").read_text()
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


COMMAND_FILES = [path for path in files("commands") if path.stem[0] != "_"]


def imports(path):
    """The modules a file imports, as lists of names: sloth_pipeline.tools.git.run and so on."""
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.ImportFrom):
            # from .file import name, or from . import file, in an __init__.py: the
            # folder is the package.
            package = path.relative_to(test_support.SCRIPTS).parts[:-1] if node.level else ()
            module = node.module.split(".") if node.module else ()
            yield from ([*package, *module, alias.name] for alias in node.names)
        elif isinstance(node, ast.Import):
            yield from (alias.name.split(".") for alias in node.names)


def own_imports(path):
    """imports() of this package only, without the name of the package."""
    return [names[1:] for names in imports(path) if names[0] == "sloth_pipeline"]


def used_names(path):
    """own_imports(), and what the file uses of an imported file: ssh.run_on_board."""
    imported = own_imports(path)
    yield from imported
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
            yield from ([*names, node.attr] for names in imported if names[-1] == node.value.id)


def place_of(path):
    """How own_imports() names a file: ("tools", "board", "ssh")."""
    return path.relative_to(PACKAGE).with_suffix("").parts


def defined_names(path):
    """The functions, classes and constants of a file."""
    for node in ast.parse(path.read_text()).body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            yield node.name
        elif isinstance(node, ast.Assign):
            yield from (target.id for target in node.targets if isinstance(target, ast.Name))


def stand_ins(path):
    """The names in  patch(..., NAME),  patch(...) as NAME  and  NAME = Mock()  of a test file."""
    def is_mock(node, *names):
        return isinstance(node, ast.Call) and ast.unparse(node.func) in names

    for node in ast.walk(ast.parse(path.read_text())):
        found = []
        if is_mock(node, "mock.patch", "mock.patch.object"):
            found = node.args[1 if ast.unparse(node.func) == "mock.patch" else 2:][:1]
        elif isinstance(node, ast.withitem) and is_mock(
                node.context_expr, "mock.patch", "mock.patch.object"):
            found = [node.optional_vars]
        elif isinstance(node, ast.Assign) and is_mock(node.value, "mock.Mock", "mock.MagicMock"):
            found = node.targets
        yield from (item.id for item in found if isinstance(item, ast.Name))


class TestLayers(unittest.TestCase):
    def test_a_layer_uses_only_what_is_below_it(self):
        for layer, allowed in MAY_USE.items():
            for path in files(layer):
                used = {names[0] for names in own_imports(path)}
                self.assertLessEqual(used - {layer}, allowed, path)

    def test_commands_do_not_use_each_other(self):
        """Only the private files of the folder."""
        for path in files("commands"):
            used = [names[1] for names in own_imports(path) if names[0] == "commands"]
            self.assertEqual([name for name in used if name[0] != "_"], [], path)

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


class TestPrivate(unittest.TestCase):
    """What starts with _ is private, and what is private starts with _."""

    def test_files(self):
        """Private to the folder.  Of the others, another folder or the __init__.py makes use."""
        users = {}
        for path in PACKAGE.rglob("*.py"):
            for names in own_imports(path):
                for place in (tuple(names), tuple(names[:-1])):
                    users.setdefault(place, set()).add(path)
        for layer in MAY_USE:
            for path in files(layer):
                init = path.parent / "__init__.py"
                is_public = any(user == init or path.parent not in user.parents
                                for user in users.get(place_of(path), ()))
                self.assertEqual(path.stem[0] != "_", is_public, path)

    def test_names(self):
        """Functions, classes and constants, private to the file.

        Values that belong together (A, B = ...) are not looked at.
        """
        used = {tuple(names) for path in PACKAGE.rglob("*.py") for names in used_names(path)}
        self.assertEqual([names for names in used if names[-1][0] == "_"], [])
        for path in files("."):
            unmarked = [name for name in defined_names(path)
                        if name[0] != "_" and (*place_of(path), name) not in used]
            self.assertEqual(unmarked, [], path)


class TestOneJob(unittest.TestCase):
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
                self.assertEqual(path.stem.lstrip("_") + suffix, names[0], path)

    def test_a_file_does_not_repeat_its_folder(self):
        """checks/login.py, not checks/check_login.py: the path says "check" already."""
        for path in files("."):
            folder = re.sub(r"^step\d+_", "", path.parent.name)
            first_word = path.stem.lstrip("_").split("_")[0]
            self.assertNotIn(first_word, (folder, folder.removesuffix("s")), path)

    def test_names_hold_no_condition(self):
        for path in PACKAGE.rglob("*.py"):
            names = [node.name for node in ast.walk(ast.parse(path.read_text()))
                     if isinstance(node, (ast.FunctionDef, ast.ClassDef))]
            for name in [path.stem, *names]:
                self.assertFalse(NOT_IN_NAMES & set(name.split("_")), f"{path}: {name}")

    def test_every_file_says_what_its_job_is(self):
        for path in PACKAGE.rglob("*.py"):
            self.assertTrue(ast.get_docstring(ast.parse(path.read_text())), path)


class TestNamesOfTests(unittest.TestCase):
    """The first word says what it is: a test or a stand-in.  scripts/README.md, "Tests"."""

    def test_folders(self):
        """unittest passes over a folder without an __init__.py and says nothing."""
        for path in TESTS:
            self.assertTrue((path.parent / "__init__.py").exists() or path.parent.name == "tests",
                            path)
            is_shared = not re.search(r"^ +def test_", path.read_text(), re.MULTILINE)
            self.assertEqual(is_shared, path.parent.name == "shared", path)

    def test_files_and_classes(self):
        for path in TESTS:
            self.assertRegex(path.name, "^(test|fake|mock|spy)_")
            for node in ast.walk(ast.parse(path.read_text())):
                if isinstance(node, ast.ClassDef):
                    self.assertRegex(node.name, "^(Test|Fake|Mock|Spy|_)", path)

    def test_stand_ins(self):
        """What a test puts in the place of something, and what unittest.mock makes for it."""
        for path in TESTS:
            for name in stand_ins(path):
                self.assertRegex(name.lower(), "^(fake|mock|spy)_", path)


class TestCommands(unittest.TestCase):
    def test_every_command_is_listed(self):
        there = {f"{path.stem}_command" for path in COMMAND_FILES}
        self.assertEqual({command.__name__ for command in commands.COMMANDS}, there)


class TestSteps(unittest.TestCase):
    def test_the_numbers_have_no_gap(self):
        numbers = [int(re.match(r"step(\d+)_", name)[1]) for name in STEPS]
        self.assertEqual(numbers, list(range(1, len(STEPS) + 1)))

    def test_a_step_is_used_only_through_its_entries(self):
        """The names in __all__ of its __init__.py.  Each of them is used."""
        used = {step: set() for step in STEPS}
        for path in files("."):
            for names in own_imports(path):
                if names[0] == "steps" and names[1] not in path.parts:
                    used[names[1]].add(".".join(names[2:]))
        for step in STEPS:
            entries = importlib.import_module(f"sloth_pipeline.steps.{step}").__all__
            self.assertEqual(used[step], set(entries), step)

    def test_every_step_is_explained(self):
        overview = (PACKAGE / "steps" / "__init__.py").read_text()
        for name in STEPS:
            self.assertTrue(name in overview and name in README, name)


class TestGate1Checks(unittest.TestCase):
    def test_every_check_is_listed(self):
        there = [name for path in files("steps/step3_gate1/checks") for name in defined_names(path)
                 if name[0] != "_"]
        self.assertCountEqual([check.__name__ for check in checks.CHECKS], there)

    def test_a_check_only_judges(self):
        """No files, no programs: everything comes from load_image_data()."""
        allowed = ("sloth_pipeline.common.", "sloth_pipeline.steps.step3_gate1._check_results.",
                   "sloth_pipeline.steps.step3_gate1._define_check.")
        for path in files("steps/step3_gate1/checks"):
            for names in imports(path):
                name = ".".join(names)
                self.assertTrue(name == "re" or name.startswith(allowed), f"{path}: {name}")

    def test_every_check_is_in_the_readme(self):
        for check in checks.CHECKS:
            if check.title not in ("rootfs archive", "build settings", "L4T version"):  # not a rule
                self.assertTrue(f"| {check.title} |" in README.replace("`", ""), check.title)
