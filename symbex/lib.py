import fnmatch
import ast
from ast import literal_eval, parse, AST, AsyncFunctionDef, FunctionDef, ClassDef
import codecs
from dataclasses import dataclass
from itertools import zip_longest
from pathlib import Path
import re
import textwrap
from typing import Generator, Iterable, List, Optional, Tuple

@dataclass
class CircularDependency:
    """Information about a circular dependency."""
    cycle_path: List[str]
    line_number: int

def find_symbol_nodes(
    code: str, filename: str, symbols: Iterable[str]
) -> List[Tuple[AST, Optional[str]]]:
    "Returns ast Nodes matching symbols"
    # list of (AST, None-or-class-name)
    matches = []
    module = parse(code)
    for node in module.body:
        if not isinstance(node, (ClassDef, FunctionDef, AsyncFunctionDef)):
            continue
        name = getattr(node, "name", None)
        if match(name, symbols):
            matches.append((node, None))
        # If it's a class search its methods too
        if isinstance(node, ClassDef):
            for child in node.body:
                if isinstance(child, (FunctionDef, AsyncFunctionDef)):
                    qualified_name = f"{name}.{child.name}"
                    if match(qualified_name, symbols):
                        matches.append((child, name))

    return matches


def code_for_node(
    code: str, node: AST, class_name: str, signatures: bool, docstrings: bool
) -> Tuple[str, int]:
    "Returns the code for a given node"
    lines = code.split("\n")
    start = None
    end = None
    if signatures:
        if isinstance(node, (FunctionDef, AsyncFunctionDef)):
            definition, lineno = function_definition(node), node.lineno
            if class_name:
                definition = "    " + definition
            definition = add_docstring(definition, node, docstrings, bool(class_name))
            return definition, lineno
        elif isinstance(node, ClassDef):
            definition, lineno = class_definition(node), node.lineno
            definition = add_docstring(definition, node, docstrings, bool(class_name))
            return definition, lineno
        else:
            # Not a function or class, fall back on just the line
            start = node.lineno - 1
            end = node.lineno
    else:
        # If the node has decorator_list, include those too
        if getattr(node, "decorator_list", None):
            start = node.decorator_list[0].lineno - 1
        else:
            start = node.lineno - 1
        end = node.end_lineno
    output = "\n".join(lines[start:end])
    # If it's in a class, indent it 4 spaces
    return output, start + 1


def add_docstring(definition: str, node: AST, docstrings: bool, is_method: bool) -> str:
    if not docstrings:
        return definition
    docstring = ast.get_docstring(node)
    if not docstring:
        return definition
    docstring = quoted_string(docstring)
    wrapped = textwrap.indent(docstring, "        " if is_method else "    ")
    return f"{definition}\n{wrapped}"


def match(name: str, symbols: Iterable[str]) -> bool:
    "Returns True if name matches any of the symbols, resolving wildcards"
    if name is None:
        return False
    for search in symbols:
        if "*" not in search:
            # Exact matches only
            if name == search:
                return True
        elif search.count(".") == 1:
            # wildcards are supported either side of the dot
            if "." in name:
                class_match, method_match = search.split(".")
                class_name, method_name = name.split(".")
                if fnmatch.fnmatch(class_name, class_match) and fnmatch.fnmatch(
                    method_name, method_match
                ):
                    return True
        else:
            if fnmatch.fnmatch(name, search) and "." not in name:
                return True

    return False


