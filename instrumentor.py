"""
Java CFG Coverage Instrumentation System
Instruments Java code to track CFG node coverage during test execution
"""

import os
import re
import json
import subprocess
import shutil
from pathlib import Path
from typing import Dict, List, Set, Tuple


class CFGNode:
    """Represents a Control Flow Graph node"""
    def __init__(self, node_id: str, line_start: int, line_end: int,
                 node_type: str = "statement"):
        self.node_id = node_id
        self.line_start = line_start
        self.line_end = line_end
        self.node_type = node_type
        self.covered = False


class JavaInstrumenter:
    """Handles Java code instrumentation for coverage tracking"""

    def __init__(self, project_dir: str):
        self.project_dir = Path(project_dir)
        self.instrumented_dir = self.project_dir / "instrumented"
        self.coverage_dir = self.project_dir / "coverage_data"
        self.lib_dir = self.project_dir / "lib"

        # Create necessary directories
        self.instrumented_dir.mkdir(exist_ok=True)
        self.coverage_dir.mkdir(exist_ok=True)
        self.lib_dir.mkdir(exist_ok=True)

        self.cfg_nodes: Dict[str, CFGNode] = {}
        self.coverage_data: Set[str] = set()

    def load_cfg(self, cfg_file: str):
        """
        Load CFG from a JSON file
        Expected format:
        {
            "nodes": [
                {"id": "N1", "line_start": 10, "line_end": 12, "type": "statement"},
                ...
            ]
        }
        """
        with open(cfg_file, 'r') as f:
            cfg_data = json.load(f)

        for node in cfg_data.get('nodes', []):
            node_id = node['id']
            self.cfg_nodes[node_id] = CFGNode(
                node_id=node_id,
                line_start=node['line_start'],
                line_end=node['line_end'],
                node_type=node.get('type', 'statement')
            )

        print(f"Loaded {len(self.cfg_nodes)} CFG nodes")
        return self.cfg_nodes

    def verify_cfg_lines(self, java_file: str):
        """Verify that CFG line numbers match the actual code"""
        with open(java_file, 'r') as f:
            lines = f.readlines()

        print("\nVerifying CFG line numbers:")
        print("="*60)
        for node_id, node in sorted(self.cfg_nodes.items(), key=lambda x: x[1].line_start):
            print(f"\nNode {node_id} (lines {node.line_start}-{node.line_end}):")
            for line_num in range(node.line_start, min(node.line_end + 1, len(lines) + 1)):
                if line_num <= len(lines):
                    print(f"  Line {line_num}: {lines[line_num-1].rstrip()}")
        print("="*60 + "\n")

    def instrument_java_code(self, java_file: str, class_name: str) -> str:
        """
        Instrument Java code with coverage tracking calls
        """
        with open(java_file, 'r') as f:
            original_code = f.read()

        lines = original_code.split('\n')
        instrumented_lines = []

        # Track if we're inside class declaration
        in_class = False
        brace_count = 0

        for i, line in enumerate(lines, start=1):
            # Track braces to understand scope
            brace_count += line.count('{') - line.count('}')

            # Check if we've entered the class
            if re.search(r'class\s+' + class_name, line):
                in_class = True

            # Find which CFG node this line belongs to
            should_instrument = False
            target_node_id = None

            if in_class and brace_count > 1:  # Inside method (not just class level)
                for node_id, node in self.cfg_nodes.items():
                    if i == node.line_start:  # Only instrument at the start of a node
                        # Check if this is an executable line
                        if self._is_executable_line(line):
                            should_instrument = True
                            target_node_id = node_id
                            break

            # Add instrumentation BEFORE the line if needed
            if should_instrument:
                indent = len(line) - len(line.lstrip())
                instrumentation = ' ' * indent + \
                    f'CoverageTracker.recordNode("{target_node_id}");'
                instrumented_lines.append(instrumentation)

            # Add the original line
            instrumented_lines.append(line)

        instrumented_code = '\n'.join(instrumented_lines)

        # Add import for CoverageTracker
        if 'import' in instrumented_code:
            instrumented_code = instrumented_code.replace(
                'import',
                'import coverage.CoverageTracker;\nimport',
                1
            )
        else:
            # Add after package declaration or at the beginning
            if 'package' in instrumented_code:
                instrumented_code = re.sub(
                    r'(package\s+[\w.]+;)',
                    r'\1\nimport coverage.CoverageTracker;',
                    instrumented_code
                )
            else:
                # No package, add at the top before class declaration
                instrumented_code = 'import coverage.CoverageTracker;\n\n' + instrumented_code

        # Save instrumented code
        instrumented_file = self.instrumented_dir / Path(java_file).name
        with open(instrumented_file, 'w') as f:
            f.write(instrumented_code)

        print(f"Instrumented code saved to: {instrumented_file}")
        return str(instrumented_file)

    def _is_executable_line(self, line: str) -> bool:
        """Check if a line is executable (not comment, blank, or declaration only)"""
        stripped = line.strip()

        # Skip empty lines and comments
        if not stripped or stripped.startswith('//') or stripped.startswith('/*'):
            return False
        if stripped.startswith('*') or stripped.startswith('*/'):
            return False
        if stripped.startswith('@'):
            return False

        # Skip class/interface/enum declarations
        if re.match(r'^\s*(public|private|protected)?\s*(class|interface|enum)\s+', stripped):
            return False

        # Skip method declarations (lines with parentheses and opening brace or just closing paren)
        if re.match(r'^\s*(public|private|protected|static|final|native|synchronized|abstract|strictfp)*\s*[\w<>\[\],\s]+\s+\w+\s*\([^)]*\)\s*(\{|throws)?', stripped):
            if '{' in stripped or stripped.endswith(')'):
                return False

        # Skip just opening or closing braces
        if stripped == '{' or stripped == '}':
            return False

        # Skip variable declarations without initialization at class level
        if re.match(r'^\s*(public|private|protected|static|final)+.*[;\{]$', stripped):
            if '=' not in stripped and '(' not in stripped:
                return False

        return True

    def create_coverage_tracker(self):
        """Create the CoverageTracker Java class"""
        coverage_tracker_code = """package coverage;

import java.io.FileWriter;
import java.io.IOException;
import java.util.HashSet;
import java.util.Set;

public class CoverageTracker {
    private static Set<String> coveredNodes = new HashSet<>();
    private static String outputFile = "coverage_data/coverage_output.txt";
    
    public static void recordNode(String nodeId) {
        coveredNodes.add(nodeId);
    }
    
    public static void setOutputFile(String file) {
        outputFile = file;
    }
    
    public static void writeCoverage() {
        try (FileWriter writer = new FileWriter(outputFile)) {
            for (String node : coveredNodes) {
                writer.write(node + "\\n");
            }
            System.out.println("Coverage data written to: " + outputFile);
        } catch (IOException e) {
            e.printStackTrace();
        }
    }
    
    public static void reset() {
        coveredNodes.clear();
    }
    
    static {
        Runtime.getRuntime().addShutdownHook(new Thread(() -> {
            writeCoverage();
        }));
    }
}
"""
        coverage_package_dir = self.instrumented_dir / "coverage"
        coverage_package_dir.mkdir(exist_ok=True)

        tracker_file = coverage_package_dir / "CoverageTracker.java"
        with open(tracker_file, 'w') as f:
            f.write(coverage_tracker_code)

        print(f"CoverageTracker created at: {tracker_file}")
        return str(tracker_file)

    def compile_java_code(self, java_files: List[str], classpath: str = ""):
        """Compile Java files using javac"""
        all_files = java_files

        # Add JUnit jar to classpath for compilation
        junit_jar = self.lib_dir / "junit-platform-console-standalone.jar"

        if junit_jar.exists():
            full_classpath = f"{junit_jar}{os.pathsep}{classpath}" if classpath else str(junit_jar)
        else:
            full_classpath = classpath if classpath else '.'
            print("WARNING: JUnit jar not found. Test compilation may fail.")

        compile_cmd = [
            'javac',
            '-d', str(self.instrumented_dir),
            '-cp', full_classpath,
        ] + all_files

        print(f"Compiling: {' '.join(compile_cmd)}")
        result = subprocess.run(compile_cmd, capture_output=True, text=True)

        if result.returncode != 0:
            print("Compilation errors:")
            print(result.stderr)
            return False

        print("Compilation successful!")
        return True

    def run_junit_tests(self, test_class: str, classpath: str = ""):
        """Run JUnit tests and collect coverage"""
        junit_jar = self.lib_dir / "junit-platform-console-standalone.jar"

        if not junit_jar.exists():
            print(f"ERROR: JUnit jar not found at {junit_jar}")
            print("Please download from: https://repo1.maven.org/maven2/org/junit/platform/junit-platform-console-standalone/1.9.3/junit-platform-console-standalone-1.9.3.jar")
            return False

        full_classpath = f"{self.instrumented_dir}{os.pathsep}{junit_jar}{os.pathsep}{classpath}"

        run_cmd = [
            'java',
            '-cp', full_classpath,
            'org.junit.platform.console.ConsoleLauncher',
            '--select-class', test_class,
            '--details', 'verbose'
        ]

        print(f"Running tests: {' '.join(run_cmd)}")
        result = subprocess.run(run_cmd, capture_output=True, text=True,
                              cwd=str(self.project_dir))

        print("Test output:")
        print(result.stdout)
        if result.stderr:
            print("Errors:")
            print(result.stderr)

        return result.returncode == 0

    def analyze_coverage(self) -> Dict:
        """Analyze coverage data and generate report"""
        coverage_file = self.coverage_dir / "coverage_output.txt"

        if not coverage_file.exists():
            print("No coverage data found!")
            return {"error": "No coverage data"}

        with open(coverage_file, 'r') as f:
            covered_nodes = set(line.strip() for line in f if line.strip())

        # Update coverage status
        for node_id in covered_nodes:
            if node_id in self.cfg_nodes:
                self.cfg_nodes[node_id].covered = True

        total_nodes = len(self.cfg_nodes)
        covered_count = len(covered_nodes)
        uncovered_nodes = set(self.cfg_nodes.keys()) - covered_nodes

        coverage_report = {
            "total_nodes": total_nodes,
            "covered_nodes": covered_count,
            "uncovered_nodes": len(uncovered_nodes),
            "coverage_percentage": (covered_count / total_nodes * 100) if total_nodes > 0 else 0,
            "covered_node_list": sorted(list(covered_nodes)),
            "uncovered_node_list": sorted(list(uncovered_nodes))
        }

        # Save detailed report
        report_file = self.coverage_dir / "coverage_report.json"
        with open(report_file, 'w') as f:
            json.dump(coverage_report, f, indent=2)

        print("\n" + "="*50)
        print("COVERAGE REPORT")
        print("="*50)
        print(f"Total CFG Nodes: {total_nodes}")
        print(f"Covered Nodes: {covered_count}")
        print(f"Uncovered Nodes: {len(uncovered_nodes)}")
        print(f"Coverage: {coverage_report['coverage_percentage']:.2f}%")
        print(f"\nCovered: {coverage_report['covered_node_list']}")
        print(f"Uncovered: {coverage_report['uncovered_node_list']}")
        print("="*50)

        return coverage_report


def main():
    """Example usage"""
    # Initialize instrumenter
    instrumenter = JavaInstrumenter(project_dir=".")

    # Load CFG
    instrumenter.load_cfg("cfg.json")

    # Verify CFG line numbers match the code
    instrumenter.verify_cfg_lines("Calculator.java")

    # Create coverage tracker
    instrumenter.create_coverage_tracker()

    # Instrument source code
    instrumented_source = instrumenter.instrument_java_code(
        java_file="Calculator.java",
        class_name="Calculator"
    )

    # Copy test file to instrumented directory
    shutil.copy("CalculatorTest.java", instrumenter.instrumented_dir)

    # Compile
    success = instrumenter.compile_java_code(
        java_files=[
            instrumented_source,
            str(instrumenter.instrumented_dir / "CalculatorTest.java"),
            str(instrumenter.instrumented_dir / "coverage" / "CoverageTracker.java")
        ]
    )

    if success:
        # Run tests
        instrumenter.run_junit_tests(
            test_class="CalculatorTest"
        )

        # Analyze coverage
        instrumenter.analyze_coverage()


if __name__ == "__main__":
    main()