import coverage.CoverageTracker;

public class Calculator {

    public int add(int a, int b) {          // Line 3
        CoverageTracker.recordNode("N1");
        return a + b;                       // Line 4 - N1
    }

    public int divide(int a, int b) {       // Line 7
        CoverageTracker.recordNode("N2");
        if (b == 0) {                       // Line 8 - N2
            CoverageTracker.recordNode("N3");
            throw new IllegalArgumentException("Division by zero");
        }
        CoverageTracker.recordNode("N4");
        return a / b;                       // Line 11 - N3
    }

    public int multiply(int a, int b) {     // Line 14
        CoverageTracker.recordNode("N5");
        return a * b;                       // Line 15 - N4
    }
}