def function_definition(function_node: AST):
    function_name = function_node.name

    all_args = [
        *function_node.args.posonlyargs,
        *function_node.args.args,
        *function_node.args.kwonlyargs,
    ]

    # For position only args like "def foo(a, /, b, c)"
    # we can look at the length of args.posonlyargs to see
    # if any are set and, if so, at what index the `/` should go
    position_of_slash = len(function_node.args.posonlyargs)

    # For func_keyword_only_args(a, *, b, c) the length of
    # the kwonlyargs tells us how many spaces back from the
    # end the star should be displayed
    position_of_star = len(all_args) - len(function_node.args.kwonlyargs)

    # function_node.args.defaults may have defaults
    # corresponding to function_node.args.args - but
    # if defaults has 2 and args has 3 then those
    # defaults correspond to the last two args
    defaults = [None] * (len(all_args) - len(function_node.args.defaults))
    for default in function_node.args.defaults:
        try:
            value = literal_eval(default)
            if isinstance(value, str):
                value = f'"{value}"'
        except ValueError:
            value = getattr(default, "id", "...")
        defaults.append(value)

    arguments = []

    for i, (arg, default) in enumerate(zip_longest(all_args, defaults)):
        if position_of_slash and i == position_of_slash:
            arguments.append("/")
        if position_of_star and i == position_of_star:
            arguments.append("*")
        arg_str = arg.arg
        if arg.annotation:
            arg_str += f": {annotation_definition(arg.annotation)}"

        if default:
            arg_str = f"{arg_str}={default}"

        arguments.append(arg_str)

    if function_node.args.vararg:
        arguments.append(f"*{function_node.args.vararg.arg}")

    if function_node.args.kwarg:
        arguments.append(f"**{function_node.args.kwarg.arg}")

    arguments_str = ", ".join(arguments)

    return_annotation = ""
    if function_node.returns:
        return_annotation = f" -> {annotation_definition(function_node.returns)}"

    def_ = "def "
    if isinstance(function_node, AsyncFunctionDef):
        def_ = "async def "

    return f"{def_}{function_name}({arguments_str}){return_annotation}:"


def class_definition(class_def):
    # Base classes
    base_classes = []
    for base in class_def.bases:
        if getattr(base, "id", None):
            base_classes.append(base.id)
    base_classes_str = ", ".join(base_classes)

    # Keywords (including metaclass)
    keywords = {k.arg: getattr(k.value, "id", str(k.value)) for k in class_def.keywords}
    metaclass = keywords.pop("metaclass", None)
    keyword_str = ", ".join([f"{k}=..." for k in keywords])

    if base_classes_str and keyword_str:
        signature = f"{base_classes_str}, {keyword_str}"
    elif base_classes_str:
        signature = base_classes_str
    elif keyword_str:
        signature = keyword_str
    else:
        signature = ""

    if metaclass:
        sep = ", " if signature else ""
        signature = f"{signature}{sep}metaclass={metaclass}"

    if signature:
        signature = f"({signature})"

    class_definition = f"class {class_def.name}{signature}:"

    return class_definition


def annotation_definition(annotation: AST) -> str:
    if annotation is None:
        return ""
    elif isinstance(annotation, ast.Name):
        return annotation.id
    elif isinstance(annotation, ast.Subscript):
        value = annotation_definition(annotation.value)
        slice = annotation_definition(annotation.slice)
        return f"{value}[{slice}]"
    elif isinstance(annotation, ast.Index):
        return annotation_definition(annotation.value)
    elif isinstance(annotation, ast.Tuple):
        elements = ", ".join(annotation_definition(e) for e in annotation.elts)
        return f"({elements})"
    else:
        return "?"


def read_file(path):
    encoding_pattern = r"^[ \t\f]*#.*?coding[:=][ \t]*([-_.a-zA-Z0-9]+)"
    default_encoding = "utf-8"

    with open(path, "r", encoding=default_encoding, errors="ignore") as f:
        first_512_bytes = f.read(512)
        first_two_lines = "\n".join(first_512_bytes.split("\n")[:2])

        match = re.search(encoding_pattern, first_two_lines, re.MULTILINE)
        if match:
            encoding = match.group(1)
        else:
            encoding = default_encoding

    try:
        with codecs.open(path, "r", encoding=encoding) as f:
            content = f.read()
    except LookupError:
        # If the detected encoding is not valid, try again with utf-8
        with codecs.open(path, "r", encoding=default_encoding) as f:
            content = f.read()

    return content


@dataclass
class TypeSummary:
    fully: bool
    partially: bool


