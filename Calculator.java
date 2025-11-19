public class Calculator {

    public int add(int a, int b) {          // Line 3
        return a + b;                       // Line 4 - N1
    }

    public int divide(int a, int b) {       // Line 7
        if (b == 0) {                       // Line 8 - N2
            throw new IllegalArgumentException("Division by zero");
        }
        return a / b;                       // Line 11 - N3
    }

    public int multiply(int a, int b) {     // Line 14
        return a * b;                       // Line 15 - N4
    }
}