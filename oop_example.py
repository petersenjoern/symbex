"""
Concrete example demonstrating when OOP makes sense.

Scenario: Building a multi-format code analyzer that can analyze Python, JavaScript,
and TypeScript files with different rules and output formats.

This example shows:
1. The PROCEDURAL approach (problematic, hard to maintain)
2. The OOP approach (clean, extensible, maintainable)
"""

# ==============================================================================
# PROCEDURAL APPROACH - Problems become obvious as complexity grows
# ==============================================================================

def analyze_code_procedural(file_path, language, output_format):
    """
    Problems with this approach:
    - Giant if/elif chains that grow with each new language or format
    - Difficult to test individual pieces
    - Hard to add new languages without modifying existing code
    - No clear separation of concerns
    - Code duplication everywhere
    """

    # Read file
    with open(file_path) as f:
        code = f.read()

    # Parse based on language
    if language == "python":
        # Python-specific parsing
        import ast
        try:
            tree = ast.parse(code)
            function_count = sum(1 for node in ast.walk(tree) if isinstance(node, ast.FunctionDef))
            class_count = sum(1 for node in ast.walk(tree) if isinstance(node, ast.ClassDef))
            complexity = function_count * 2 + class_count * 3  # Arbitrary complexity
        except SyntaxError:
            function_count = class_count = complexity = 0

    elif language == "javascript":
        # JavaScript-specific parsing (simplified)
        function_count = code.count("function ")
        class_count = code.count("class ")
        complexity = function_count + class_count * 2

    elif language == "typescript":
        # TypeScript-specific parsing (simplified)
        function_count = code.count("function ") + code.count("=>")
        class_count = code.count("class ")
        interface_count = code.count("interface ")
        complexity = function_count + class_count * 2 + interface_count
    else:
        raise ValueError(f"Unsupported language: {language}")

    # Format output based on format type
    if output_format == "json":
        import json
        return json.dumps({
            "file": file_path,
            "language": language,
            "functions": function_count,
            "classes": class_count,
            "complexity": complexity
        })
    elif output_format == "markdown":
        return f"""# Analysis: {file_path}
- Language: {language}
- Functions: {function_count}
- Classes: {class_count}
- Complexity: {complexity}
"""
    elif output_format == "html":
        return f"""<div class="analysis">
    <h2>{file_path}</h2>
    <ul>
        <li>Language: {language}</li>
        <li>Functions: {function_count}</li>
        <li>Classes: {class_count}</li>
        <li>Complexity: {complexity}</li>
    </ul>
</div>"""
    else:
        raise ValueError(f"Unsupported format: {output_format}")


# ==============================================================================
# OOP APPROACH - Clean, extensible, follows SOLID principles
# ==============================================================================

from abc import ABC, abstractmethod
from typing import Dict, Any
import ast


# 1. Strategy Pattern for Language Analyzers
class CodeAnalyzer(ABC):
    """Base class for language-specific analyzers."""

    @abstractmethod
    def analyze(self, code: str) -> Dict[str, Any]:
        """Analyze code and return metrics."""
        pass

    @property
    @abstractmethod
    def language_name(self) -> str:
        """Return the language name."""
        pass


class PythonAnalyzer(CodeAnalyzer):
    """Analyzes Python code using the AST module."""

    @property
    def language_name(self) -> str:
        return "Python"

    def analyze(self, code: str) -> Dict[str, Any]:
        try:
            tree = ast.parse(code)
            function_count = sum(1 for node in ast.walk(tree) if isinstance(node, ast.FunctionDef))
            class_count = sum(1 for node in ast.walk(tree) if isinstance(node, ast.ClassDef))

            return {
                "functions": function_count,
                "classes": class_count,
                "complexity": function_count * 2 + class_count * 3,
                "has_async": any(isinstance(node, ast.AsyncFunctionDef) for node in ast.walk(tree))
            }
        except SyntaxError:
            return {"functions": 0, "classes": 0, "complexity": 0, "error": "Syntax Error"}


class JavaScriptAnalyzer(CodeAnalyzer):
    """Analyzes JavaScript code (simplified regex-based approach)."""

    @property
    def language_name(self) -> str:
        return "JavaScript"

    def analyze(self, code: str) -> Dict[str, Any]:
        function_count = code.count("function ")
        arrow_functions = code.count("=>")
        class_count = code.count("class ")

        return {
            "functions": function_count + arrow_functions,
            "classes": class_count,
            "complexity": (function_count + arrow_functions) + class_count * 2,
            "arrow_functions": arrow_functions
        }


class TypeScriptAnalyzer(CodeAnalyzer):
    """Analyzes TypeScript code."""

    @property
    def language_name(self) -> str:
        return "TypeScript"

    def analyze(self, code: str) -> Dict[str, Any]:
        function_count = code.count("function ") + code.count("=>")
        class_count = code.count("class ")
        interface_count = code.count("interface ")
        type_count = code.count("type ")

        return {
            "functions": function_count,
            "classes": class_count,
            "interfaces": interface_count,
            "types": type_count,
            "complexity": function_count + class_count * 2 + interface_count + type_count
        }


# 2. Strategy Pattern for Output Formatters
class OutputFormatter(ABC):
    """Base class for output formatters."""

    @abstractmethod
    def format(self, file_path: str, language: str, metrics: Dict[str, Any]) -> str:
        """Format analysis results."""
        pass