def type_summary(node: AST) -> Optional[TypeSummary]:
    if not isinstance(node, (FunctionDef, AsyncFunctionDef)):
        return None
    all_args = [
        *node.args.posonlyargs,
        *node.args.args,
        *node.args.kwonlyargs,
    ]
    num_arguments = len(all_args)
    has_untyped_self = False
    typed_args = []
    first = True
    for arg in all_args:
        # Special case if the first argument is self - note that we do not
        # check that we are a class method but ideally we would do that
        if first and arg.arg == "self":
            has_untyped_self = True
            continue
        if arg.annotation:
            typed_args.append(arg)
        first = False

    return_is_typed = bool(node.returns)

    partially = len(typed_args) > 0 or return_is_typed
    fully = False
    if len(typed_args) == num_arguments and return_is_typed:
        fully = True
    # Something is fully typed if either EVERY arg is typed
    # or all arguments except for the untyped self are typed
    if has_untyped_self and len(typed_args) == num_arguments - 1 and return_is_typed:
        fully = True
    # Another special case: __init__() doesn't need a return type
    if node.name == "__init__":
        if (has_untyped_self and len(typed_args) == num_arguments - 1) or len(
            typed_args
        ) == num_arguments:
            # Doesn't matter if we have a return type
            fully = True

    return TypeSummary(
        fully=fully,
        partially=partially,
    )


def quoted_string(s):
    if "\n" in s:
        # Escape triple double quotes
        s = s.replace('"""', '\\"\\"\\"')
        return f'"""{s}"""'
    else:
        # Escape double quotes
        s = s.replace('"', '\\"')
        return f'"{s}"'


def import_line_for_function(
    function_name: str, filepath: str, possible_root_dirs: List[str]
) -> str:
    """
    Returns eg 'from foo.bar import baz' if filepath is /Users/dev/foo/bar.py
    and function_name is baz and possible_root_dirs is a list that contains
    /Users/dev
    """
    filepath = Path(filepath).resolve()
    filename_without_extension = filepath.stem

    # Check for matches in possible_root_dirs
    for root_dir in possible_root_dirs:
        root_dir = Path(root_dir).resolve()
        try:
            relative_path = filepath.relative_to(root_dir)
            # Convert path separators to dots and assemble import line
            import_path = ".".join(
                relative_path.parts[:-1] + (filename_without_extension,)
            )
            return f"from {import_path} import {function_name}"
        except ValueError:
            # If ValueError is raised, the filepath is not under the root_dir
            continue

    # If none of the root_dirs matched return a relative import
    return f"from .{filename_without_extension} import {function_name}"

def extract_dependencies(node: ast.AST) -> List[str]:
    """
    Extract dependency names from a function/class node.
    Returns a list of unique dependency names (strings) in order of appearance.
    """
    dependencies = []
    skip_nested = False

    for child in ast.walk(node):
        if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
            # Skip nested function definitions (don't count them as dependencies)
            if child is not node:
                skip_nested = True
            continue
        if isinstance(child, ast.Call):
            func_name = annotation_definition(child.func)
            if func_name and not _is_builtin(func_name) and not func_name == "?":
                dependencies.append(func_name)

    return list(dict.fromkeys(dependencies))  # Remove duplicates while preserving order


def _is_builtin(name: str) -> bool:
    """Check if a name is a Python builtin."""
    builtins = {
        "print", "len", "range", "str", "int", "float", "list", "dict",
        "set", "tuple", "bool", "type", "object", "property", "staticmethod",
        "classmethod", "super", "getattr", "setattr", "hasattr", "callable",
        "isinstance", "issubclass", "eval", "exec", "open", "input", "sum",
        "max", "min", "sorted", "reversed", "enumerate", "zip", "map",
        "filter", "any", "all", "abs", "round", "pow", "divmod", "hex",
        "oct", "bin", "ord", "chr", "repr", "ascii", "format", "hash",
        "id", "dir", "vars", "locals", "globals", "compile", "next",
        "iter", "__import__", "help", "slice", "complex", "match"
    }
    base_name = name.split(".")[0]
    return base_name in builtins

def _find_node_by_name(
    files: List[Path], dependency_name: str
) -> Optional[Tuple[ast.AST, Path]]:
    """
    Find an AST node by its name in the project files.

    Args:
        files: List of Python files to search
        dependency_name: Name of the function/class/method to find

    Returns:
        Tuple of (ast_node, file_path) if found, None otherwise.
        For method names like "ClassName.method_name", searches for methods within classes.
    """
    # Handle qualified names like "ClassName.method_name"
    if "." in dependency_name:
        class_name, method_name = dependency_name.split(".", 1)
        for file in files:
            try:
                code = read_file(file)
                nodes = find_symbol_nodes(code, str(file), [f"{class_name}.{method_name}"])
                if nodes:
                    return nodes[0][0], file
            except (SyntaxError, UnicodeDecodeError):
                continue
    else:
        # Simple function or class name
        for file in files:
            try:
                code = read_file(file)
                nodes = find_symbol_nodes(code, str(file), [dependency_name])
                if nodes:
                    return nodes[0][0], file
            except (SyntaxError, UnicodeDecodeError):
                continue

    return None


def walk_depth_first(
    files: List[Path],
    node: ast.AST,
    max_depth: int = 5,
) -> Generator[Tuple[str, ast.AST, int], None, None]:
    """
    Walk dependency graph depth-first.

    Args:
        files: List of Python files in the project
        node: Starting AST node (function or class)
        max_depth: Maximum depth to traverse.

    Yields:
        Tuples of (source_code_string, ast_node, current_depth).
    """
    visited = set()
    yield from _walk_depth_first_impl(files, node, visited, 0, max_depth)


def _walk_depth_first_impl(
    files: List[Path],
    node: ast.AST,
    visited: set,
    current_depth: int,
    max_depth: int,
) -> Generator[Tuple[str, ast.AST, int], None, None]:
    """Implementation of depth-first walk with cycle detection."""
    if current_depth > max_depth:
        return

    # Get node name for cycle detection
    node_name = getattr(node, "name", None)
    if node_name is None:
        return

    # Check for cycles
    if node_name in visited:
        return

    visited.add(node_name)

    # Find the file containing this node and read it
    for file in files:
        try:
            code = read_file(file)
            # Quick check if this node might be in this file
            if node_name in code:
                yield code, node, current_depth

                # If we haven't reached max depth, process dependencies
                if current_depth < max_depth:
                    dependencies = extract_dependencies(node)
                    for dependency_name in dependencies:
                        # Find the actual node for this dependency
                        result = _find_node_by_name(files, dependency_name)
                        if result:
                            dep_node, dep_file = result
                            yield from _walk_depth_first_impl(
                                files,
                                dep_node,
                                visited,
                                current_depth + 1,
                                max_depth,
                            )
                break  # Found the file for this node, no need to continue
        except (SyntaxError, UnicodeDecodeError):
            continue

    # Backtrack: remove from visited set when returning from recursion
    visited.discard(node_name)

def find_project_root(start_path: str | None = None) -> Path:
    """
    Automatically detect project root by searching for:
    1. .git directory
    2. pyproject.toml
    3. setup.py

    Args:
        start_path: Starting path for search. Defaults to current working directory.

    Returns:
        Project root path as absolute path string.
    """
    if start_path is None:
        start_path = Path.cwd()

    start = Path(start_path).resolve()
    if not start.is_dir():
        start = start.parent

    # Search up the directory tree
    for path in [start, *start.parents]:
        if (path / ".git").exists():
            return path
        if (path / "pyproject.toml").exists():
            return path
        if (path / "setup.py").exists():
            return path
    return start_path


def project_files(project_root: Path, excludes: List[Path]) -> List[Path]:
    """Returns a list of all .py files in the project."""
    project_files = []
    for path in Path(project_root).rglob("*.py"):
        if any(path.resolve().is_relative_to(exclude) for exclude in excludes):
            continue
        if path.is_file():
            project_files.append(path)
    return project_files


def find_class_name_for_node(node: ast.AST, code: str) -> Optional[str]:
    """
    Extract the class name for a node if it's a method within a class.

    Args:
        node: The AST node to find the class for
        code: The source code to parse

    Returns:
        The class name if the node is a method, None otherwise
    """
    if not isinstance(node, (FunctionDef, AsyncFunctionDef)):
        return None

    # Check if this function is nested within a class
    for parsed_node in ast.walk(parse(code)):
        if isinstance(parsed_node, ClassDef):
            for item in parsed_node.body:
                if hasattr(item, 'name') and item.name == node.name:
                    return parsed_node.name

    return None