class JSONFormatter(OutputFormatter):
    """Formats output as JSON."""

    def format(self, file_path: str, language: str, metrics: Dict[str, Any]) -> str:
        import json
        return json.dumps({
            "file": file_path,
            "language": language,
            **metrics
        }, indent=2)


class MarkdownFormatter(OutputFormatter):
    """Formats output as Markdown."""

    def format(self, file_path: str, language: str, metrics: Dict[str, Any]) -> str:
        lines = [f"# Analysis: {file_path}", f"- Language: {language}"]
        for key, value in metrics.items():
            lines.append(f"- {key.replace('_', ' ').title()}: {value}")
        return "\n".join(lines)


class HTMLFormatter(OutputFormatter):
    """Formats output as HTML."""

    def format(self, file_path: str, language: str, metrics: Dict[str, Any]) -> str:
        items = [f"<li>Language: {language}</li>"]
        for key, value in metrics.items():
            items.append(f"<li>{key.replace('_', ' ').title()}: {value}</li>")

        return f"""<div class="analysis">
    <h2>{file_path}</h2>
    <ul>
        {''.join(items)}
    </ul>
</div>"""


# 3. Main class that orchestrates everything
class CodeAnalysisService:
    """
    Service that coordinates analysis and formatting.

    Benefits of this OOP approach:
    - Open/Closed Principle: Can add new analyzers/formatters without modifying existing code
    - Single Responsibility: Each class has one clear purpose
    - Easy to test: Can test each analyzer and formatter independently
    - Type safety: Clear interfaces make it harder to make mistakes
    - Extensibility: Adding support for new languages is just a new class
    """

    def __init__(self):
        self._analyzers: Dict[str, CodeAnalyzer] = {}
        self._formatters: Dict[str, OutputFormatter] = {}

    def register_analyzer(self, language: str, analyzer: CodeAnalyzer):
        """Register a new language analyzer."""
        self._analyzers[language] = analyzer

    def register_formatter(self, format_name: str, formatter: OutputFormatter):
        """Register a new output formatter."""
        self._formatters[format_name] = formatter

    def analyze_file(self, file_path: str, language: str, output_format: str) -> str:
        """Analyze a file and return formatted results."""
        # Get the appropriate analyzer
        if language not in self._analyzers:
            raise ValueError(f"No analyzer registered for language: {language}")

        # Get the appropriate formatter
        if output_format not in self._formatters:
            raise ValueError(f"No formatter registered for format: {output_format}")

        # Read file
        with open(file_path) as f:
            code = f.read()

        # Analyze
        analyzer = self._analyzers[language]
        metrics = analyzer.analyze(code)

        # Format and return
        formatter = self._formatters[output_format]
        return formatter.format(file_path, analyzer.language_name, metrics)


# ==============================================================================
# USAGE EXAMPLE
# ==============================================================================

def demo():
    """Demonstrate the OOP approach."""

    # Set up the service
    service = CodeAnalysisService()

    # Register analyzers
    service.register_analyzer("python", PythonAnalyzer())
    service.register_analyzer("javascript", JavaScriptAnalyzer())
    service.register_analyzer("typescript", TypeScriptAnalyzer())

    # Register formatters
    service.register_formatter("json", JSONFormatter())
    service.register_formatter("markdown", MarkdownFormatter())
    service.register_formatter("html", HTMLFormatter())

    # Now we can easily add new analyzers or formatters!
    # For example, adding Go support is just:
    # service.register_analyzer("go", GoAnalyzer())
    # No need to modify existing code!

    # Analyze a Python file
    try:
        result = service.analyze_file("symbex/lib.py", "python", "markdown")
        print(result)
        print("\n" + "="*80 + "\n")

        # Same file, different format
        result_json = service.analyze_file("symbex/lib.py", "python", "json")
        print(result_json)
    except FileNotFoundError:
        print("Demo: File would be analyzed here")


# ==============================================================================
# KEY BENEFITS OF THE OOP APPROACH:
# ==============================================================================
"""
1. EXTENSIBILITY:
   - Adding a new language? Just create a new class inheriting from CodeAnalyzer
   - Adding a new output format? Just create a new class inheriting from OutputFormatter
   - NO need to modify existing code (Open/Closed Principle)

2. TESTABILITY:
   - Each analyzer can be unit tested independently
   - Each formatter can be unit tested independently
   - Mock objects are easy to create

3. MAINTAINABILITY:
   - Each class has a single, clear responsibility
   - Changes to Python analysis don't affect JavaScript analysis
   - Changes to JSON formatting don't affect HTML formatting

4. READABILITY:
   - Clear class names indicate what each component does
   - Interface (ABC) makes expectations explicit
   - No giant if/elif chains to navigate

5. REUSABILITY:
   - Analyzers can be used in different contexts
   - Formatters can be shared across different tools
   - Easy to compose objects in different ways

6. TYPE SAFETY:
   - Type hints make it clear what each method expects/returns
   - IDEs can provide better autocomplete
   - Easier to catch bugs at development time

WHEN NOT TO USE OOP:
- Simple, one-off scripts
- Pure data transformations (functional approach often better)
- When you have just 1-2 simple cases (no need for abstraction)
- Performance-critical tight loops (sometimes procedural is faster)

WHEN TO USE OOP:
- Multiple related types with shared behavior (like different file parsers)
- Complex state management (like a game character with health, inventory, etc.)
- Plugin architectures (like our analyzer/formatter registry)
- When you anticipate extension and modification
- Domain modeling (representing real-world entities)
"""


if __name__ == "__main__":
    demo()
